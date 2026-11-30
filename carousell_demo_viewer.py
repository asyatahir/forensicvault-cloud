
import streamlit as st
from carousell_api_collector import collect_carousell_demo


def show_carousell_demo():

    st.subheader("Carousell API Demonstration")

    st.warning(
        "Research simulation only. This feature uses synthetic "
        "listing data and does not access live Carousell listings."
    )

    with st.form("carousell_demo_form"):

        case_id = st.text_input(
            "Test Case ID",
            value="TEST-CAROUSELL-001"
        )

        st.text_input(
            "Demonstration Listing",
            value="Demo Sony Camera",
            disabled=True
        )

        submitted = st.form_submit_button(
            "Generate Demo Evidence",
            type="primary",
            use_container_width=True
        )

    if submitted:

        st.session_state.pop("carousell_demo_result", None)

        try:

            with st.spinner("Generating demonstration evidence..."):

                result = collect_carousell_demo(
                    case_id.strip()
                )

                st.session_state["carousell_demo_result"] = result

        except Exception:

            st.error(
                "Unable to generate evidence. "
                "Use a valid case ID beginning with TEST-."
            )

    result = st.session_state.get("carousell_demo_result")

    if result:

        st.success("Demonstration evidence generated successfully.")

        col1, col2 = st.columns(2)

        col1.metric(
            "Evidence Artifacts",
            len(result["artifacts"])
        )

        col2.metric(
            "Collection Mode",
            "Simulation"
        )

        st.write("**Case ID:**", result["case_id"])
        st.write("**Listing:**", result["title"])

        for artifact in result["artifacts"]:

            with st.expander(artifact["filename"]):

                st.write("**SHA-256 Hash**")

                st.code(
                    artifact["sha256"],
                    language=None
                )

                st.code(
                    artifact["data"].decode(
                        "utf-8",
                        errors="replace"
                    ),
                    language=None
                )

        st.download_button(
            "Download Evidence Package",
            data=result["archive"],
            file_name=f'{result["case_id"]}_demo.zip',
            mime="application/zip",
            use_container_width=True
        )

        st.caption(
            "Simulated artifacts are not registered in the "
            "investigation database or on the blockchain."
        )
