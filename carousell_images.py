import hashlib
import time
import warnings
from io import BytesIO
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests
from PIL import Image

MAX_IMAGES = 3
MAX_BYTES = 5 * 1024 * 1024
ALLOWED_HOSTS = {"media.karousell.com"}


def collect_listing_images(listing, vault, prefix):

    urls = listing.get("images") or []

    if not isinstance(urls, list):
        urls = [urls]

    urls = urls + [
        listing.get("imageUrlLarge"),
        listing.get("imageUrl")
    ]

    urls = list(dict.fromkeys(
        url for url in urls
        if isinstance(url, str) and url
    ))[:MAX_IMAGES]

    paths = []
    records = []

    for index, url in enumerate(urls, 1):

        record = {
            "source_url": url,
            "status": "Unavailable"
        }

        try:
            parsed = urlsplit(url)

            if (
                parsed.scheme != "https"
                or parsed.hostname not in ALLOWED_HOSTS
                or parsed.username
                or parsed.password
                or parsed.port not in (None, 443)
            ):
                raise ValueError("Image host not allowed")

            deadline = time.monotonic() + 25

            with requests.get(
                url,
                stream=True,
                timeout=(5, 10),
                allow_redirects=False
            ) as response:

                if response.status_code != 200:
                    raise ValueError("Image unavailable")

                data = bytearray()

                for chunk in response.iter_content(65536):
                    if time.monotonic() > deadline:
                        raise ValueError("Download timed out")

                    data.extend(chunk)

                    if len(data) > MAX_BYTES:
                        raise ValueError("Image too large")

            raw = bytes(data)

            with warnings.catch_warnings():
                warnings.simplefilter(
                    "error", Image.DecompressionBombWarning
                )

                with Image.open(BytesIO(raw)) as image:

                    formats = {
                        "JPEG": ".jpg",
                        "PNG": ".png"
                    }

                    extension = formats.get(image.format)

                    if not extension:
                        raise ValueError("Unsupported image format")

                    if image.width * image.height > 16000000:
                        raise ValueError("Image dimensions too large")

                    image.verify()

            path = vault / (
                f"{prefix}_image_{index:02d}{extension}"
            )

            with path.open("xb") as file:
                file.write(raw)

            paths.append(str(path))

            record.update({
                "status": "Collected",
                "filename": path.name,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "size_bytes": len(raw),
                "retrieved_at": datetime.now(
                    timezone.utc
                ).isoformat()
            })

        except Exception as error:
            record["error_type"] = type(error).__name__

        records.append(record)

    return paths, records
