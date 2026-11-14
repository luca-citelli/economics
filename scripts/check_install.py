"""Preflight locale, eseguibile anche quando mancano dipendenze del package."""

import argparse
import importlib
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


class AssetParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.assets.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.assets.append(attrs.get("href", ""))


def check(project_dir):
    if sys.version_info[:2] != (3, 11):
        raise ValueError("Serve Python 3.11; ricreare .venv seguendo il README")
    for name in ("numpy", "pydantic", "yaml", "fastapi", "uvicorn", "websockets", "economic_sim"):
        try:
            module = importlib.import_module(name)
        except ImportError as exc:
            raise ValueError(
                f"Dipendenza mancante o non caricabile: {name}. "
                "Dalla radice eseguire: uv sync --locked --no-dev --no-editable"
            ) from exc
    web = Path(module.__file__).parent / "web"
    index = web / "index.html"
    if not index.is_file():
        raise ValueError("Frontend mancante: ricompilare la UI e reinstallare il package (README)")
    parser = AssetParser()
    parser.feed(index.read_text(encoding="utf-8"))
    if not parser.assets:
        raise ValueError("Frontend incompleto: nessun asset compilato")
    for asset in parser.assets:
        url = urlsplit(asset)
        target = (web / url.path.lstrip("/")).resolve()
        if url.scheme or url.netloc or not target.is_relative_to(web.resolve()):
            raise ValueError(f"Asset frontend non locale: {asset}")
        if not target.is_file():
            raise ValueError(f"Asset frontend mancante: {asset}; reinstallare la build completa")
    from yaml import YAMLError

    from economic_sim.config import DEFAULT_SCENARIO, load_config

    try:
        load_config(project_dir / DEFAULT_SCENARIO)
    except (OSError, ValueError, YAMLError) as exc:
        raise ValueError(
            "Scenario o catalogo T16 mancante/non valido nella directory configs/"
        ) from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        check(args.project_dir.resolve())
    except (ValueError, OSError) as exc:
        print(f"Avvio impossibile: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
