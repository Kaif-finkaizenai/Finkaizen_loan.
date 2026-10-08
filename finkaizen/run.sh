#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
python -m pip install -q -r requirements.txt
echo "Starting FINKAIZEN... open http://localhost:8501"
exec python -m streamlit run app.py
