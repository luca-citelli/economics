"""API locale v1: un solo RunService nel processo Uvicorn."""

import asyncio
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import yaml
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import Field, ValidationError, model_validator

from economic_sim.config import Config, StrictModel, load_config
from economic_sim.contracts import PolicyPatch
from economic_sim.history import CHECKSUM_VERSION
from economic_sim.runner import Command, Conflict, RunService

WEB = Path(__file__).resolve().parent / "web"


class CreateRun(StrictModel):
    schema_version: Literal[1]
    config_path: str = "configs/t08-calibrated.yaml"
    seed: Annotated[int, Field(ge=0, lt=2**63)] | None = None
    initial_population: Annotated[int, Field(ge=1, le=1_000_000)] | None = None
    initial_banks: Annotated[int, Field(ge=2, le=1000)] | None = None


class ImportRun(StrictModel):
    schema_version: Literal[1]
    path: str


class SaveRun(StrictModel):
    schema_version: Literal[1]
    path: str


class CommandBody(StrictModel):
    schema_version: Literal[1]
    command_id: Annotated[str, Field(min_length=1)]
    type: Literal["step", "batch", "run", "pause", "speed", "policy", "bond_purchase"]
    steps: Annotated[int, Field(ge=1)] | None = None
    speed: Annotated[float, Field(gt=0, le=1000)] | None = None
    max_speed: bool = False
    submitted_at: str | None = None
    effective_week: Annotated[int, Field(ge=1)] | None = None
    patch: PolicyPatch | None = None
    budget: str | None = None
    max_price: str | None = None

    @model_validator(mode="after")
    def required_fields(self):
        if self.type == "batch" and self.steps is None:
            raise ValueError("batch richiede steps")
        if self.type == "policy" and (self.patch is None or self.submitted_at is None):
            raise ValueError("policy richiede patch e submitted_at")
        if self.type == "speed" and not self.max_speed and self.speed is None:
            raise ValueError("speed richiede speed o max_speed")
        if self.type == "bond_purchase" and (self.budget is None or self.max_price is None):
            raise ValueError("bond_purchase richiede budget e max_price")
        return self


def create_app(project_dir: str | Path | None = None):
    """Bind one service to an explicit data directory, independently of site-packages."""
    ROOT = Path(project_dir if project_dir is not None else Path.cwd()).resolve()
    RUNS = ROOT / "runs"
    CONFIGS = ROOT / "configs"
    service = RunService()

    @asynccontextmanager
    async def lifespan(_app):
        yield
        await asyncio.to_thread(service.close)

    app = FastAPI(title="Economic Sim", version="1", lifespan=lifespan)
    app.state.service = service
    app.state.project_dir = ROOT

    def _safe_path(path, directory, suffix):
        target = (ROOT / path).resolve()
        if not target.is_relative_to(directory.resolve()) or target.suffix.lower() != suffix:
            raise ValueError(f"Il file deve essere {suffix} nella directory {directory.name}/")
        return target

    def _runner(run_id):
        try:
            return service.current(run_id)
        except KeyError as exc:
            raise HTTPException(404, detail="Run non trovato") from exc

    @app.exception_handler(Conflict)
    async def conflict_handler(_request, exc):
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=409, content={"schema_version": 1, "error": "conflict", "detail": str(exc)}
        )

    @app.exception_handler(ValueError)
    async def value_handler(_request, exc):
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=400, content={"schema_version": 1, "error": "invalid", "detail": str(exc)}
        )

    @app.post("/api/runs")
    def create_run(body: CreateRun):
        try:
            config = load_config(_safe_path(body.config_path, CONFIGS, ".yaml"), step_unit="month")
            changes = body.model_dump(exclude_none=True, exclude={"schema_version", "config_path"})
            if changes:
                data = config.model_dump()
                data["simulation"].update(changes)
                config = Config.model_validate(data)
            return service.create(config).snapshot()
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise HTTPException(400, detail=f"Scenario non valido: {exc}") from exc

    @app.get("/api/runs/{run_id}/snapshot")
    def snapshot(run_id: str):
        return _runner(run_id).snapshot()

    @app.post("/api/runs/{run_id}/commands")
    def command(run_id: str, body: CommandBody):
        data = body.model_dump(exclude={"schema_version", "patch"})
        return _runner(run_id).command(Command(**data, patch=body.patch))

    @app.get("/api/runs/{run_id}/metrics")
    def metrics(
        run_id: str,
        from_week: Annotated[int, Query(ge=1)] = 1,
        to_week: Annotated[int | None, Query(ge=1)] = None,
    ):
        return _runner(run_id).history_page(from_week, to_week)

    @app.get("/api/runs/{run_id}/event-history")
    def event_history(
        run_id: str,
        from_week: Annotated[int, Query(ge=1)] = 1,
        to_week: Annotated[int | None, Query(ge=1)] = None,
    ):
        return _runner(run_id).history_page(from_week, to_week, events=True)

    @app.get("/api/runs/{run_id}/markets/{market_id}")
    def market(
        run_id: str,
        market_id: str,
        state_version: Annotated[int | None, Query(ge=0)] = None,
        trade_limit: Annotated[int | None, Query(ge=1, le=200)] = None,
        include_offers: bool = True,
    ):
        try:
            return _runner(run_id).market(
                market_id,
                state_version=state_version,
                trade_limit=trade_limit,
                include_offers=include_offers,
            )
        except KeyError as exc:
            raise HTTPException(404, detail="Mercato non presente nell'ultimo snapshot") from exc

    @app.get("/api/runs/{run_id}/agents/{agent_id}")
    def agent(
        run_id: str,
        agent_id: int,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        state_version: Annotated[int | None, Query(ge=0)] = None,
    ):
        try:
            return _runner(run_id).agent(agent_id, offset, limit, state_version=state_version)
        except KeyError as exc:
            raise HTTPException(404, detail="Agente non trovato") from exc

    @app.post("/api/runs/{run_id}/checkpoints")
    def checkpoint(run_id: str, body: SaveRun):
        path = _safe_path(body.path, RUNS, ".json")
        try:
            checksum = _runner(run_id).checkpoint(path)
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(500, detail=f"Salvataggio non riuscito: {exc}") from exc
        return {
            "schema_version": 1,
            "path": str(path.relative_to(ROOT)),
            "economic_checksum": checksum,
            "checksum_version": CHECKSUM_VERSION,
        }

    @app.post("/api/runs/import")
    def import_run(body: ImportRun):
        path = _safe_path(body.path, RUNS, ".json")
        try:
            return service.import_checkpoint(path).snapshot()
        except (OSError, KeyError, TypeError, ValidationError) as exc:
            raise HTTPException(400, detail=f"Checkpoint non valido: {exc}") from exc

    @app.get("/api/runs/{run_id}/export/metrics.csv", response_class=StreamingResponse)
    def export_csv(run_id: str):
        return StreamingResponse(_runner(run_id).csv_chunks(), media_type="text/csv; charset=utf-8")

    @app.websocket("/api/runs/{run_id}/events")
    async def events(socket: WebSocket, run_id: str):
        try:
            runner = service.current(run_id)
        except KeyError:
            await socket.close(code=4404)
            return
        await socket.accept()
        runner.connect()

        async def send_updates():
            snapshot = runner.snapshot()
            await socket.send_json(snapshot)
            sequence = snapshot["sequence_number"]
            interval = 1.0 / runner.sim.config.runtime.max_ui_updates_per_second
            while not runner.closed:
                if not await asyncio.to_thread(runner.wait_change, sequence):
                    continue
                if runner.closed:
                    break
                await asyncio.sleep(interval)
                update = runner.snapshot()
                await socket.send_json(update)
                sequence = update["sequence_number"]
            await socket.close(code=4404)

        async def receive_until_disconnect():
            while (await socket.receive())["type"] != "websocket.disconnect":
                pass

        sender = asyncio.create_task(send_updates())
        receiver = asyncio.create_task(receive_until_disconnect())
        try:
            done, _ = await asyncio.wait((sender, receiver), return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                await task
        except (WebSocketDisconnect, RuntimeError, OSError):
            pass
        finally:
            runner.disconnect()
            sender.cancel()
            receiver.cancel()
            await asyncio.gather(sender, receiver, return_exceptions=True)

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        """Serve the production build without exposing arbitrary local files."""
        index = WEB / "index.html"
        if not index.is_file():
            raise HTTPException(
                404, detail="Frontend non compilato: eseguire npm run build in frontend/"
            )
        if path:
            if path.startswith("api/"):
                raise HTTPException(404, detail="Endpoint API non trovato")
            asset = (WEB / path).resolve()
            if asset.is_relative_to(WEB.resolve()) and asset.is_file():
                return FileResponse(asset)
            if path.startswith("assets/") or "." in Path(path).name:
                raise HTTPException(404, detail="Risorsa non trovata")
        return FileResponse(index)

    return app


app = create_app()
# Compatibility for existing in-process clients; factories own independent services.
service = app.state.service
