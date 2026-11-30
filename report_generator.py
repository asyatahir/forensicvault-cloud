
from io import BytesIO
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)


def generate_evidence_report(
    case_id,
    source,
    target_url,
    evidence_hash,
    collection_time,
    verification_status="Not verified",
    transaction_hash=None,
    evidence_content=None,
    original_filename=None,
    evidence_images=None
):
    """Generate a forensic evidence summary PDF in memory."""

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=19,
        leading=24,
        textColor=colors.HexColor("#173A70"),
        alignment=TA_CENTER,
        spaceAfter=12
    )

    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=14,
        wordWrap="CJK"
    )

    story = []

    story.append(Paragraph("FORENSICVAULT", title_style))
    story.append(Paragraph(
        "Digital Forensic Evidence Preservation Report",
        styles["Heading2"]
    ))
    story.append(Spacer(1, 18))

    def safe(value):
        return escape(str(value)) if value is not None else "Not available"

    rows = [
        ["Field", "Details"],
        ["Case ID", safe(case_id)],
        ["Evidence Source", safe(source)],
        ["Target URL", safe(target_url)],
        ["SHA-256 Hash", safe(evidence_hash)],
        ["Collection Time", safe(collection_time)],
        ["Verification Status", safe(verification_status)],
        ["Blockchain Transaction", safe(transaction_hash)],
        [
            "Report Generated",
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        ],
    ]

    table_data = [
        [
            Paragraph(str(field), body_style),
            Paragraph(str(value), body_style)
        ]
        for field, value in rows
    ]

    table = Table(table_data, colWidths=[135, 355], repeatRows=1)

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173A70")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white, colors.HexColor("#F1F5FA")
        ]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))

    story.append(table)
    story.append(Spacer(1, 22))

    if original_filename:
        story.append(Paragraph(
            "Original Evidence File", styles["Heading3"]
        ))
        story.append(Paragraph(
            safe(original_filename), body_style
        ))

    if evidence_content is not None:
        story.append(Spacer(1, 12))
        story.append(Paragraph(
            "Extracted Evidence Content", styles["Heading2"]
        ))

        import json

        try:
            content = json.loads(
                evidence_content.decode("utf-8")
            )
        except (ValueError, UnicodeError):
            content = evidence_content.decode(
                "utf-8", errors="replace"
            )

        field_labels = {
            "title": "Product Name",
            "price": "Price",
            "sellerName": "Seller Name",
            "sellerProfileUrl": "Seller Profile",
            "listingId": "Listing ID",
            "listingUrl": "Listing URL",
            "description": "Description",
            "condition": "Condition",
            "scrapedAt": "Reported Capture Time",
            "postedAt": "Posted At",
            "message_id": "Message ID",
            "text": "Message Content",
            "timestamp": "Timestamp",
            "source_url": "Source URL"
        }

        def render_content(value, depth=0):
            if isinstance(value, dict):
                for key, item in value.items():
                    label = field_labels.get(
                        key,
                        key.replace("_", " ").title()
                    )

                    story.append(Paragraph(
                        "<b>" + safe(label) + "</b>",
                        body_style
                    ))

                    render_content(item, depth + 1)

            elif isinstance(value, list):
                for index, item in enumerate(value, 1):
                    story.append(Spacer(1, 8))
                    story.append(Paragraph(
                        f"Record {index}",
                        styles["Heading3"]
                    ))
                    render_content(item, depth + 1)

            else:
                text = safe(value).replace("\\n", "<br/>")
                story.append(Paragraph(text, body_style))
                story.append(Spacer(1, 7))

        def add_section(title, fields):
            story.append(Spacer(1, 12))

            heading = ParagraphStyle(
                "SectionHeading",
                parent=body_style,
                textColor=colors.white,
                fontSize=11,
                leading=15
            )

            header = Table(
                [[Paragraph(safe(title), heading)]],
                colWidths=[490]
            )

            header.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1),
                 colors.HexColor("#173A70")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8)
            ]))

            story.append(header)
            story.append(Spacer(1, 5))

            for label, value in fields:
                story.append(Paragraph(
                    "<b>" + safe(label) + "</b>",
                    body_style
                ))

                if isinstance(value, list):
                    value = ", ".join(
                        str(v) for v in value
                    )

                if value is None or value == "":
                    value = "Not available"

                story.append(Paragraph(
                    safe(value).replace("\\n", "<br/>"),
                    body_style
                ))

                story.append(Spacer(1, 6))

        is_carousell_listing = (
            source == "Carousell"
            and isinstance(content, list)
            and len(content) > 0
            and isinstance(content[0], dict)
            and "listingId" in content[0]
        )

        if is_carousell_listing:
            from reportlab.platypus import Image as PDFImage

            story.append(Spacer(1, 12))
            story.append(Paragraph(
                "Preserved Product Photographs",
                styles["Heading2"]
            ))

            if not evidence_images:
                story.append(Paragraph(
                    "No verified photograph files are available "
                    "for this acquisition.",
                    body_style
                ))

            for index, photo in enumerate(
                evidence_images or [], 1
            ):
                try:
                    image = PDFImage(
                        BytesIO(photo["data"])
                    )

                    scale = min(
                        350 / image.imageWidth,
                        280 / image.imageHeight,
                        1
                    )

                    image.drawWidth = image.imageWidth * scale
                    image.drawHeight = image.imageHeight * scale
                    image.hAlign = "CENTER"

                    story.append(Spacer(1, 10))
                    story.append(Paragraph(
                        f"Photograph {index}",
                        styles["Heading3"]
                    ))

                    story.append(image)

                    story.append(Paragraph(
                        "Original file: " +
                        safe(photo["filename"]),
                        body_style
                    ))

                    story.append(Paragraph(
                        "SHA-256: " +
                        safe(photo["sha256"]),
                        body_style
                    ))

                    story.append(Paragraph(
                        "Recorded blockchain status: " +
                        safe(photo["status"]),
                        body_style
                    ))

                    story.append(Paragraph(
                        "Transaction: " +
                        safe(photo["transaction_hash"]),
                        body_style
                    ))

                except Exception:
                    story.append(Paragraph(
                        "Photograph preview unavailable.",
                        body_style
                    ))


            for listing in content:

                add_section("01 - Seller Profile", [
                    ("Seller Username",
                     listing.get("sellerName")),
                    ("Store / Display Name",
                     listing.get("storeName")),
                    ("Seller Profile URL",
                     listing.get("sellerProfileUrl")),
                    ("Seller Rating",
                     listing.get("sellerRating")),
                    ("Total Seller Reviews",
                     listing.get("sellerReviewCount")),
                    ("Seller Account Age",
                     listing.get("sellerAccountAge")),
                    ("Seller Location",
                     listing.get("location"))
                ])

                add_section("02 - Product Listing", [
                    ("Listing Name",
                     listing.get("title")),
                    ("Listing ID",
                     listing.get("listingId")),
                    ("Price",
                     listing.get("price")),
                    ("Condition",
                     listing.get("condition")),
                    ("Category",
                     listing.get("categoryBreadcrumbs")),
                    ("Availability",
                     listing.get("availability")),
                    ("Posted At (as reported at capture)",
                     listing.get("postedAt")),
                    ("Buyer Protection",
                     listing.get("isBuyerProtection")),
                    ("Original Listing URL",
                     listing.get("listingUrl")),
                    ("Product Description",
                     listing.get("description"))
                ])

                images = listing.get("images") or []

                if not isinstance(images, list):
                    images = [images]

                references = [
                    ("Seller Profile",
                     listing.get("sellerProfileUrl")),
                    ("Original Listing",
                     listing.get("listingUrl")),
                    ("Buyer Identity",
                     "Not available from public listing"),
                    ("Product Image References",
                     len(images))
                ]

                for index, image in enumerate(images, 1):
                    references.append(
                        (f"Product Image URL {index}", image)
                    )

                add_section(
                    "03 - Investigation References",
                    references
                )

                add_section(
                    "04 - Acquisition Information", [
                        ("Reported Capture Time",
                         listing.get("scrapedAt")),
                        ("Collection Method",
                         "Third-party API"),
                        ("Original Evidence File",
                         original_filename),
                        ("SHA-256 Hash",
                         evidence_hash),
                        ("Blockchain Transaction",
                         transaction_hash),
                        ("Verification Status",
                         verification_status)
                    ]
                )

        else:
            render_content(content)

        story.append(Spacer(1, 18))
        story.append(Paragraph(
            "This PDF is a readable derivative of the "
            "preserved evidence. The registered SHA-256 "
            "hash refers to the original evidence file, "
            "not this generated PDF.",
            body_style
        ))
        story.append(Spacer(1, 12))

    story.append(Paragraph("Forensic Integrity Note", styles["Heading3"]))
    story.append(Paragraph(
        "This report summarizes evidence metadata supplied by the "
        "ForensicVault application. SHA-256 verification checks whether "
        "a file matches a registered hash. A matching hash alone does "
        "not establish the authenticity of the original source, the "
        "identity of the collector, or a complete chain of custody.",
        body_style
    ))

    document.build(story)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    return pdf_bytes
