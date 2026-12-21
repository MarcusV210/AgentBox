#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m venv --without-pip .venv
if .venv/bin/python -c 'import ensurepip' 2>/dev/null; then
    .venv/bin/python -m ensurepip --upgrade
    .venv/bin/python -m pip install -r requirements.txt
else
    python3 -c 'from urllib.request import urlretrieve; urlretrieve("https://bootstrap.pypa.io/pip/pip.pyz", ".venv/pip.pyz")'
    .venv/bin/python .venv/pip.pyz install -r requirements.txt
fi
docker build -t agentbox-core:local .
chmod +x agentbox
