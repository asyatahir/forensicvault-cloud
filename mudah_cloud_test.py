import streamlit as st
import requests
import time
from datetime import datetime, timezone

st.set_page_config(
    page_title="Mudah Cloud Diagnostic",
    page_icon="🔍"
)

st.title("Mudah.my Cloud Connectivity Test")

st.info(
    "ForensicVault FYP network diagnostic only. "
    "No listing extraction or evidence collection."
)

URL = "https://www.mudah.my/iphone-16-256gb-116418703.htm"

st.write("Target:", URL)

if st.button("Test Cloud Connection"):
    start = time.monotonic()

    try:
        response = requests.head(
            URL,
            timeout=(10, 20),
            allow_redirects=False
        )

        elapsed = time.monotonic() - start

        st.write({
            "http_status": response.status_code,
            "response_time_seconds": round(elapsed, 2),
            "content_type": response.headers.get("Content-Type"),
            "server": response.headers.get("Server"),
            "tested_at": datetime.now(timezone.utc).isoformat()
        })

        if response.status_code == 200:
            st.success("Individual listing endpoint is reachable.")

        elif response.status_code in (401, 403, 429):
            st.warning("Access restricted or rate limited.")

        elif 300 <= response.status_code < 400:
            st.warning("Server returned a redirect.")

        else:
            st.warning("Unexpected HTTP response.")

    except requests.exceptions.Timeout:
        st.error("NETWORK_TIMEOUT")

    except requests.exceptions.ConnectionError:
        st.error("CONNECTION_ERROR")

    except requests.exceptions.RequestException:
        st.error("REQUEST_FAILED")

st.caption(
    "Connectivity does not establish permission "
    "or live scraping compatibility."
)
