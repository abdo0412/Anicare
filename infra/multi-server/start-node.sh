#!/usr/bin/env bash
# ==============================================================================
# Anicar Multi-Server Launcher (Linux / macOS)
# Usage:
#   ./start-node.sh <core|accounts|vet|worker> [--down|--logs|--seed]
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

ROLE="${1:-}"
ACTION="${2:---up}"

case "$ROLE" in
  core|accounts|vet|worker)
    COMPOSE_FILE="docker-compose.${ROLE}.yml"
    ;;
  *)
    echo "Usage: $0 <core|accounts|vet|worker> [--up|--down|--logs|--seed]"
    exit 1
    ;;
esac

if [[ ! -f ".env" ]]; then
  cp .env.example .env
  echo "[!] Created .env from .env.example."
  echo "    Edit infra/multi-server/.env to set CORE_IP and NODE_IP, then re-run."
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

if [[ -z "${CORE_IP:-}" || -z "${NODE_IP:-}" ]]; then
  echo "[ERROR] CORE_IP and NODE_IP must be set in infra/multi-server/.env"
  exit 1
fi

echo "=== Anicar Multi-Server Node: ${ROLE} (NODE_IP=${NODE_IP}, CORE_IP=${CORE_IP}) ==="

case "$ACTION" in
  --up)
    if [[ "$ROLE" == "core" ]]; then
      docker compose --env-file .env -f "$COMPOSE_FILE" up -d
    else
      docker compose --env-file .env -f "$COMPOSE_FILE" up --build -d
    fi
    echo "[OK] Node '${ROLE}' started."
    ;;
  --down)
    docker compose --env-file .env -f "$COMPOSE_FILE" down
    ;;
  --logs)
    docker compose --env-file .env -f "$COMPOSE_FILE" logs -f
    ;;
  --seed)
    if [[ "$ROLE" != "vet" ]]; then
      echo "[ERROR] --seed is only valid for the 'vet' role."
      exit 1
    fi
    docker compose --env-file .env -f "$COMPOSE_FILE" exec vet python manage.py seed_demo
    ;;
  *)
    echo "Unknown action: $ACTION (expected --up, --down, --logs, or --seed)"
    exit 1
    ;;
esac
