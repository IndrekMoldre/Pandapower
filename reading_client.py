from __future__ import annotations

import requests
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Union

from reading_dto import ReadingDTO


IsoLike = Union[str, datetime]


def to_iso_z(dt: IsoLike) -> str:
    if isinstance(dt, str):
        return dt
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class ReadingClient:
    def __init__(
        self,
        api_base_url: str,
        *,
        token: Optional[str] = None,
        timeout: float = 30.0,
        headers: Optional[Dict[str, str]] = None,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({"Accept": "application/json"})

        if headers:
            self.session.headers.update(headers)

        if token:
            self.session.headers.update({"Authorization": f"Bearer {token}"})

    def get_readings(
        self,
        datapoint_id: Optional[int] = None,
        value_greater_than: Optional[float] = None,
        time_from: Optional[IsoLike] = None,
        time_until: Optional[IsoLike] = None,
        page: int = 0,
        size: int = 500,
        sort: str = "time,asc",
        group_by_time: Optional[int] = None,
    ) -> List[ReadingDTO]:

        url = f"{self.api_base_url}/readings"

        params: Dict[str, Any] = {
            "page": page,
            "size": size,
            "sort": sort,
        }

        if datapoint_id is not None:
            params["datapointId.equals"] = datapoint_id
        if value_greater_than is not None:
            params["value.greaterThan"] = value_greater_than
        if time_from is not None:
            params["time.greaterThanOrEqual"] = to_iso_z(time_from)
        if time_until is not None:
            params["time.lessThanOrEqual"] = to_iso_z(time_until)
        if group_by_time is not None:
            params["groupByTime"] = group_by_time

        resp = self.session.get(url, params=params, timeout=self.timeout)

        if not resp.ok:
            raise requests.HTTPError(
                f"{resp.status_code} error for {resp.url}\nResponse body:\n{resp.text}",
                response=resp,
            )

        return [ReadingDTO.from_dict(item) for item in resp.json()]