import json
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from economic_sim.api import create_app
from economic_sim.cli import main
from economic_sim.config import DEFAULT_SCENARIO
from economic_sim.money import money


def test_installed_app_uses_explicit_project_directory_and_confines_files(tmp_path, monkeypatch):
    project = tmp_path / "progetto con spazi"
    shutil.copytree("configs", project / "configs")
    monkeypatch.chdir(tmp_path)
    app = create_app(project)
    with TestClient(app) as client:
        response = client.post("/api/runs", json={"schema_version": 1})
        assert response.status_code == 200
        snapshot = response.json()
        runner = app.state.service.current(snapshot["run_id"])
        assert runner.sim.config.real_economy.wage_floor == money("164.666667")
        assert snapshot["week"] == 0 and snapshot["status"] == "PAUSED"
        assert snapshot["step_unit"] == "month"
        assert client.get("/").status_code == 200
        for path in ("../outside.yaml", str(tmp_path / "outside.yaml"), "runs/other.yaml"):
            assert (
                client.post(
                    "/api/runs", json={"schema_version": 1, "config_path": path}
                ).status_code
                == 400
            )
        saved = client.post(
            f"/api/runs/{snapshot['run_id']}/checkpoints",
            json={"schema_version": 1, "path": "runs/partita.json"},
        )
        assert saved.status_code == 200
        assert (project / "runs/partita.json").is_file()
        assert not (tmp_path / "runs").exists()
        imported = client.post(
            "/api/runs/import", json={"schema_version": 1, "path": "runs/partita.json"}
        ).json()
        assert imported["checksum"] == saved.json()["economic_checksum"]
        assert imported["run_id"] != snapshot["run_id"]
        assert (
            client.post(
                "/api/runs/import", json={"schema_version": 1, "path": "../outside.json"}
            ).status_code
            == 400
        )


def test_serve_passes_resolved_project_to_single_local_worker(tmp_path, monkeypatch):
    import uvicorn

    project = tmp_path / "data"
    (project / "configs").mkdir(parents=True)
    (project / "configs/t16-calibrated.yaml").touch()
    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: calls.append((app, kwargs)))
    assert main(["serve", "--project-dir", str(project), "--port", "8123"]) == 0
    app, options = calls.pop()
    assert app.state.project_dir == project.resolve()
    assert options == {"host": "127.0.0.1", "port": 8123, "workers": 1}
    assert main(["serve", "--project-dir", str(tmp_path)]) == 2
    assert main(["serve", "--port", "65536"]) == 2
    assert calls == []


def test_application_factories_have_independent_services(tmp_path):
    first = create_app(tmp_path / "first")
    second = create_app(tmp_path / "second")
    assert first.state.service is not second.state.service
    assert first.state.project_dir != second.state.project_dir
    assert first.state.project_dir == Path(tmp_path / "first").resolve()


def test_t16_cli_and_api_open_the_same_scaled_scenario(tmp_path):
    output = tmp_path / "init.json"
    assert (
        main(
            [
                "init",
                DEFAULT_SCENARIO,
                "--population",
                "2000",
                "--banks",
                "4",
                "--seed",
                "23",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    summary = json.loads(output.read_text(encoding="utf-8"))
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/runs",
            json={
                "schema_version": 1,
                "initial_population": 2000,
                "initial_banks": 4,
                "seed": 23,
            },
        )
        assert response.status_code == 200
        assert response.json()["checksum"] == summary["snapshot"]["checksum"]
        assert response.json()["step_unit"] == "month"
