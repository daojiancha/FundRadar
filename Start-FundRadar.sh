#!/bin/sh
# Keep application packages separate from the developer environment.
set -eu
cd -P "$(dirname "$0")"
if [ "$(uname -s)" != Linux ] || [ "$(uname -m)" != x86_64 ]; then
    echo "This launcher supports Linux x86_64." >&2
    exit 1
fi
case "${1:-}" in
    ""|--check|--ocr|--agent) ;;
    *) echo "Usage: sh Start-FundRadar.sh [--check|--ocr|--agent]" >&2; exit 2 ;;
esac
if ! command -v uv >/dev/null 2>&1; then
    echo "Install uv first: https://docs.astral.sh/uv/getting-started/installation/" >&2
    exit 1
fi
export UV_PROJECT_ENVIRONMENT=.fundradar/runtime
bin="$UV_PROJECT_ENVIRONMENT/bin"
if [ "${1:-}" = --ocr ] || [ -f "$UV_PROJECT_ENVIRONMENT/share/fundradar-ocr/chi_sim.traineddata" ]; then
    uv sync --frozen --no-dev --python 3.12 --extra ocr
    "$bin/python" -I tools/setup_ocr.py
else
    uv sync --frozen --no-dev --python 3.12
fi
if [ "${1:-}" = --agent ]; then
    exec "$bin/python" -I -m fundradar.installer menu
fi
if [ "${1:-}" = --check ]; then
    exec "$bin/python" -I tools/check_launch.py
fi
exec "$bin/fundradar" ui --port 0 --open
