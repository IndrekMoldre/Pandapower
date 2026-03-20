from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class ReadingDTO:
    id: Optional[int]
    time: Optional[datetime]
    value: Optional[float]
    datapointId: Optional[int]

    @staticmethod
    def from_dict(data: dict) -> "ReadingDTO":
        """
        Create ReadingDTO from API JSON response
        """
        return ReadingDTO(
            id=data.get("id"),
            time=datetime.fromisoformat(
                data["time"].replace("Z", "+00:00")
            ) if data.get("time") else None,
            value=data.get("value"),
            datapointId=data.get("datapointId"),
        )
