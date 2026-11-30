import os
import json
import hashlib
import re

from datetime import datetime, timezone
from dotenv import load_dotenv
from apify_client import ApifyClient

from carousell_api_collector import get_listing_id


def retrieve_carousell_dataset(dataset_id):

    load_dotenv(".env")

    if not re.fullmatch(r"[A-Za-z0-9]{10,50}", dataset_id):
        raise ValueError("Invalid dataset ID.")

    allowed_datasets = {
        item.strip()
        for item in os.getenv(
            "APIFY_ALLOWED_DATASETS", ""
        ).split(",")
        if item.strip()
    }

    if dataset_id not in allowed_datasets:
        raise PermissionError("Dataset access is not approved.")

    token = os.getenv("APIFY_API_TOKEN")

    if not token:
        raise RuntimeError("Apify API token is missing.")

    client = ApifyClient(token)

    raw = client.dataset(dataset_id).get_items_as_bytes(
        item_format="json",
        limit=2,
        clean=False
    )

    if not isinstance(raw, bytes) or not raw:
        raise ValueError("Empty or invalid API response.")

    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("Dataset exceeds permitted size.")

    records = json.loads(raw)

    if not isinstance(records, list) or len(records) != 1:
        raise ValueError("Exactly one listing is required.")

    listing = records[0]

    if not isinstance(listing, dict):
        raise ValueError("Invalid listing structure.")

    source_url = listing.get("listingUrl", "")
    listing_id = str(listing.get("listingId", ""))

    if not listing_id or get_listing_id(source_url) != listing_id:
        raise ValueError("Listing identity mismatch.")

    title = listing.get("title")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("Listing title is missing.")

    return {
        "dataset_id": dataset_id,
        "raw_response": raw,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "record_count": len(records),
        "response_size": len(raw),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "Existing Apify dataset",
        "simulated": False
    }
