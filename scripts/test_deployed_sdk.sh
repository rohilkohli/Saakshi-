#!/usr/bin/env bash
# Run the tests on the package versions the Cloud Run image installs (requirements-server.txt).
# The normal dev environment is held to google-genai<3 by the ADK, so it cannot test the SDK that is actually deployed.
# Usage: scripts/test_deployed_sdk.sh [venv-dir] [extra pytest args]
set -euo pipefail
cd "$(dirname "$0")/.."
VENV="${1:-.venv-deployed}"
python3 -m venv "$VENV"
"$VENV/bin/pip" install -q -r requirements-server.txt pytest pytest-asyncio scipy soundfile statsmodels
"$VENV/bin/python" -c "import importlib.metadata as m; print('testing on google-genai', m.version('google-genai'), 'websockets', m.version('websockets'))"
"$VENV/bin/python" -m pytest -q --ignore=tests/test_supervisor_agent.py "${@:2}"
