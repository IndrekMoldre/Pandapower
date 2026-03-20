import sys
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(override=True)

sys.path.insert(0, str(Path(__file__).parent / "CGMES_to_pandapower"))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime
import tempfile

from file_downloader import FileDownloader
from convert import CGMES_to_pandapower
from datapoint_client import DataPointClient
from reading_client import ReadingClient
from pandapower_mapper import build_mapping
from pandapower_runner import run_timeseries
from auth import fetch_jwt_token, is_token_valid

# ── Config ────────────────────────────────────────────────────────────────────
def _clean_path(val: str) -> str:
    return val.strip().strip("'\"").replace("\\\\", "\\")

EQ_URL        = os.getenv("EQ_URL", "")
TP_URL        = os.getenv("TP_URL", "")
EQ_LOCAL      = _clean_path(os.getenv("EQ_LOCAL", ""))
TP_LOCAL      = _clean_path(os.getenv("TP_LOCAL", ""))
API_BASE_URL  = os.getenv("API_BASE_URL", "")
AUTH_URL      = os.getenv("AUTH_URL", "")
CLIENT_ID     = os.getenv("CLIENT_ID", "")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "")

TMP_DIR = Path(tempfile.gettempdir()) / "pandapower_app"
EQ_PATH = TMP_DIR / "EQ.xml"
TP_PATH = TMP_DIR / "TP.xml"

# ── App state ─────────────────────────────────────────────────────────────────
# Shared in-process state (single worker)
_state: dict = {
    "net": None,
    "mapping": None,
    "token": None,
}

app = FastAPI(title="Pandapower API", version="1.0.0")


# ── Helpers ───────────────────────────────────────────────────────────────────
def get_token() -> str:
    cached = _state.get("token")
    if cached and is_token_valid(cached):
        return cached
    token = fetch_jwt_token(CLIENT_ID, CLIENT_SECRET, AUTH_URL)
    _state["token"] = token
    return token


def ensure_network():
    """Load network and mapping if not already loaded."""
    if _state["net"] is not None:
        return

    downloader = FileDownloader()

    if EQ_LOCAL:
        downloader.copy_local(EQ_LOCAL, str(EQ_PATH))
    else:
        downloader.download(EQ_URL, str(EQ_PATH))

    if TP_LOCAL:
        downloader.copy_local(TP_LOCAL, str(TP_PATH))
    else:
        downloader.download(TP_URL, str(TP_PATH))

    net = CGMES_to_pandapower(EQ=str(EQ_PATH), TP=str(TP_PATH))

    token = get_token()
    dp_client = DataPointClient(f"{API_BASE_URL}/datapoints", token=token)
    datapoints = dp_client.get_datapoints()

    mapping = build_mapping(net, datapoints)

    _state["net"] = net
    _state["mapping"] = mapping


# ── Schemas ───────────────────────────────────────────────────────────────────
class PowerFlowRequest(BaseModel):
    time_from: datetime
    time_until: datetime


class BusResult(BaseModel):
    bus: str
    vm_a_pu: float | None
    vm_b_pu: float | None
    vm_c_pu: float | None
    p_a_mw: float | None
    p_b_mw: float | None
    p_c_mw: float | None
    q_a_mvar: float | None
    q_b_mvar: float | None
    q_c_mvar: float | None


class TimestepResult(BaseModel):
    timestamp: datetime
    buses: list[BusResult]


class PowerFlowResponse(BaseModel):
    timesteps: list[TimestepResult]
    log: list[str]


# ── Endpoints ─────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {
        "status": "ok",
        "network_loaded": _state["net"] is not None,
        "mapped_datapoints": len(_state["mapping"]) if _state["mapping"] else 0,
    }


@app.post("/powerflow", response_model=PowerFlowResponse)
def run_powerflow(req: PowerFlowRequest):
    try:
        ensure_network()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Network load failed: {e}")

    net     = _state["net"]
    mapping = _state["mapping"]

    if not mapping:
        raise HTTPException(status_code=500, detail="No datapoints mapped to network elements.")

    try:
        token = get_token()
        reading_client = ReadingClient(API_BASE_URL, token=token)

        all_readings = []
        for m in mapping:
            readings = reading_client.get_readings(
                datapoint_id=m.dp_id,
                time_from=req.time_from,
                time_until=req.time_until,
                size=10000,
                sort="time,asc",
            )
            all_readings.extend(readings)

    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch readings: {e}")

    try:
        results_df, loads_df, log = run_timeseries(net, all_readings, mapping)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Power flow failed: {e}")

    # ── Build response ────────────────────────────────────────────────────────
    import re
    BUS_RE = re.compile(r"^(B\d{3})")

    timesteps = []
    for ts in sorted(results_df["timestamp"].unique()):
        bus_slice = results_df[results_df["timestamp"] == ts][["name", "vm_a_pu", "vm_b_pu", "vm_c_pu"]].copy()
        bus_slice["bus_code"] = bus_slice["name"].str.extract(r"^(B\d{3})")

        load_slice = loads_df[loads_df["timestamp"] == ts][["name", "p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"]].copy()
        load_slice["bus_code"] = load_slice["name"].str.extract(r"^(B\d{3})")

        merged = bus_slice.merge(
            load_slice.drop(columns="name"),
            on="bus_code",
            how="outer",
        ).rename(columns={"name": "bus"})

        buses = []
        for _, row in merged.iterrows():
            buses.append(BusResult(
                bus=str(row.get("bus", "")),
                vm_a_pu=_safe_float(row.get("vm_a_pu")),
                vm_b_pu=_safe_float(row.get("vm_b_pu")),
                vm_c_pu=_safe_float(row.get("vm_c_pu")),
                p_a_mw=_safe_float(row.get("p_a_mw")),
                p_b_mw=_safe_float(row.get("p_b_mw")),
                p_c_mw=_safe_float(row.get("p_c_mw")),
                q_a_mvar=_safe_float(row.get("q_a_mvar")),
                q_b_mvar=_safe_float(row.get("q_b_mvar")),
                q_c_mvar=_safe_float(row.get("q_c_mvar")),
            ))

        timesteps.append(TimestepResult(timestamp=ts, buses=buses))

    return PowerFlowResponse(timesteps=timesteps, log=log)


def _safe_float(val) -> float | None:
    try:
        return round(float(val), 4)
    except (TypeError, ValueError):
        return None