#!/bin/sh
set -eu
port=8000
if [ "$#" -gt 0 ]; then
    if [ "$#" -ne 2 ] || [ "$1" != '--port' ]; then
        echo 'Uso: sh scripts/start.sh [--port 8000]' >&2
        exit 2
    fi
    port=$2
fi
case "$port" in ''|*[!0-9]*) echo 'Porta non valida (1-65535)' >&2; exit 2;; esac
if [ "${#port}" -gt 5 ] || [ "$port" -lt 1 ] || [ "$port" -gt 65535 ]; then
    echo 'Porta non valida (1-65535)' >&2
    exit 2
fi
script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
project_dir=$(dirname -- "$script_dir")
python_path="$project_dir/.venv/bin/python"
if [ ! -x "$python_path" ]; then
    echo 'Ambiente .venv mancante. Dalla radice: uv sync --locked --no-dev --no-editable' >&2
    exit 2
fi
"$python_path" "$script_dir/check_install.py" --project-dir "$project_dir"
echo "Aprire http://127.0.0.1:$port/ - Ctrl+C per arrestare il server. Salvare prima di uscire."
exec "$python_path" -m economic_sim.cli serve --project-dir "$project_dir" --port "$port"
