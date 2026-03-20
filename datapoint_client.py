from __future__ import annotations

import requests
from typing import List, Optional

from datapoint import DataPoint


class DataPointClient:
    def __init__(
        self,
        url: str,
        *,
        token: Optional[str] = None,
        timeout: float = 20.0,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.url = url
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({"Accept": "application/json"})

        if token:
            self.session.headers.update({"Authorization": f"Bearer {token}"})

    def get_datapoints(self) -> List[DataPoint]:
        response = self.session.get(self.url, timeout=self.timeout)
        response.raise_for_status()

        payload = response.json()
        if not isinstance(payload, list):
            raise TypeError(f"Expected list response, got {type(payload).__name__}")

        return [DataPoint.from_dict(item) for item in payload]

    @staticmethod
    def by_identifier(points: List[DataPoint], identifier: str) -> DataPoint | None:
        return next((p for p in points if p.identifier == identifier), None)

    @staticmethod
    def filter_by_tag(points: List[DataPoint], tag_name: str) -> List[DataPoint]:
        return [p for p in points if any(tag.name == tag_name for tag in p.tags)]