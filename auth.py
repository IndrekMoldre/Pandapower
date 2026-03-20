import base64
import json
import time

import requests

GRANT_TYPE = "client_credentials"


def fetch_jwt_token(client_id: str, client_secret: str, url: str) -> str:
    payload = {
        "grant_type": GRANT_TYPE,
        "client_id": client_id,
        "client_secret": client_secret,
    }
    resp = requests.post(url, data=payload)
    resp.raise_for_status()

    token = resp.json().get("access_token")
    if not token:
        raise KeyError(f"'access_token' not found in response: {resp.json()}")
    return token


def is_token_valid(token: str, leeway_seconds: int = 10) -> bool:
    try:
        _, payload_b64, _ = token.split(".")
        padded = payload_b64 + "=" * (4 - len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded))
        exp = payload.get("exp")
        if exp is None:
            return True
        return time.time() < (exp - leeway_seconds)
    except Exception:
        return False


def get_valid_token(client_id: str, client_secret: str, token_url: str) -> str:
    """
    Returns a valid token from session state, refreshing if expired or missing.
    """
    import streamlit as st
    cached = st.session_state.get("api_token")
    if cached and is_token_valid(cached):
        return cached

    token = fetch_jwt_token(client_id, client_secret, token_url)
    st.session_state.api_token = token
    return token