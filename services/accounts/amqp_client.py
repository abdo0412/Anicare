"""RabbitMQ asynchronous event publisher & status helper for AniCare microservices."""
import base64
from collections import deque
from datetime import datetime, timezone
import json
import os
import socket
import urllib.error
import urllib.parse
import urllib.request
import uuid

try:
    import pika  # type: ignore
except ImportError:
    pika = None

RECENT_EVENTS = deque(maxlen=50)
PUBLISHED_COUNT = 0


def _config():
    return {
        "host": os.environ.get("RABBITMQ_HOST", "localhost"),
        "port": int(os.environ.get("RABBITMQ_PORT", "5672")),
        "http_port": int(os.environ.get("RABBITMQ_HTTP_PORT", "15672")),
        "user": os.environ.get("RABBITMQ_USER", "anicare"),
        "password": os.environ.get("RABBITMQ_PASSWORD", "anicare_mq"),
        "vhost": os.environ.get("RABBITMQ_VHOST", "/"),
        "queue": os.environ.get("RABBITMQ_QUEUE", "anicare.events"),
    }


def _tcp_reachable(host, port, timeout=0.25):
    if os.environ.get("ANICARE_DISABLE_AMQP_NETWORK") == "1":
        return False
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _http_request(method, path, body=None, timeout=1.5):
    cfg = _config()
    url = f"http://{cfg['host']}:{cfg['http_port']}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    token = base64.b64encode(f"{cfg['user']}:{cfg['password']}".encode("utf-8")).decode("ascii")
    req.add_header("Authorization", f"Basic {token}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw.decode("utf-8")) if raw else None


def _publish_via_pika(cfg, body_str):
    if pika is None or not _tcp_reachable(cfg["host"], cfg["port"]):
        return False
    credentials = pika.PlainCredentials(cfg["user"], cfg["password"])
    params = pika.ConnectionParameters(
        host=cfg["host"],
        port=cfg["port"],
        virtual_host=cfg["vhost"],
        credentials=credentials,
        connection_attempts=1,
        socket_timeout=1.5,
    )
    connection = pika.BlockingConnection(params)
    try:
        channel = connection.channel()
        channel.queue_declare(queue=cfg["queue"], durable=True)
        channel.basic_publish(
            exchange="",
            routing_key=cfg["queue"],
            body=body_str.encode("utf-8"),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
            ),
        )
        return True
    finally:
        connection.close()


def _publish_via_http(cfg, body_str):
    if not _tcp_reachable(cfg["host"], cfg["http_port"]):
        return False
    vhost_enc = urllib.parse.quote(cfg["vhost"], safe="")
    queue_enc = urllib.parse.quote(cfg["queue"], safe="")
    _http_request("PUT", f"/api/queues/{vhost_enc}/{queue_enc}", {"durable": True})
    res = _http_request(
        "POST",
        f"/api/exchanges/{vhost_enc}/amq.default/publish",
        {
            "properties": {"content_type": "application/json", "delivery_mode": 2},
            "routing_key": cfg["queue"],
            "payload": body_str,
            "payload_encoding": "string",
        },
    )
    return bool(res and res.get("routed"))


def publish_event(event_type, payload, source=None):
    """Publish a domain event to RabbitMQ (`anicare.events`), with local ring-buffer fallback."""
    global PUBLISHED_COUNT
    cfg = _config()
    event = {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "source": source or os.environ.get("SERVICE_NAME", "accounts"),
        "queue": cfg["queue"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload or {},
    }
    body_str = json.dumps(event, ensure_ascii=False)

    delivered = False
    try:
        delivered = _publish_via_pika(cfg, body_str)
    except Exception:
        delivered = False

    if not delivered:
        try:
            delivered = _publish_via_http(cfg, body_str)
        except Exception:
            delivered = False

    event["delivery"] = "rabbitmq" if delivered else "local_buffer"
    PUBLISHED_COUNT += 1
    RECENT_EVENTS.appendleft(event)
    return event
