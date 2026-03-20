from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional, List

from tag import Tag


def _parse_dt(value: Any) -> Optional[datetime]:
    if not value:
        return None

    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

    s = str(value).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"

    return datetime.fromisoformat(s)


@dataclass(frozen=True, slots=True)
class DataPoint:
    id: int
    name: str
    identifier: str

    dataType: Optional[str]
    unit: Optional[str]
    upperLimit: Optional[float]
    lowerLimit: Optional[float]
    diffThreshold: Optional[float]

    lastReadingTime: Optional[datetime]
    lastReadingValue: Optional[float]

    controllable: Optional[bool]

    readingRetentionTime: Optional[int]
    prognosisRetentionTime: Optional[int]
    controlValueRetentionTime: Optional[int]

    lastControlValueId: Optional[int]
    lastPrognosisId: Optional[int]

    tags: List[Tag]
    prosumerId: Optional[int]

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DataPoint":
        def _opt_float(x: Any) -> Optional[float]:
            return None if x is None else float(x)

        def _opt_int(x: Any) -> Optional[int]:
            return None if x is None else int(x)

        def _opt_bool(x: Any) -> Optional[bool]:
            return None if x is None else bool(x)

        return cls(
            id=int(d["id"]),
            name=str(d["name"]),
            identifier=str(d["identifier"]),
            dataType=d.get("dataType"),
            unit=d.get("unit"),
            upperLimit=_opt_float(d.get("upperLimit")),
            lowerLimit=_opt_float(d.get("lowerLimit")),
            diffThreshold=_opt_float(d.get("diffThreshold")),
            lastReadingTime=_parse_dt(d.get("lastReadingTime")),
            lastReadingValue=_opt_float(d.get("lastReadingValue")),
            controllable=_opt_bool(d.get("controllable")),
            readingRetentionTime=_opt_int(d.get("readingRetentionTime")),
            prognosisRetentionTime=_opt_int(d.get("prognosisRetentionTime")),
            controlValueRetentionTime=_opt_int(d.get("controlValueRetentionTime")),
            lastControlValueId=_opt_int(d.get("lastControlValueId")),
            lastPrognosisId=_opt_int(d.get("lastPrognosisId")),
            tags=[Tag.from_dict(t) for t in d.get("tags", [])],
            prosumerId=_opt_int(d.get("prosumerId")),
        )
