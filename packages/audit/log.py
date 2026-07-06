from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from packages.domain.models import AuditEvent


class AuditLog:
    def __init__(self, path: str | Path = "data/audit.jsonl") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, event_type: str, payload: dict[str, Any], cycle_id: str | None = None) -> AuditEvent:
        previous_hash = self.last_hash()
        event = AuditEvent(
            event_type=event_type,
            payload=payload,
            cycle_id=cycle_id,
            previous_hash=previous_hash,
        )
        body = event.to_dict()
        body["event_hash"] = None
        encoded = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
        event.event_hash = hashlib.sha256(encoded).hexdigest()
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
        return event

    def read_all(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        events: list[dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    events.append(json.loads(line))
        return events

    def last_hash(self) -> str | None:
        events = self.read_all()
        if not events:
            return None
        return events[-1].get("event_hash")

    def verify_chain(self) -> bool:
        previous_hash: str | None = None
        for event in self.read_all():
            stored_hash = event.get("event_hash")
            event["event_hash"] = None
            event["previous_hash"] = previous_hash
            encoded = json.dumps(event, sort_keys=True, ensure_ascii=False).encode("utf-8")
            if hashlib.sha256(encoded).hexdigest() != stored_hash:
                return False
            previous_hash = stored_hash
        return True

