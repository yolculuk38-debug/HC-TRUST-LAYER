"""Public contract of the offline producer and verifier, including the approved external vector."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo
import stat

import pytest
from cryptography.hazmat.primitives import serialization

from hc_trust import offline_package as offline
from hc_trust.cli import main
from hc_trust.package_io import InvalidPackage, Unavailable, publish, staging


@pytest.fixture
def keys(tmp_path):
    private = tmp_path / "signer.pem"
    public = tmp_path / "anchor.pem"
    fingerprint = offline.keygen(private, public, b"ephemeral test passphrase")
    assert private.stat().st_mode & 0o777 == 0o600
    assert private.read_bytes().startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----")
    key = serialization.load_pem_public_key(public.read_bytes())
    assert fingerprint == "sha256:" + hashlib.sha256(key.public_bytes_raw()).hexdigest()
    return private, public


def create(source, target, keys=None):
    if keys is None:
        offline.create_package(source, target, unsigned=True)
    else:
        offline.create_package(
            source, target, signing_key=keys[0], password=b"ephemeral test passphrase"
        )


@pytest.mark.parametrize("portable", [True, False])
@pytest.mark.parametrize("single", [True, False])
def test_create_verify_through_real_cli(tmp_path, keys, monkeypatch, capsys, portable, single):
    src = tmp_path / "input"
    src.mkdir()
    (src / "çizim.bin").write_bytes(b"\xff\0\n")
    (src / ".empty").touch()
    out = tmp_path / ("output.hcpkg" if portable else "output")
    meta = tmp_path / "meta.json"
    meta.write_text('{"author":"Kaynak","created_at":"2026-12-01T12:00:00Z"}')
    monkeypatch.setattr("hc_trust.cli.getpass.getpass", lambda prompt: "ephemeral test passphrase")
    assert (
        main(
            [
                "create-package",
                str(src / "çizim.bin" if single else src),
                "--out",
                str(out),
                "--signing-key",
                str(keys[0]),
                "--metadata",
                str(meta),
            ]
        )
        == 0
    )
    assert "package_id" in json.loads(capsys.readouterr().out)
    assert stat.S_IMODE(out.stat().st_mode) == (0o600 if portable else 0o700)
    for args in (["verify", "--package"], ["verify-package"]):
        assert main([*args, str(out), "--trusted-key", str(keys[1])]) == 0
        report = json.loads(capsys.readouterr().out)
        assert report["status"] == "VERIFIED" and report["verified"]
        assert all(value == "PASS" for value in report["checks"].values())
        assert report["human_review_required"] and not report["truth_guarantee"]
    assert main(["verify", "--package", str(out)]) == 4
    assert "trusted_key_required" in json.loads(capsys.readouterr().out)["reasons"]


def test_approved_independent_vector(tmp_path):
    document = Path("docs/HC-Offline-Paket-V2-Tasarim.md").read_text()
    manifest = json.loads(document.split(chr(96) * 3 + "json\n")[1].split(chr(96) * 3)[0])
    anchor = tmp_path / "anchor.pem"
    anchor.write_text(
        re.search(r"-----BEGIN PUBLIC KEY-----.*?-----END PUBLIC KEY-----", document, re.S)[0]
    )
    package = tmp_path / "package"
    payload = package / "payload"
    payload.mkdir(parents=True)
    (payload / manifest["files"][0]["path"]).write_bytes(b"\0")
    (package / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=4))
    assert (
        hashlib.sha256(offline.message(manifest)).hexdigest()
        == "5369f91a8a9f6ae8297056d53064787c0e0fa07e2d661ee44f5d695ce94c37d5"
    )
    assert offline.verify(package, anchor)["status"] == "VERIFIED"


@pytest.fixture
def signed(tmp_path, keys):
    file = tmp_path / "record.json"
    file.write_text('{"content":"report","author":"source"}')
    pkg = tmp_path / "pkg"
    create(file, pkg, keys)
    return pkg, keys[1]


@pytest.mark.parametrize(
    "field,value",
    [
        ("author", "other"),
        ("title", "new"),
        ("source", "other"),
        ("status", "verified"),
        ("created_at", "2026-12-01T00:00:00Z"),
        ("witnesses", ["other"]),
    ],
)
def test_signed_metadata_must_match(signed, field, value):
    pkg, anchor = signed
    path = pkg / "manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest["metadata"][field] = value
    path.write_text(json.dumps(manifest))
    assert offline.verify(pkg, anchor)["reasons"] == ["signature_mismatch"]


@pytest.mark.parametrize("key", ["size", "sha256", "blake3"])
def test_each_digest_and_size_required_even_without_anchor(signed, key):
    pkg, _ = signed
    path = pkg / "manifest.json"
    m = json.loads(path.read_bytes())
    m["files"][0][key] = 0 if key == "size" else "a" * 64
    path.write_text(json.dumps(m))
    result = offline.verify(pkg)
    assert result["status"] == "INVALID" and result["checks"][key] == "FAIL"


def test_no_key_substitution_or_unsigned_downgrade(signed, tmp_path):
    pkg, anchor = signed
    other = tmp_path / "other.pem"
    offline.keygen(tmp_path / "other-secret.pem", other, b"other test password")
    assert offline.verify(pkg, other)["reasons"] == ["trusted_key_mismatch"]
    path = pkg / "manifest.json"
    m = json.loads(path.read_bytes())
    m["signature"] = None
    path.write_text(json.dumps(m))
    assert offline.verify(pkg, anchor)["status"] == "INVALID"
    m["signer"] = None
    path.write_text(json.dumps(m))
    assert offline.verify(pkg, anchor)["status"] == "INTEGRITY_ONLY"


@pytest.mark.parametrize("change", ["extra", "missing", "extra_dir", "symlink", "hardlink", "fifo"])
def test_exact_inventory_and_regular_files_only(signed, tmp_path, change):
    pkg, anchor = signed
    item = pkg / "payload" / "record.json"
    extra = pkg / "payload" / "extra"
    if change == "extra":
        extra.touch()
    elif change == "missing":
        item.unlink()
    elif change == "extra_dir":
        extra.mkdir()
    elif change == "symlink":
        extra.symlink_to(anchor)
    elif change == "hardlink":
        os.link(item, tmp_path / "alias")
    else:
        os.mkfifo(extra)
    assert offline.verify(pkg, anchor)["status"] == "INVALID"


@pytest.mark.parametrize("token", ["1.0", "1e0", "-0", "9007199254740992"])
def test_size_is_lossless_and_integer(signed, token):
    pkg, anchor = signed
    path = pkg / "manifest.json"
    path.write_bytes(re.sub(rb'"size":[0-9]+', b'"size":' + token.encode(), path.read_bytes()))
    assert offline.verify(pkg, anchor)["status"] == "INVALID"


@pytest.mark.parametrize(
    "change", ["duplicate", "surrogate", "utf8", "depth", "bad_date", "version", "algo"]
)
def test_manifest_boundaries(signed, change):
    pkg, anchor = signed
    path = pkg / "manifest.json"
    raw = path.read_bytes()
    if change == "duplicate":
        raw = raw.replace(b'"metadata":{}', b'"metadata":{"title":"a","title":"b"}')
    elif change == "surrogate":
        raw = raw.replace(b'"metadata":{}', b'"metadata":{"author":"\\ud800"}')
    elif change == "utf8":
        raw = b"\xff"
    elif change == "depth":
        raw = b"[" * 65
    elif change == "bad_date":
        raw = raw.replace(b'"metadata":{}', b'"metadata":{"created_at":"2026-02-30T12:00:00Z"}')
    elif change == "version":
        raw = raw.replace(offline.V2.encode(), b"V3")
    else:
        raw = raw.replace(b'"Ed25519"', b'"unknown"')
    path.write_bytes(raw)
    assert offline.verify(pkg, anchor)["status"] == (
        "UNVERIFIED" if change == "version" else "INVALID"
    )


@pytest.mark.parametrize(
    "name",
    [
        "../up",
        "/abs",
        "c:/drive",
        "a\\b",
        "bad//name",
        "NUL.txt",
        "COM¹.log",
        "trail.",
        "a\x01",
        "e\u0301",
    ],
)
def test_portable_path_grammar(signed, name):
    pkg, anchor = signed
    path = pkg / "manifest.json"
    m = json.loads(path.read_bytes())
    m["files"][0]["path"] = name
    path.write_text(json.dumps(m))
    assert offline.verify(pkg, anchor)["status"] == "INVALID"


@pytest.mark.parametrize("names", [["A/x", "a/y"], ["a", "a/b"], ["a", "a"], ["z", "a"]])
def test_ambiguous_or_unordered_inventory(signed, names):
    pkg, anchor = signed
    path = pkg / "manifest.json"
    m = json.loads(path.read_bytes())
    m["files"] = [dict(m["files"][0], path=n) for n in names]
    path.write_text(json.dumps(m))
    assert offline.verify(pkg, anchor)["checks"]["schema"] == "FAIL"


@pytest.mark.parametrize(
    "change",
    [
        "compressed",
        "zip64",
        "symlink",
        "duplicate",
        "unlisted",
        "comment",
        "local_header",
        "trailer",
        "prefix",
        "truncated",
    ],
)
def test_container_requires_unambiguous_store_layout(signed, tmp_path, change):
    pkg, anchor = signed
    archive = tmp_path / "change.hcpkg"
    with ZipFile(archive, "w") as container:
        for name in ("manifest.json", "payload/record.json"):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o600) << 16
            entry.compress_type = ZIP_DEFLATED if change == "compressed" else ZIP_STORED
            if change == "symlink":
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            with container.open(entry, "w", force_zip64=change == "zip64") as writer:
                writer.write((pkg / name).read_bytes())
        if change == "duplicate":
            with pytest.warns(UserWarning):
                container.writestr("manifest.json", b"{}")
        elif change == "unlisted":
            extra = ZipInfo("extra")
            extra.external_attr = (stat.S_IFREG | 0o600) << 16
            container.writestr(extra, b"")
        elif change == "comment":
            container.comment = b"extra"
    raw = bytearray(archive.read_bytes())
    if change == "local_header":
        raw[14] ^= 1
    elif change == "prefix":
        raw[:0] = b"extra"
    elif change == "trailer":
        raw.extend(b"extra")
    elif change == "truncated":
        del raw[-1:]
    archive.write_bytes(raw)
    assert offline.verify(archive, anchor)["status"] == "INVALID"


def test_keygen_and_publish_never_overwrite(tmp_path, keys, monkeypatch, capsys):
    private, public = keys
    before = private.read_bytes(), public.read_bytes()
    monkeypatch.setattr("hc_trust.cli.getpass.getpass", lambda prompt: "one-time test secret")
    assert main(["keygen", "--private-key", str(private), "--public-key", str(public)]) == 1
    assert (private.read_bytes(), public.read_bytes()) == before
    newpriv, newpub = tmp_path / "new.pem", tmp_path / "pub.pem"
    assert main(["keygen", "--private-key", str(newpriv), "--public-key", str(newpub)]) == 0
    streams = capsys.readouterr()
    assert "one-time test secret" not in streams.out + streams.err
    target = tmp_path / "racing"
    with staging(target) as (staged, parent, name):
        staged.write_text("candidate")
        target.write_text("first")
        with pytest.raises(FileExistsError):
            publish(staged, parent, name)
    assert target.read_text() == "first"


def test_create_fails_without_partial_output(tmp_path, keys):
    src = tmp_path / "input"
    src.mkdir()
    (src / "escape").symlink_to(keys[0])
    out = tmp_path / "out.hcpkg"
    with pytest.raises(InvalidPackage):
        create(src, out, keys)
    assert not out.exists()
    with pytest.raises(ValueError):
        offline.create_package(src, out, signing_key=keys[0], password=b"wrong")
    assert not out.exists()
    with pytest.raises(ValueError, match="outside_input"):
        create(src, src / "out", keys)
    assert not (src / "out").exists()


def test_signed_payload_cannot_be_modified_before_publication(tmp_path, keys, monkeypatch):
    src = tmp_path / "data"
    src.write_bytes(b"before")
    digest = offline.digests

    def change_after_read(handle, output=None):
        result = digest(handle, output)
        src.write_bytes(b"modified")
        return result

    monkeypatch.setattr(offline, "digests", change_after_read)
    with pytest.raises(Unavailable):
        create(src, tmp_path / "out", keys)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mutation", ["small_order_r", "scalar", "encoding"])
def test_reject_invalid_signature_encoding(signed, mutation):
    pkg, anchor = signed
    path = pkg / "manifest.json"
    m = json.loads(path.read_bytes())
    value = m["signature"]["value"]
    sig = bytearray(base64.urlsafe_b64decode(value + "=="))
    if mutation == "scalar":
        sig[32:] = bytes([255]) * 32
    elif mutation == "small_order_r":
        sig[:32] = bytes(32)
    m["signature"]["value"] = (
        value + "="
        if mutation == "encoding"
        else base64.urlsafe_b64encode(sig).rstrip(b"=").decode()
    )
    path.write_text(json.dumps(m))
    assert offline.verify(pkg, anchor)["status"] == "INVALID"


def test_recomputed_manifest_digests_do_not_authenticate_changed_record(signed):
    pkg, anchor = signed
    item = pkg / "payload" / "record.json"
    item.write_text('{"content":"report","author":"other"}')
    path = pkg / "manifest.json"
    m = json.loads(path.read_bytes())
    with item.open("rb") as input_file:
        m["files"][0].update(offline.digests(input_file))
    path.write_text(json.dumps(m))
    result = offline.verify(pkg, anchor)
    assert result["checks"]["sha256"] == result["checks"]["blake3"] == "PASS"
    assert result["status"] == "INVALID" and result["checks"]["signature"] == "FAIL"


def test_external_key_path_must_not_point_into_package(tmp_path, keys):
    pkg = tmp_path / "out"
    create(keys[1], pkg, keys)
    inside = pkg / "payload" / keys[1].name
    assert offline.verify(pkg, inside)["status"] == "UNVERIFIED"
    assert offline.verify(pkg, keys[1])["status"] == "VERIFIED"


def test_no_replacement_or_embedded_secret(tmp_path, keys):
    src = tmp_path / "material"
    src.mkdir()
    secret = src / "key.pem"
    secret.write_bytes(keys[0].read_bytes())
    with pytest.raises(ValueError, match="outside_input"):
        offline.create_package(
            src, tmp_path / "pkg", signing_key=secret, password=b"ephemeral test passphrase"
        )
    assert not (tmp_path / "pkg").exists()


def test_reject_empty_tree_and_empty_subdirectory(tmp_path):
    src = tmp_path / "empty"
    src.mkdir()
    with pytest.raises(InvalidPackage):
        create(src, tmp_path / "out")
    (src / "one").touch()
    (src / "empty-dir").mkdir()
    with pytest.raises(InvalidPackage, match="empty_directory"):
        create(src, tmp_path / "out")


def test_cli_rejects_ambiguous_mode(tmp_path):
    with pytest.raises(SystemExit) as error:
        main(["verify", "records", "--package", str(tmp_path)])
    assert error.value.code == 2
    with pytest.raises(SystemExit) as error:
        main(["create-package", "record", "--out", "out", "--unsigned", "--signing-key", "key"])
    assert error.value.code == 2


def test_member_only_does_not_match_package_record_mode(signed):
    pkg, _ = signed
    assert main(["verify", str(pkg)]) == 2


def test_v1_unknown_profile_never_downgrades(tmp_path):
    (tmp_path / "manifest.json").write_text('{"schema_version":"future","files":[]}')
    assert offline.verify(tmp_path)["status"] == "UNVERIFIED"


@pytest.mark.parametrize(
    ("claims", "diagnostic"),
    [
        ({"issuer": "private example"}, "metadata.issuer: unknown field"),
        ({"witnesses": [False]}, "metadata.witnesses[0]: expected string"),
        ({"created_at": "2026-02-30T12:00:00Z"}, "metadata.created_at: expected a valid UTC calendar date"),
        ({"title": ""}, "metadata.title: minLength constraint failed"),
        ({"issuer\nprivate": "private example"}, "unknown field"),
    ],
)
def test_create_reports_metadata_field_before_copy(tmp_path, capsys, monkeypatch, claims, diagnostic):
    evidence = tmp_path / "report.txt"
    evidence.write_text("ordinary report")
    metadata = tmp_path / "claims.json"
    metadata.write_text(json.dumps(claims))
    output = tmp_path / "delivery.hcpkg"

    def unexpected_copy(*args):
        pytest.fail("invalid metadata must be rejected before reading evidence")

    monkeypatch.setattr(offline, "copy_payload", unexpected_copy)
    assert main(["create-package", str(evidence), "--out", str(output),
                 "--unsigned", "--metadata", str(metadata)]) == 1
    result = capsys.readouterr()
    assert diagnostic in result.err
    assert len(result.err.splitlines()) == 1
    assert "private example" not in result.err
    assert result.out == ""
    assert not output.exists()
