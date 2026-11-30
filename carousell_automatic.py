import time
import json
import re
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid
from carousell_images import collect_listing_images

from carousell_api_collector import (
    ACTOR_ID,
    get_listing_id,
    get_apify_client,
    retrieve_apify_dataset,
    calculate_sha256
)


def collect_carousell_evidence(target_url, case_id):

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,50}", case_id):
        raise ValueError("Invalid case ID.")

    listing_id = get_listing_id(target_url)

    canonical_url = (
        f"https://www.carousell.com.my/p/{listing_id}/"
    )

    # Requires enabled API and confirmed authorization.
    total_start = time.perf_counter()
    api_start = time.perf_counter()
    client = get_apify_client()

    run = client.actor(ACTOR_ID).call(
        run_input={
            "startUrls": [{"url": canonical_url}],
            "market": "my",
            "listingType": "marketplace",
            "includeDetails": True,
            "maxItems": 1,
            "maxDetailItems": 1
        },
        max_items=1,
        max_total_charge_usd=Decimal("0.10"),
        timeout_secs=120
    )

    raw, provenance = retrieve_apify_dataset(client, run)
    print(f'[PERFORMANCE] Apify: {time.perf_counter() - api_start:.2f}s', flush=True)

    listing = json.loads(raw)[0]

    if str(listing.get("listingId")) != listing_id:
        raise ValueError("Listing identity mismatch.")

    if get_listing_id(listing.get("listingUrl", "")) != listing_id:
        raise ValueError("Listing URL mismatch.")

    title = listing.get("title")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("Missing listing title.")

    vault = Path("local_vault")
    vault.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc)
    prefix = (
        f"{case_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}_"
        f"{uuid.uuid4().hex[:12]}_carousell_api"
    )

    raw_path = vault / f"{prefix}.json"
    metadata_path = vault / f"{prefix}_metadata.json"

    with raw_path.open("xb") as file:
        file.write(raw)

    image_start = time.perf_counter()
    image_paths, image_records = collect_listing_images(
        listing, vault, prefix
    )

    print(f'[PERFORMANCE] Images: {time.perf_counter() - image_start:.2f}s', flush=True)

    metadata = {
        "case_id": case_id,
        "platform": "Carousell",
        "listing_id": listing_id,
        "target_url": canonical_url,
        "collection_method": "Third-party API",
        "retrieved_at": timestamp.isoformat(),
        "reported_capture_time": listing.get("scrapedAt"),
        "response_sha256": calculate_sha256(raw),
        "provenance": provenance,
        "original_html_collected": False,
        "screenshot_collected": False,
        "image_files_collected": bool(image_paths),
        "image_count": len(image_paths),
        "image_acquisition": image_records
    }

    with metadata_path.open("x", encoding="utf-8") as file:
        json.dump(metadata, file, indent=4)

    print(f'[PERFORMANCE] Total collection: {time.perf_counter() - total_start:.2f}s', flush=True)

    return {
        "case_id": case_id,
        "target_url": canonical_url,
        "title": title,
        "raw_response": raw,
        "artifact_paths": [
            str(raw_path),
            str(metadata_path),
            *image_paths
        ],
        "sha256": calculate_sha256(raw),
        "provenance": provenance,
        "extraction_date": datetime.now(timezone.utc).isoformat(),
        "simulated": False
    }
