import os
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

def is_carousell_api_enabled():

    return (
        os.getenv(
            "ENABLE_CAROUSELL_API", "false"
        ).strip().lower() == "true"
    )


def get_apify_client():

    if not is_carousell_api_enabled():
        raise RuntimeError(
            "Carousell API collection is disabled."
        )

    if os.getenv(
        "CAROUSELL_ACCESS_AUTHORIZED", "false"
    ).strip().lower() != "true":
        raise RuntimeError(
            "Carousell collection authorization "
            "has not been confirmed."
        )

    token = os.getenv(
        "APIFY_API_TOKEN", ""
    ).strip()

    if not token:
        raise RuntimeError(
            "Apify API token is not configured."
        )

    from apify_client import ApifyClient

    return ApifyClient(token)


def validate_apify_run(run):

    if not isinstance(run, dict):
        raise RuntimeError(
            "No valid Apify run returned."
        )

    status = run.get("status")

    if status != "SUCCEEDED":
        raise RuntimeError(
            "Apify collection did not succeed."
        )

    run_id = run.get("id")
    dataset_id = run.get("defaultDatasetId")

    if not isinstance(run_id, str) or not run_id.strip():
        raise RuntimeError(
            "Missing Actor run ID."
        )

    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise RuntimeError(
            "Missing dataset ID."
        )

    return {
        "actor_id": ACTOR_ID,
        "run_id": run_id,
        "dataset_id": dataset_id,
        "status": status
    }
def retrieve_apify_dataset(client, run):

    provenance = validate_apify_run(run)

    dataset = client.dataset(
        provenance["dataset_id"]
    )

    raw_response = dataset.get_items_as_bytes(
        item_format="json",
        limit=2,
        clean=False
    )

    if not isinstance(raw_response, bytes):
        raise ValueError(
            "Invalid dataset response."
        )

    if not raw_response:
        raise ValueError(
            "Empty dataset response."
        )

    if len(raw_response) > 5 * 1024 * 1024:
        raise ValueError(
            "Dataset exceeds size limit."
        )

    records = json.loads(raw_response)

    if not isinstance(records, list):
        raise ValueError(
            "Invalid dataset format."
        )

    if len(records) != 1:
        raise ValueError(
            "Expected exactly one listing."
        )

    if not isinstance(records[0], dict):
        raise ValueError(
            "Invalid listing record."
        )

    provenance["retrieved_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    provenance["response_sha256"] = (
        calculate_sha256(raw_response)
    )

    provenance["record_count"] = len(records)

    return raw_response, provenance



def process_simulated_apify_run(client, run, target_url, case_id):

    if not case_id.startswith("TEST-"):
        raise ValueError("Simulation requires a TEST case ID.")

    raw_response, provenance = retrieve_apify_dataset(
        client, run
    )

    evidence = generate_carousell_evidence(
        raw_response=raw_response,
        target_url=target_url,
        case_id=case_id,
        simulated=True
    )

    provenance["simulated"] = True

    provenance["source_type"] = (
        "Simulated third-party API dataset"
    )

    metadata_path = Path(
        evidence["artifact_paths"][-1]
    )

    provenance_path = metadata_path.with_name(
        metadata_path.stem + "_api_provenance.json"
    )

    with provenance_path.open(
        "x", encoding="utf-8"
    ) as file:
        json.dump(
            provenance,
            file,
            indent=4,
            ensure_ascii=False
        )

    evidence["artifact_paths"].append(
        str(provenance_path)
    )

    evidence["api_provenance"] = provenance

    return evidence


def collect_carousell_demo(case_id):

    from tempfile import TemporaryDirectory
    from unittest.mock import Mock, patch
    from io import BytesIO
    from zipfile import ZipFile

    target_url = (
        "https://www.carousell.com.my/p/9999999999/"
    )

    listing = [{
        "listingId": "9999999999",
        "listingUrl": target_url,
        "title": "Demo Sony Camera",
        "price": "RM 1,450",
        "currencyCode": "MYR",
        "condition": "Like new",
        "sellerName": "Synthetic Test Seller",
        "description": "Synthetic FYP demonstration listing.",
        "availability": "InStock",
        "scrapedAt": datetime.now(timezone.utc).isoformat(),
        "images": []
    }]

    raw_response = json.dumps(
        listing, indent=4
    ).encode("utf-8")

    client = Mock()

    client.dataset.return_value.get_items_as_bytes.return_value = (
        raw_response
    )

    run = {
        "status": "SUCCEEDED",
        "id": "TEST-RUN-" + uuid.uuid4().hex[:12],
        "defaultDatasetId": "TEST-DATASET"
    }

    with TemporaryDirectory() as folder:

        with patch(
            __name__ + ".STORAGE_VAULT",
            Path(folder)
        ):
            evidence = process_simulated_apify_run(
                client,
                run,
                target_url,
                case_id
            )

        artifacts = []

        for filename in evidence["artifact_paths"]:

            path = Path(filename)
            data = path.read_bytes()

            artifacts.append({
                "filename": path.name,
                "data": data,
                "sha256": calculate_sha256(data)
            })

        archive = BytesIO()

        with ZipFile(archive, "w") as zip_file:

            for artifact in artifacts:

                zip_file.writestr(
                    artifact["filename"],
                    artifact["data"]
                )

        return {
            "case_id": case_id,
            "title": evidence["title"],
            "simulated": True,
            "artifacts": artifacts,
            "archive": archive.getvalue()
        }






