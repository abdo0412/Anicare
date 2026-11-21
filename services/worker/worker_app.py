"""AniCare Asynchronous Worker Microservice (RabbitMQ consumer + HTTP inspection endpoint).

Consumes domain events from the `anicare.events` RabbitMQ queue:
- appointment.requested / appointment.scheduled / appointment.completed / appointment.cancelled
- vaccination.recorded
- account.registered / account.status_changed / registration.reviewed

Exposes:
- GET  /health  -> Consul health check + broker connectivity
- GET  /whoami  -> Container identity for multi-server / load-balancing verification
- GET  /events  -> Processed asynchronous events log
- POST /events  -> Enqueue / process a test or domain event directly
"""
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import socket
import threading
import time
import uuid

try:
    import pika  # type: ignore
except ImportError:
    pika = None

PROCESSED_EVENTS = deque(maxlen=100)
PROCESSED_COUNT = 0
BROKER_CONNECTED = False
_LOCK = threading.Lock()


def process_domain_event(raw_event):
    """Execute asynchronous domain logic (notification dispatch, stock alert check, audit log)."""
    global PROCESSED_COUNT
    if isinstance(raw_event, (bytes, str)):
        event = json.loads(raw_event)
    else:
        event = dict(raw_event)

    etype = event.get("event_type", "custom.event")
    payload = event.get("payload") or {}
    action_taken = "logged"

    if etype == "appointment.requested":
        action_taken = (
            f"Notification clinique envoyée à '{payload.get('clinic', 'Clinique')}' "
            f"pour la demande de {payload.get('farmer', 'Éleveur')} ({payload.get('preferred_date', '')})"
        )
    elif etype in ("appointment.scheduled", "appointment.completed", "appointment.cancelled"):
        status_label = etype.split(".", 1)[1]
        action_taken = (
            f"Notification SMS/Portail envoyée à l'éleveur {payload.get('farmer', '')} "
            f"(statut: {status_label}, date: {payload.get('scheduled_date', '—')})"
        )
    elif etype == "vaccination.recorded":
        balance = payload.get("balance_after")
        low_warning = " [ALERTE STOCK FAIBLE]" if isinstance(balance, int) and balance < 20 else ""
        action_taken = (
            f"Carnet sanitaire mis à jour (animal #{payload.get('animal_id')}, "
            f"lot #{payload.get('batch_id')}, {payload.get('doses', 1)} dose(s)){low_warning}"
        )
    elif etype in ("account.registered", "account.status_changed", "registration.reviewed"):
        action_taken = (
            f"Journal d'audit sécurité : compte '{payload.get('username', '')}' "
            f"({payload.get('role', '')}) -> {payload.get('status', 'pending')}"
        )
    else:
        action_taken = payload.get("message") or f"Événement asynchrone traité ({etype})"

    record = {
        "event_id": event.get("event_id") or str(uuid.uuid4()),
        "event_type": etype,
        "source": event.get("source", "vet"),
        "queue": event.get("queue", os.environ.get("RABBITMQ_QUEUE", "anicare.events")),
        "timestamp": event.get("timestamp") or datetime.now(timezone.utc).isoformat(),
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "worker_node": os.environ.get("NODE_NAME") or socket.gethostname(),
        "payload": payload,
        "summary": action_taken,
        "delivery": "rabbitmq",
    }
    with _LOCK:
        PROCESSED_COUNT += 1
        PROCESSED_EVENTS.appendleft(record)
    print(f"[worker] processed {etype} ({record['event_id']}): {action_taken}", flush=True)
    return record


def _amqp_consumer_loop():
    """Background thread maintaining a persistent RabbitMQ AMQP consumer."""
    global BROKER_CONNECTED
    host = os.environ.get("RABBITMQ_HOST", "rabbitmq")
    port = int(os.environ.get("RABBITMQ_PORT", "5672"))
    user = os.environ.get("RABBITMQ_USER", "anicare")
    password = os.environ.get("RABBITMQ_PASSWORD", "anicare_mq")
    vhost = os.environ.get("RABBITMQ_VHOST", "/")
    queue = os.environ.get("RABBITMQ_QUEUE", "anicare.events")

    if pika is None:
        print("[worker] pika not installed; running HTTP inspection server only.", flush=True)
        return

    while True:
        try:
            creds = pika.PlainCredentials(user, password)
            params = pika.ConnectionParameters(
                host=host,
                port=port,
                virtual_host=vhost,
                credentials=creds,
                heartbeat=30,
                blocked_connection_timeout=30,
            )
            connection = pika.BlockingConnection(params)
            channel = connection.channel()
            channel.queue_declare(queue=queue, durable=True)
            channel.basic_qos(prefetch_count=1)
            BROKER_CONNECTED = True
            print(f"[worker] connected to RabbitMQ {host}:{port}, consuming queue '{queue}'", flush=True)

            def _on_message(ch, method, properties, body):
                try:
                    process_domain_event(body.decode("utf-8"))
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                except Exception as exc:
                    print(f"[worker] error processing message: {exc}", flush=True)
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

            channel.basic_consume(queue=queue, on_message_callback=_on_message)
            channel.start_consuming()
        except Exception as exc:
            BROKER_CONNECTED = False
            print(f"[worker] RabbitMQ connection lost or not ready ({exc}), retrying in 3s...", flush=True)
            time.sleep(3)


class WorkerHTTPHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path in ("/health", "/worker/health"):
            self._send_json(
                200,
                {
                    "status": "ok",
                    "service": os.environ.get("SERVICE_NAME", "worker"),
                    "broker_connected": BROKER_CONNECTED,
                    "processed_count": PROCESSED_COUNT,
                },
            )
        elif path in ("/whoami", "/worker/whoami"):
            self._send_json(
                200,
                {
                    "service": os.environ.get("SERVICE_NAME", "worker"),
                    "container": socket.gethostname(),
                    "node": os.environ.get("NODE_NAME") or socket.gethostname(),
                    "address": os.environ.get("SERVICE_ADDRESS", ""),
                    "broker_connected": BROKER_CONNECTED,
                },
            )
        elif path in ("/events", "/worker/events"):
            with _LOCK:
                events = list(PROCESSED_EVENTS)
                count = PROCESSED_COUNT
            self._send_json(
                200,
                {
                    "service": "worker",
                    "broker_connected": BROKER_CONNECTED,
                    "processed_count": count,
                    "events": events,
                },
            )
        else:
            self._send_json(404, {"error": "Not found", "path": path})

    def do_POST(self):
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path in ("/events", "/worker/events", "/dispatch", "/worker/dispatch"):
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Invalid JSON"})
                return
            record = process_domain_event(body)
            self._send_json(201, {"status": "processed", "event": record})
        else:
            self._send_json(404, {"error": "Not found", "path": path})

    def log_message(self, fmt, *args):
        return


def main():
    t = threading.Thread(target=_amqp_consumer_loop, daemon=True)
    t.start()
    port = int(os.environ.get("LISTEN_PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), WorkerHTTPHandler)
    print(f"[worker] HTTP server listening on 0.0.0.0:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
