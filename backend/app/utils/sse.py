from __future__ import annotations

import json
from typing import Any


def encode_sse(event: str, data: dict[str, Any], event_id: int | None = None) -> str:
    """Encode one named event using the Server-Sent Events format."""
    payload = json.dumps(data, ensure_ascii=False)
    id_line = f"id: {event_id}\n" if event_id is not None else ""
    return f"{id_line}event: {event}\ndata: {payload}\n\n"


def encode_heartbeat() -> str:
    """SSE comments keep intermediaries from treating the stream as idle."""
    return ": heartbeat\n\n"
