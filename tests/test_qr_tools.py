from pathlib import Path

import pytest

from hc_trust.qr_tools import DEMO_RECORD_ID, generate_qr
from scripts.generate_public_validator_demo_qr import DEMO_TARGET_URL


def test_supported_qr_points_to_the_published_fixture(tmp_path):
    filename, url = generate_qr(DEMO_RECORD_ID, "local-hash", "private-source", tmp_path)
    assert Path(filename).is_file()
    assert Path(filename).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert url == DEMO_TARGET_URL


def test_no_image_or_link_for_record_without_a_target(tmp_path):
    with pytest.raises(ValueError, match="No published QR target"):
        generate_qr("HC-OTHER", "", "", tmp_path)
    assert not list(tmp_path.iterdir())
