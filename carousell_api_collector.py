
import json
import hashlib
import re
import uuid

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse


STORAGE_VAULT = Path("local_vault")
ACTOR_ID = "automation-lab/carousell-listings-scraper"


def get_listing_id(url):

    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.hostname not in (
            "www.carousell.com.my",
            "carousell.com.my"
        )
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Invalid Carousell Malaysia URL.")

    match = re.fullmatch(
        r"/p/(?:[^/]+-)?(\d+)/?",
        parsed.path
    )

    if not match:
        raise ValueError("Invalid Carousell listing path.")

    return match.group(1)


def calculate_sha256(data):

    return hashlib.sha256(data).hexdigest()


def generate_carousell_evidence(
    raw_response,
    target_url,
    case_id,
    simulated=True
):

    # Validate case ID
    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,50}", case_id
    ):
        raise ValueError("Invalid case ID.")

    if simulated is not True:
        raise RuntimeError(
            "Live collection is not enabled."
        )

    if not case_id.startswith("TEST-"):
        raise ValueError(
            "Simulated case IDs must start with TEST-."
        )

    # Validate requested listing
    listing_id = get_listing_id(target_url)

    # Validate original response
    if not isinstance(raw_response, bytes):
        raise ValueError("Response must be bytes.")

    if not raw_response:
        raise ValueError("Empty response.")

    if len(raw_response) > 5 * 1024 * 1024:
        raise ValueError("Response exceeds size limit.")

    records = json.loads(raw_response)

    if not isinstance(records, list):
        raise ValueError("Invalid response format.")

    if len(records) != 1:
        raise ValueError(
            "Expected exactly one listing."
        )

    listing = records[0]

    if not isinstance(listing, dict):
        raise ValueError("Invalid listing record.")

    # Confirm listing identity
    if str(listing.get("listingId")) != listing_id:
        raise ValueError("Listing ID mismatch.")

    captured_url = listing.get("listingUrl", "")

    if get_listing_id(captured_url) != listing_id:
        raise ValueError("Listing URL mismatch.")

    title = listing.get("title")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("Listing title is missing.")

    # Record processing timestamp
    now = datetime.now(timezone.utc)

    timestamp = now.strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:12]

    STORAGE_VAULT.mkdir(
        parents=True,
        exist_ok=True
    )

    prefix = (
        f"{case_id}_{timestamp}_"
        f"{unique_id}_carousell_simulated"
    )

    json_path = STORAGE_VAULT / f"{prefix}.json"
    txt_path = STORAGE_VAULT / f"{prefix}.txt"
    metadata_path = (
        STORAGE_VAULT / f"{prefix}_metadata.json"
    )

    # Preserve original response bytes
    with json_path.open("xb") as file:
        file.write(raw_response)

    # Generate readable evidence summary
    lines = [
        "FORENSICVAULT",
        "SIMULATED EVIDENCE - FYP TEST ONLY",
        "=" * 50,
        f"Case ID: {case_id}",
        "Platform: Carousell",
        f"Listing ID: {listing_id}",
        f"Source URL: {captured_url}",
        f"Title: {title}",
        f"Price: {listing.get('price')}",
        f"Currency: {listing.get('currencyCode')}",
        f"Condition: {listing.get('condition')}",
        f"Seller: {listing.get('sellerName')}",
        f"Description: {listing.get('description')}",
        f"Availability: {listing.get('availability')}",
        f"Posted at: {listing.get('postedAt')}",
        f"Reported capture time: {listing.get('scrapedAt')}",
        f"Processed at: {now.isoformat()}",
        "",
        "Image URLs (image files not collected):"
    ]

    images = listing.get("images") or []

    if isinstance(images, list):
        for image_url in images:
            if isinstance(image_url, str):
                lines.append(image_url)

    with txt_path.open("x", encoding="utf-8") as file:
        file.write("\n".join(lines))

    # Generate acquisition metadata
    metadata = {
        "schema_version": "1.0",
        "project": "ForensicVault",
        "case_id": case_id,
        "platform": "Carousell",
        "listing_id": listing_id,
        "requested_url": target_url,
        "captured_url": captured_url,
        "simulated": True,
        "collection_method": "Synthetic API response",
        "planned_actor": ACTOR_ID,
        "reported_capture_time": listing.get("scrapedAt"),
        "processed_at": now.isoformat(),
        "verification_status": "Simulated - Not real evidence",
        "original_html_collected": False,
        "screenshot_collected": False,
        "image_files_collected": False,
        "artifacts": [
            {
                "filename": json_path.name,
                "sha256": calculate_sha256(
                    json_path.read_bytes()
                )
            },
            {
                "filename": txt_path.name,
                "sha256": calculate_sha256(
                    txt_path.read_bytes()
                )
            }
        ]
    }

    with metadata_path.open(
        "x", encoding="utf-8"
    ) as file:
        json.dump(
            metadata,
            file,
            indent=4,
            ensure_ascii=False
        )

    return {
        "case_id": case_id,
        "target_url": target_url,
        "title": f"SIMULATED - {title}",
        "simulated": True,
        "artifact_paths": [
            str(json_path),
            str(txt_path),
            str(metadata_path)
        ],
        "extraction_date": now.isoformat()
    }
