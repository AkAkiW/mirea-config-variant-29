#!/bin/sh
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=${PYTHON:-"$project_dir/.venv/bin/python"}
exec "$python" "$project_dir/src/config29.py" "$@"
