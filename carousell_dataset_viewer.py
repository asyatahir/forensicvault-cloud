import streamlit as st

from carousell_dataset_reader import retrieve_carousell_dataset
from collection_security import (
    allow_collection_attempt,
    collection_lock
)


def show_carousell_dataset(current_user):

    if not current_user or current_user.get("role") != "investigator":
        st.error("Unauthorized access.")
        return

    user_id = current_user["id"]

    previous = st.session_state.get("carousell_dataset_result")

    if previous and previous.get("owner_id") != user_id:
        st.session_state.pop("carousell_dataset_result", None)

    st.subheader("Carousell API Retrieval")

    st.info(
        "Retrieve existing Carousell evidence through Apify. "
        "No new scraping run is started."
    )

    with st.form("carousell_dataset_form"):

        dataset_id = st.text_input("Apify Dataset ID")

        confirmed = st.checkbox(
            "I am authorized to access and process this dataset."
        )

        submitted = st.form_submit_button(
            "Retrieve Evidence",
            type="primary",
            use_container_width=True
        )

    if submitted:

        st.session_state.pop("carousell_dataset_result", None)

        if not confirmed:
            st.warning("Please confirm authorized access.")

        elif not dataset_id.strip():
            st.warning("Please enter a dataset ID.")

        else:
            try:

                if not allow_collection_attempt(user_id):
                    st.warning(
                        "Collection limit reached. "
                        "Please wait five minutes."
                    )
                    return

                with collection_lock() as acquired:

                    if not acquired:
                        st.warning("Collection system is busy.")
                        return

                    with st.spinner("Retrieving API dataset..."):

                        result = retrieve_carousell_dataset(
                            dataset_id.strip()
                        )

                        result["owner_id"] = user_id

                        st.session_state[
                            "carousell_dataset_result"
                        ] = result

            except Exception:
                st.error(
                    "Dataset retrieval failed. "
                    "Check API configuration and dataset access."
                )

    result = st.session_state.get("carousell_dataset_result")

    if result and result.get("owner_id") == user_id:

        st.success("API dataset retrieved successfully.")

        col1, col2 = st.columns(2)

        col1.metric(
            "Listing Records",
            result["record_count"]
        )

        col2.metric(
            "Evidence Size",
            f'{result["response_size"]} B'
        )

        st.write("**Source:**", result["source_type"])
        st.write("**Retrieved at:**", result["retrieved_at"])

        st.write("**SHA-256 Hash**")
        st.code(result["sha256"], language=None)

        st.download_button(
            "Download Original API Response",
            data=result["raw_response"],
            file_name="carousell_evidence.json",
            mime="application/json",
            use_container_width=True
        )

        st.caption(
            "Retrieved evidence is held temporarily "
            "in your session. No blockchain registration "
            "has been performed."
        )

        if st.button("Clear Retrieved Evidence"):
            st.session_state.pop(
                "carousell_dataset_result", None
            )
            st.rerun()
