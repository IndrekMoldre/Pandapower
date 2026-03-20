from __future__ import annotations
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Tag:
    id: int
    name: str

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Tag":
        return cls(
            id=int(d["id"]),
            name=str(d["name"]),
        )
