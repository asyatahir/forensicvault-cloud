import json
import hashlib
from pathlib import Path
from bs4 import BeautifulSoup


def extract_listing(html_path):
    path = Path(html_path)

    if not path.is_file():
        raise FileNotFoundError("Listing file not found.")

    raw_html = path.read_bytes()

    if not raw_html:
        raise ValueError("Listing file is empty.")

    soup = BeautifulSoup(raw_html, "html.parser")

    product = None

    for script in soup.find_all(
        "script", type="application/ld+json"
    ):
        try:
            data = json.loads(script.get_text())

            if isinstance(data, dict):
                if data.get("@type") == "Product":
                    product = data
                    break

        except json.JSONDecodeError:
            continue

    if product is None:
        raise ValueError("Product information not found.")

    offers = product.get("offers", {})

    if not isinstance(offers, dict):
        raise ValueError("Unsupported offer format.")

    return {
        "platform": "Mudah.my",
        "simulated": True,
        "collection_method": "Simulated HTML extraction",
        "product_name": product.get("name"),
        "description": product.get("description"),
        "price": offers.get("price"),
        "currency": offers.get("priceCurrency"),
        "source_sha256": hashlib.sha256(raw_html).hexdigest()
    }


def generate_evidence(html_path, case_id):
    import re
    import uuid
    from datetime import datetime, timezone

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,50}", case_id):
        raise ValueError("Invalid case ID.")

    result = extract_listing(html_path)
    raw_html = Path(html_path).read_bytes()

    if hashlib.sha256(raw_html).hexdigest() != result["source_sha256"]:
        raise ValueError("Source changed during extraction.")

    captured_at = datetime.now(timezone.utc)
    timestamp = captured_at.strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:12]

    vault = Path("local_vault")
    vault.mkdir(exist_ok=True)

    prefix = f"{case_id}_{timestamp}_{unique_id}_mudah_simulated"

    html_file = vault / f"{prefix}.html"
    txt_file = vault / f"{prefix}.txt"
    json_file = vault / f"{prefix}.json"

    with html_file.open("xb") as f:
        f.write(raw_html)

    result["case_id"] = case_id
    result["processed_at"] = captured_at.isoformat()
    result["source_type"] = "Synthetic test fixture"
    result["verification_status"] = "Simulated - Not real evidence"

    with txt_file.open("x", encoding="utf-8") as f:
        f.write("SIMULATED EVIDENCE - FYP TEST ONLY\n\n")
        for key, value in result.items():
            f.write(f"{key}: {value}\n")

    result["artifacts"] = []

    for path in [html_file, txt_file]:
        result["artifacts"].append({
            "filename": path.name,
            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
        })

    with json_file.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=4)

    return {
        "case_id": case_id,
        "simulated": True,
        "target_url": "https://example.invalid/mudah-simulation",
        "title": "SIMULATED - " + result["product_name"],
        "artifact_paths": [
            str(html_file),
            str(txt_file),
            str(json_file)
        ],
        "extraction_date": captured_at.isoformat()
    }
