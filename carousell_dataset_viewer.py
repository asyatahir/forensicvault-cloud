import streamlit as st

from carousell_dataset_reader import retrieve_carousell_dataset


def show_carousell_dataset():

    st.subheader("Carousell API Retrieval")

    st.info(
        "Retrieve an existing Carousell dataset through Apify. "
        "This feature does not start a new scraping run."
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
                with st.spinner("Retrieving API dataset..."):

                    result = retrieve_carousell_dataset(
                        dataset_id.strip()
                    )

                    st.session_state["carousell_dataset_result"] = result

            except Exception:
                st.error(
                    "Dataset retrieval failed. "
                    "Check your dataset ID and API configuration."
                )

    result = st.session_state.get("carousell_dataset_result")

    if result:

        st.success("API dataset retrieved successfully.")

        col1, col2 = st.columns(2)

        col1.metric("Listing Records", result["record_count"])
        col2.metric("Evidence Size", f'{result["response_size"]} B')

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
            "Existing dataset retrieval only. "
            "Evidence has not been registered on the blockchain."
        )

        if st.button("Clear Retrieved Evidence"):
            st.session_state.pop("carousell_dataset_result", None)
            st.rerun()
