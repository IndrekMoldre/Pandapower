import sys
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(override=True)

import streamlit as st
import requests
from datetime import datetime, timedelta
import tempfile
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent / "CGMES_to_pandapower"))

from file_downloader import FileDownloader
from convert import CGMES_to_pandapower
from datapoint import DataPoint
from datapoint_client import DataPointClient
from reading_client import ReadingClient
from pandapower_mapper import build_mapping
from pandapower_runner import run_timeseries
from auth import fetch_jwt_token, is_token_valid

# ── Constants ─────────────────────────────────────────────────────────────────
TMP_DIR = Path(tempfile.gettempdir()) / "pandapower_app"
EQ_PATH = TMP_DIR / "EQ.xml"
TP_PATH = TMP_DIR / "TP.xml"

# ── Config from env ───────────────────────────────────────────────────────────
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

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(page_title="Pandapower Analysis", layout="centered")
st.title("⚡ Pandapower Load Flow Analysis")


# ── Helpers ───────────────────────────────────────────────────────────────────
def get_token() -> str:
    """Return a valid token from session state, refreshing if needed."""
    cached = st.session_state.get("api_token")
    if cached and is_token_valid(cached):
        return cached
    token = fetch_jwt_token(CLIENT_ID, CLIENT_SECRET, AUTH_URL)
    st.session_state.api_token = token
    return token


def fetch_all_readings(client: ReadingClient, dp_id: int, time_from, time_until):
    return client.get_readings(
        datapoint_id=dp_id,
        time_from=time_from,
        time_until=time_until,
        size=10000,
        sort="time,asc",
    )


def download_and_convert(eq_url: str, tp_url: str) -> None:
    downloader = FileDownloader()

    if EQ_LOCAL:
        with st.spinner(f"Loading EQ from local path: {EQ_LOCAL}..."):
            downloader.copy_local(EQ_LOCAL, str(EQ_PATH))
    else:
        with st.spinner("Downloading EQ file..."):
            downloader.download(eq_url, str(EQ_PATH))

    if TP_LOCAL:
        with st.spinner(f"Loading TP from local path: {TP_LOCAL}..."):
            downloader.copy_local(TP_LOCAL, str(TP_PATH))
    else:
        with st.spinner("Downloading TP file..."):
            downloader.download(tp_url, str(TP_PATH))

    with st.spinner("Converting to pandapower network..."):
        net = CGMES_to_pandapower(EQ=str(EQ_PATH), TP=str(TP_PATH))

    with st.spinner("Fetching datapoints from API..."):
        token = get_token()
        dp_client = DataPointClient(f"{API_BASE_URL}/datapoints", token=token)
        datapoints = dp_client.get_datapoints()

    with st.spinner("Building datapoint mapping..."):
        mapping = build_mapping(net, datapoints)

    st.session_state.net        = net
    st.session_state.mapping    = mapping
    st.session_state.datapoints = datapoints
    st.session_state.eq_url     = eq_url
    st.session_state.tp_url     = tp_url


# ── Step 1: Network Files ─────────────────────────────────────────────────────
if "net" not in st.session_state or st.session_state.get("show_file_form"):

    if "net" not in st.session_state and not st.session_state.get("show_file_form"):
        try:
            download_and_convert(EQ_URL, TP_URL)
            st.session_state.show_file_form = False
            st.rerun()
        except Exception as e:
            st.error(f"Auto-load failed: {e}")
            st.session_state.show_file_form = True

    if st.session_state.get("show_file_form"):
        st.header("1. Network Files")
        with st.form("file_urls_form"):
            eq_url = st.text_input("EQ file URL", value=EQ_URL)
            tp_url = st.text_input("TP file URL", value=TP_URL)
            submitted = st.form_submit_button("⬇ Download & Load Network")

        if submitted:
            if not eq_url and not EQ_LOCAL:
                st.error("Please provide an EQ URL or set EQ_LOCAL in .env")
            elif not tp_url and not TP_LOCAL:
                st.error("Please provide a TP URL or set TP_LOCAL in .env")
            else:
                try:
                    download_and_convert(eq_url, tp_url)
                    st.session_state.show_file_form = False
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to load network: {e}")

    st.stop()

else:
    net        = st.session_state.net
    mapping    = st.session_state.mapping
    datapoints = st.session_state.datapoints

    with st.sidebar:
        st.success("✅ Network loaded")
        st.caption(f"Buses: {len(net.bus)}")
        st.caption(f"Lines: {len(net.line)}")
        st.caption(f"Transformers: {len(net.trafo)}")
        st.caption(f"Asymmetric loads: {len(net.asymmetric_load)}")
        st.divider()
        st.caption(f"📡 Datapoints fetched: {len(datapoints)}")
        st.caption(f"🔗 Datapoints mapped: {len(mapping)}")
        if len(mapping) == 0:
            st.warning("No datapoints mapped!")
        if st.button("🔄 Reload network files"):
            st.session_state.show_file_form = True
            st.rerun()
        with st.expander("View mapping"):
            st.dataframe(pd.DataFrame([{
                "dp_id":      m.dp_id,
                "identifier": m.identifier,
                "bus_code":   m.bus_code,
                "signal":     m.signal,
                "phase":      m.phase,
                "field":      m.field,
                "net_index":  m.net_index,
            } for m in mapping]))

    # ── Step 2: Time Range ────────────────────────────────────────────────────
    st.header("1. Select Time Range")

    now          = datetime.now()
    one_hour_ago = now - timedelta(hours=1)

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start date", value=one_hour_ago.date())
        start_time = st.time_input("Start time", value=one_hour_ago.replace(second=0, microsecond=0).time())
    with col2:
        end_date = st.date_input("End date", value=now.date())
        end_time = st.time_input("End time", value=now.replace(second=0, microsecond=0).time())

    start_dt = datetime.combine(start_date, start_time)
    end_dt   = datetime.combine(end_date, end_time)

    if end_dt <= start_dt:
        st.error("End date/time must be after start date/time.")
        time_ready = False
    else:
        st.success(f"Selected range: `{start_dt}` → `{end_dt}` ({int((end_dt - start_dt).total_seconds() / 3600)}h)")
        time_ready = True

    st.divider()

    # ── Step 3: Run Analysis ──────────────────────────────────────────────────
    st.header("2. Run Power Flow")

    if st.button("▶ Fetch Data & Run Power Flow", disabled=not time_ready):
        try:
            token = get_token()
            reading_client = ReadingClient(API_BASE_URL, token=token)
            all_readings = []

            progress = st.progress(0, text="Fetching readings...")
            for i, m in enumerate(mapping):
                readings = fetch_all_readings(reading_client, m.dp_id, start_dt, end_dt)
                all_readings.extend(readings)
                progress.progress((i + 1) / len(mapping), text=f"Fetching readings... ({i+1}/{len(mapping)})")
            progress.empty()

            st.info(f"Fetched {len(all_readings)} readings total.")
            unique_timestamps = len(set(r.time for r in all_readings if r.time is not None))
            st.info(f"Unique timestamps: {unique_timestamps}")

            with st.spinner("Running power flow for each timestamp..."):
                results_df, loads_df, log = run_timeseries(net, all_readings, mapping)

            st.success(f"Done! {results_df['timestamp'].nunique()} timestamps computed.")

            with st.expander("Run log"):
                for line in log:
                    st.text(line)

            st.session_state.results_df = results_df
            st.session_state.loads_df   = loads_df

        except Exception as e:
            st.error(f"Run failed: {e}")

    # ── Results viewer ────────────────────────────────────────────────────────
    if "results_df" in st.session_state:
        results_df = st.session_state.results_df
        loads_df   = st.session_state.loads_df

        timestamps = sorted(results_df["timestamp"].unique())

        st.divider()
        st.subheader("Results Viewer")

        ts_index = st.slider(
            "Timestamp",
            min_value=0,
            max_value=len(timestamps) - 1,
            value=0,
            format="%d",
        )
        selected_ts = timestamps[ts_index]
        st.caption(f"📅 {selected_ts}")

        bus_slice = results_df[results_df["timestamp"] == selected_ts][["name", "vm_a_pu", "vm_b_pu", "vm_c_pu"]].copy()
        bus_slice["bus_code"] = bus_slice["name"].str.extract(r"^(B\d{3})")

        load_slice = loads_df[loads_df["timestamp"] == selected_ts][["name", "p_a_mw", "p_b_mw", "p_c_mw", "q_a_mvar", "q_b_mvar", "q_c_mvar"]].copy()
        load_slice["bus_code"] = load_slice["name"].str.extract(r"^(B\d{3})")

        merged = bus_slice.merge(
            load_slice.drop(columns="name"),
            on="bus_code",
            how="outer"
        ).drop(columns="bus_code").rename(columns={"name": "bus"}).round(4)

        st.dataframe(merged, use_container_width=True, hide_index=True)

    # ── Download button ───────────────────────────────────────────────────────
    if "results_df" in st.session_state:
        import json
        import re

        results_df = st.session_state.results_df
        loads_df   = st.session_state.loads_df

        def build_json_response() -> str:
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
                ).rename(columns={"name": "bus"}).round(4)

                buses = []
                for _, row in merged.iterrows():
                    buses.append({
                        "bus":      str(row.get("bus", "")),
                        "vm_a_pu":  _safe_float(row.get("vm_a_pu")),
                        "vm_b_pu":  _safe_float(row.get("vm_b_pu")),
                        "vm_c_pu":  _safe_float(row.get("vm_c_pu")),
                        "p_a_mw":   _safe_float(row.get("p_a_mw")),
                        "p_b_mw":   _safe_float(row.get("p_b_mw")),
                        "p_c_mw":   _safe_float(row.get("p_c_mw")),
                        "q_a_mvar": _safe_float(row.get("q_a_mvar")),
                        "q_b_mvar": _safe_float(row.get("q_b_mvar")),
                        "q_c_mvar": _safe_float(row.get("q_c_mvar")),
                    })

                timesteps.append({
                    "timestamp": ts.isoformat() if hasattr(ts, "isoformat") else str(ts),
                    "buses": buses,
                })

            return json.dumps({"timesteps": timesteps}, indent=2)

        def _safe_float(val):
            try:
                return round(float(val), 4)
            except (TypeError, ValueError):
                return None

        st.download_button(
            label="⬇ Download results as JSON",
            data=build_json_response(),
            file_name=f"powerflow_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
        )