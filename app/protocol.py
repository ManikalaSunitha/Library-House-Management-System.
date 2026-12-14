"""One UTF-8 JSON object per newline, in each direction."""
import json
import socket
from domain import RequestError

LIMIT = 8192
REPLY_LIMIT = 65536


def receive(stream, limit=LIMIT):
    line = stream.readline(limit + 1)
    if not line.endswith(b"\n") or len(line) > limit:
        raise RequestError("Incomplete or oversized message.")
    try:
        message = json.loads(line.decode("utf-8"))
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise RequestError("Invalid JSON message.") from exc
    if not isinstance(message, dict):
        raise RequestError("Expected a JSON object.")
    return message


def send(sock, message, limit=LIMIT):
    raw = json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n"
    if len(raw) > limit:
        raise RequestError("Message is too large.")
    sock.sendall(raw)


def request(message, port=5000):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        send(sock, message)
        with sock.makefile("rb") as stream:
            return receive(stream, REPLY_LIMIT)

