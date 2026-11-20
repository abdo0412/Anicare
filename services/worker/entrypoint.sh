#!/bin/sh
set -e
python -c "import consul_client; consul_client.register()" || true
exec python worker_app.py
