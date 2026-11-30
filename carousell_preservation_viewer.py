import json
import uuid
import streamlit as st

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone

from collection_security import (
    allow_collection_attempt,
    collection_lock
)


def show_carousell_preservation(current_user):

    if current_user.get("role") != "investigator":
        return

    st.divider()
    st.subheader("Evidence Preservation Test")

    st.caption(
        "Preserve synthetic Carousell evidence using "
        "Supabase and the Sepolia blockchain."
    )

    if st.button(
        "Preserve Synthetic Test Evidence",
        key="preserve_carousell_test",
        disabled=bool(
            st.session_state.get("carousell_preservation_result")
        )
    ):

        try:

            if not allow_collection_attempt(current_user["id"]):
                st.warning("Please wait five minutes.")
                return

            with collection_lock() as acquired:

                if not acquired:
                    st.warning("Collection system is busy.")
                    return

                from evidence_preservation import (
                    preserve_collected_evidence
                )

                case_id = (
                    "TEST-CAROUSELL-" + uuid.uuid4().hex[:8]
                )

                timestamp = datetime.now(
                    timezone.utc
                ).isoformat()

                sample = [{
                    "listingId": "9999999999",
                    "title": "SYNTHETIC - Demo Sony Camera",
                    "price": "RM 1450",
                    "sellerName": "Synthetic Test Seller",
                    "simulated": True,
                    "createdAt": timestamp
                }]

                with TemporaryDirectory() as folder:

                    path = Path(folder) / (
                        case_id + "_synthetic.json"
                    )

                    path.write_bytes(
                        json.dumps(
                            sample, indent=4
                        ).encode("utf-8")
                    )

                    evidence = {
                        "case_id": case_id,
                        "target_url": "https://example.invalid/carousell-test",
                        "title": "SYNTHETIC - Carousell Test",
                        "extraction_date": timestamp,
                        "artifact_paths": [str(path)],
                        "simulated": True
                    }

                    with st.spinner(
                        "Preserving and registering evidence..."
                    ):

                        results = preserve_collected_evidence(
                            evidence, "Carousell"
                        )

                    st.session_state[
                        "carousell_preservation_result"
                    ] = {
                        "case_id": case_id,
                        "results": results,
                        "owner_id": current_user["id"]
                    }

        except Exception:
            st.error(
                "Preservation could not be completed. "
                "Check Evidence Records before retrying."
            )

    result = st.session_state.get(
        "carousell_preservation_result"
    )

    if result and result["owner_id"] == current_user["id"]:

        st.write("Case ID:", result["case_id"])

        for item in result["results"]:

            if item["blockchain_status"] == "Registered":
                st.success("Evidence registered on blockchain.")
            else:
                st.warning("Blockchain confirmation pending.")

            st.write("Storage:", item["file_path"])
            st.code(item["sha256"], language=None)
            st.write("Transaction:", item["transaction_hash"])

        if st.button("Clear Test Result"):
            st.session_state.pop(
                "carousell_preservation_result", None
            )
            st.rerun()
