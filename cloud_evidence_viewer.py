
import hashlib
import streamlit as st

from collection_database import get_collected_evidence
from evidence_reader import read_evidence
from report_generator import generate_evidence_report


def show_cloud_evidence():

    try:
        records = get_collected_evidence()
    except Exception:
        st.error("Unable to retrieve cloud evidence.")
        return

    if not records:
        st.info("No collected evidence found.")
        return

    registered = sum(
        r["blockchain_status"] == "Registered"
        for r in records
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Files", len(records))
    col2.metric("Registered", registered)
    col3.metric("Pending / Other", len(records) - registered)

    search = st.text_input(
        "Search by Case ID",
        placeholder="Enter case ID...",
        key="cloud_case_search"
    )

    platform = st.selectbox(
        "Filter by Platform",
        ["All", "Carousell", "Telegram", "IIUM Souq"],
        key="cloud_platform_filter"
    )

    method = st.selectbox(
        "Filter by Collection Method",
        ["All", "Automatic", "Manual"],
        key="cloud_method_filter"
    )

    filtered = [
        record for record in records
        if search.lower() in record["case_id"].lower()
        and (
            platform == "All"
            or record["platform"] == platform
        )
        and (
            method == "All"
            or record.get("collection_method") == method
        )
    ]

    if not filtered:
        st.info("No matching evidence found.")
        return

    cases = {}

    for record in filtered:
        cases.setdefault(
            record["case_id"], []
        ).append(record)

    import re

    for case_id, items in cases.items():

        # Keep supporting artifacts available for PDF generation.
        all_case_items = [
            record for record in records
            if record["case_id"] == case_id
        ]

        primary_prefixes = {
            record["original_filename"][:-5]
            for record in items
            if record["platform"] == "Carousell"
            and record["original_filename"].endswith(
                "_carousell_api.json"
            )
        }

        def is_supporting_artifact(record):

            if record["platform"] != "Carousell":
                return False

            filename = record["original_filename"]

            for prefix in primary_prefixes:

                if filename == prefix + "_metadata.json":
                    return True

                if (
                    filename.startswith(prefix + "_image_")
                    and filename.lower().endswith(
                        (".jpg", ".jpeg", ".png")
                    )
                ):
                    return True

            return False

        items = [
            record for record in items
            if not is_supporting_artifact(record)
        ]

        if not items:
            continue


        with st.expander(
            f"{case_id} — {len(items)} Evidence Record(s)"
        ):

            for item in items:

                evidence_id = item["id"]

                st.markdown(
                    "**" + item["original_filename"] + "**"
                )

                st.write("Platform:", item["platform"])
                st.write("Source URL:", item["target_url"])
                method_label = item.get(
                    "collection_method", "Unknown"
                )

                st.write("Collection Method:", method_label)

                if method_label == "Manual":
                    st.write("Preserved at:", item["captured_at"])
                else:
                    st.write("Captured at:", item["captured_at"])

                capture_status = item.get(
                    "capture_status", "Unreviewed"
                )

                if capture_status == "Invalid":
                    st.error(
                        "Invalid capture: Do not rely on this "
                        "file as evidence of the reported content."
                    )
                elif capture_status == "Reviewed":
                    st.info("Capture Status: Reviewed")
                else:
                    st.warning("Capture Status: Unreviewed")

                notes = item.get("investigation_notes")

                if notes:
                    st.write("Investigation Notes:")
                    st.text(notes)

                st.write("SHA-256 Hash")
                st.code(item["sha256"], language=None)

                status = item["blockchain_status"]

                if status == "Registered":
                    st.success("Blockchain status: Registered")
                else:
                    st.warning(f"Blockchain status: {status}")

                if item["transaction_hash"]:
                    st.write("Transaction Hash")
                    st.code(
                        item["transaction_hash"],
                        language=None
                    )

                if st.checkbox(
                    "Retrieve & Verify Evidence",
                    key=f"retrieve_{evidence_id}"
                ):

                    try:
                        file_bytes = read_evidence(
                            item["file_path"]
                        )

                        actual_hash = hashlib.sha256(
                            file_bytes
                        ).hexdigest()

                        if actual_hash != item["sha256"]:
                            st.error(
                                "Integrity verification failed."
                            )
                        else:
                            st.success(
                                "File integrity verified: SHA-256 matches stored hash."
                            )

                            filename = item["original_filename"]

                            if filename.lower().endswith((".png", ".jpg", ".jpeg")):
                                st.image(file_bytes)

                            elif filename.lower().endswith(".txt"):
                                st.text_area(
                                    "Evidence Preview",
                                    file_bytes.decode(
                                        "utf-8",
                                        errors="replace"
                                    ),
                                    height=250,
                                    disabled=True,
                                    key=f"preview_{evidence_id}"
                                )

                            elif filename.lower().endswith(".json"):
                                import json

                                try:
                                    json_data = json.loads(
                                        file_bytes.decode("utf-8")
                                    )

                                    st.write("Structured Evidence Preview")
                                    st.json(json_data, expanded=False)

                                except (ValueError, UnicodeError):
                                    st.warning(
                                        "JSON preview unavailable. "
                                        "The original file can still be downloaded."
                                    )

                            if filename.lower().endswith(
                                (".json", ".txt")
                            ) and (
                                capture_status != "Invalid"
                                and not filename.lower().endswith(
                                    "_metadata.json"
                                )
                            ):

                                try:
                                    evidence_images = []

                                    if (
                                        item["platform"] == "Carousell"
                                        and filename.endswith(
                                            "_carousell_api.json"
                                        )
                                    ):
                                        prefix = filename[:-5]

                                        matching_images = [
                                            photo for photo in all_case_items
                                            if photo["platform"] == "Carousell"
                                            and photo["target_url"] == item["target_url"]
                                            and photo["original_filename"].startswith(
                                                prefix + "_image_"
                                            )
                                            and photo["original_filename"].lower().endswith(
                                                (".jpg", ".jpeg", ".png")
                                            )
                                            and photo.get("capture_status") != "Invalid"
                                        ]

                                        matching_images.sort(
                                            key=lambda photo:
                                            photo["original_filename"]
                                        )

                                        for photo in matching_images[:3]:
                                            try:
                                                image_bytes = read_evidence(
                                                    photo["file_path"]
                                                )

                                                image_hash = hashlib.sha256(
                                                    image_bytes
                                                ).hexdigest()

                                                if image_hash != photo["sha256"]:
                                                    st.warning(
                                                        "A photograph failed "
                                                        "integrity verification."
                                                    )
                                                    continue

                                                evidence_images.append({
                                                    "data": image_bytes,
                                                    "filename": photo["original_filename"],
                                                    "sha256": image_hash,
                                                    "status": photo["blockchain_status"],
                                                    "transaction_hash": photo.get(
                                                        "transaction_hash"
                                                    )
                                                })

                                            except Exception:
                                                st.warning(
                                                    "A preserved photograph "
                                                    "could not be retrieved."
                                                )

                                    pdf_bytes = generate_evidence_report(
                                        case_id=item["case_id"],
                                        source=item["platform"],
                                        target_url=item["target_url"],
                                        evidence_hash=actual_hash,
                                        collection_time=item["captured_at"],
                                        verification_status=(
                                            "SHA-256 matches stored hash. "
                                            f"Recorded blockchain status: {status}. "
                                            f"Capture status: {capture_status}. "
                                            "Independent blockchain verification "
                                            "not performed during report generation."
                                        ),
                                        transaction_hash=item.get(
                                            "transaction_hash"
                                        ),
                                        evidence_content=file_bytes,
                                        original_filename=filename,
                                        evidence_images=evidence_images
                                    )

                                    st.download_button(
                                        "Download Evidence Report (PDF)",
                                        data=pdf_bytes,
                                        file_name=(
                                            f"ForensicVault_{evidence_id}_Report.pdf"
                                        ),
                                        mime="application/pdf",
                                        key=f"pdf_report_{evidence_id}",
                                        type="primary"
                                    )

                                except Exception:
                                    st.warning(
                                        "PDF report generation unavailable. "
                                        "Original evidence remains available."
                                    )

                            st.download_button(
                                "Download Original Evidence",
                                data=file_bytes,
                                file_name=filename,
                                mime="application/octet-stream",
                                key=f"download_cloud_{evidence_id}"
                            )

                    except Exception:
                        st.error("Unable to retrieve evidence file.")

                st.divider()
