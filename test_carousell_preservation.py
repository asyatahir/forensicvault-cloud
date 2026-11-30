import json
import hashlib
import uuid

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv(".env")


def main():

    from evidence_preservation import preserve_collected_evidence
    from evidence_reader import read_evidence
    from collection_security import collection_lock

    case_id = "TEST-CAROUSELL-" + uuid.uuid4().hex[:8]

    timestamp = datetime.now(timezone.utc).isoformat()

    sample = [{
        "listingId": "9999999999",
        "listingUrl": "https://example.invalid/carousell-test",
        "title": "SYNTHETIC - Demo Sony Camera",
        "price": "RM 1450",
        "sellerName": "Synthetic Test Seller",
        "description": "FYP integrity testing only",
        "simulated": True,
        "createdAt": timestamp
    }]

    raw = json.dumps(sample, indent=4).encode("utf-8")

    expected_hash = hashlib.sha256(raw).hexdigest()

    with TemporaryDirectory() as folder:

        path = Path(folder) / f"{case_id}_synthetic.json"
        path.write_bytes(raw)

        evidence = {
            "case_id": case_id,
            "target_url": "https://example.invalid/carousell-test",
            "title": "SYNTHETIC - Carousell Preservation Test",
            "extraction_date": timestamp,
            "artifact_paths": [str(path)],
            "simulated": True
        }

        with collection_lock() as acquired:

            if not acquired:
                raise RuntimeError("Collection system is busy.")

            results = preserve_collected_evidence(
                evidence,
                "Carousell"
            )

        for result in results:

            print("Case ID:", case_id)
            print("Database ID:", result["id"])
            print("Storage:", result["file_path"])
            print("SHA-256:", result["sha256"])

            assert result["sha256"] == expected_hash

            print("PASS: Original hash matches stored hash")

            downloaded = read_evidence(result["file_path"])

            downloaded_hash = hashlib.sha256(
                downloaded
            ).hexdigest()

            assert downloaded_hash == expected_hash

            print("PASS: Cloud evidence retrieval")
            print("PASS: Retrieved evidence integrity")

            print(
                "Blockchain status:",
                result["blockchain_status"]
            )

            print(
                "Transaction:",
                result["transaction_hash"]
            )

            if result["blockchain_status"] == "Registered":
                print("PASS: Blockchain registration")
            else:
                print("PENDING: Blockchain registration")


if __name__ == "__main__":
    main()
