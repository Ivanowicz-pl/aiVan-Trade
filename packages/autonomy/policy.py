from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CapabilityDecision:
    capability: str
    allowed: bool
    status: str
    requires_approval: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class AutonomyPolicy:
    def __init__(self, path: str | Path = "config/autonomy_policy.json") -> None:
        self.path = Path(path)
        with self.path.open("r", encoding="utf-8") as handle:
            self.raw = json.load(handle)
        self.capabilities = self.raw.get("capabilities", {})

    def evaluate(self, capability: str, approved: bool = False) -> CapabilityDecision:
        config = self.capabilities.get(capability)
        if not config:
            return CapabilityDecision(capability, False, "unknown", True, "Capability is not defined in autonomy policy.")
        status = config.get("status", "disabled")
        requires_approval = bool(config.get("requires_approval", True))
        if status == "enabled" and (not requires_approval or approved):
            return CapabilityDecision(capability, True, status, requires_approval, "Capability is enabled by policy.")
        if status == "planned":
            return CapabilityDecision(capability, False, status, requires_approval, "Capability is planned but not implemented.")
        if status == "blocked":
            return CapabilityDecision(capability, False, status, requires_approval, "Capability is hard-blocked by policy.")
        if requires_approval and not approved:
            return CapabilityDecision(capability, False, status, requires_approval, "Capability requires explicit approval.")
        return CapabilityDecision(capability, False, status, requires_approval, "Capability is disabled by policy.")

    def summary(self) -> dict[str, Any]:
        decisions = {name: self.evaluate(name).to_dict() for name in self.capabilities}
        return {
            "version": self.raw.get("version"),
            "default_mode": self.raw.get("default_mode"),
            "principle": self.raw.get("principle"),
            "capabilities": self.capabilities,
            "decisions": decisions,
            "hard_blocks": self.raw.get("hard_blocks", []),
            "autonomous_loop": self.raw.get("autonomous_loop", {}),
        }
