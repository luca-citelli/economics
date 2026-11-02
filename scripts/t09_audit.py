"""Audit riproducibile di sdist e wheel prima della consegna locale."""

import argparse
import re
import tarfile
import zipfile
from pathlib import PurePosixPath

FORBIDDEN = {"node_modules", ".venv", "runs", "dist", ".git", "__pycache__", ".env"}
PERSONAL_PATH = re.compile(rb"[A-Za-z]:[/\\]Users[/\\]|[/]Users[/][^/\s]+[/]|[/]home[/][^/\s]+[/]")


def inspect(entries):
    for name, data in entries.items():
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or FORBIDDEN.intersection(path.parts):
            raise ValueError(f"Percorso estraneo/non sicuro: {name}")
        if path.suffix in {".pyc", ".log", ".pem", ".key"}:
            raise ValueError(f"Artefatto estraneo: {name}")
        if path.name == "test_runner_checkpoint.py":
            raise ValueError("Il test utente non tracciato non fa parte della consegna")
        if PERSONAL_PATH.search(data) or b"-----BEGIN PRIVATE KEY-----\n" in data:
            raise ValueError(f"Riferimento personale o chiave privata: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdist")
    parser.add_argument("wheel")
    args = parser.parse_args()
    with tarfile.open(args.sdist) as archive:
        if any(not member.isfile() for member in archive.getmembers()):
            raise ValueError("Lo sdist deve contenere soltanto file regolari")
        source = {member.name: archive.extractfile(member).read() for member in archive}
    inspect(source)
    names = {"/".join(name.split("/")[1:]) for name in source}
    required = {
        "pyproject.toml",
        "uv.lock",
        ".python-version",
        ".gitattributes",
        "README.md",
        "configs/t08-calibrated.yaml",
        "configs/products-t08.yaml",
        "scripts/start.ps1",
        "scripts/start.sh",
        "scripts/check_install.py",
        "docs/ACCEPTANCE.md",
        "docs/reports/T08.md",
        "docs/reports/T09.md",
        "frontend/package-lock.json",
        "src/economic_sim/web/index.html",
    }
    if missing := required - names:
        raise ValueError(f"File mancanti nello sdist: {sorted(missing)}")
    with zipfile.ZipFile(args.wheel) as archive:
        wheel = {name: archive.read(name) for name in archive.namelist()}
    inspect(wheel)
    assert "economic_sim/web/index.html" in wheel
    assert any(
        name.startswith("economic_sim/web/assets/") and name.endswith(".js") for name in wheel
    )
    assert any(
        name.startswith("economic_sim/web/assets/") and name.endswith(".css") for name in wheel
    )
    print(f"Audit superato: {len(source)} file sdist, {len(wheel)} file wheel")


if __name__ == "__main__":
    main()
