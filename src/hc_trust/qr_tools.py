import json
import sys
from pathlib import Path

import qrcode
from qrcode.image.pure import PyPNGImage

DEMO_RECORD_ID = "HC-DEMO-PV-FIXTURE-FOOD-0001"
DEMO_URL = (
    "https://hctrustlayer.github.io/HC-TRUST-LAYER/demo/public-validator-static-viewer.html"
    f"?record_id={DEMO_RECORD_ID}#result-heading"
)


def generate_qr(record_id, content_hash, archive_ref, output_dir="qr"):
    """Only the bundled demo has a published result card. Never forward caller metadata."""
    if record_id != DEMO_RECORD_ID:
        raise ValueError("No published QR target for this record. Verify its local package instead.")
    output = Path(output_dir) / f"{DEMO_RECORD_ID}.png"
    output.parent.mkdir(exist_ok=True)
    qrcode.make(DEMO_URL, image_factory=PyPNGImage).save(output)
    return str(output), DEMO_URL


def find_verified_records(records_dir="records"):
    records = []
    for path in sorted(Path(records_dir).rglob("*.json")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"❌ Hata: {path} okunamadı ({exc})", file=sys.stderr)
            return None

        if str(data.get("verification_status", "")).lower() != "verified":
            continue

        record_id = data.get("record_id") or data.get("id")
        content_hash = data.get("content_hash")
        archive_ref = data.get("archive_ref")
        if not (record_id and content_hash and archive_ref):
            print(f"❌ Hata: {path} gerekli alanları içermiyor", file=sys.stderr)
            return None

        records.append((record_id, content_hash, archive_ref, path))
    return records
