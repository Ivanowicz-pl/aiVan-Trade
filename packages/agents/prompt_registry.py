from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PromptSpec:
    name: str
    version: str
    path: Path
    content: str


class PromptRegistry:
    def __init__(self, root: str | Path = "prompts") -> None:
        self.root = Path(root)

    def load(self, name: str, version: str) -> PromptSpec:
        path = self.root / f"{name}_{version}.md"
        if not path.exists():
            raise FileNotFoundError(f"Prompt not found: {path}")
        return PromptSpec(name=name, version=version, path=path, content=path.read_text(encoding="utf-8"))

    def list_prompts(self) -> list[PromptSpec]:
        prompts: list[PromptSpec] = []
        for path in sorted(self.root.glob("*.md")):
            stem = path.stem
            if "_" not in stem:
                continue
            name, version = stem.rsplit("_", 1)
            prompts.append(PromptSpec(name=name, version=version, path=path, content=path.read_text(encoding="utf-8")))
        return prompts

