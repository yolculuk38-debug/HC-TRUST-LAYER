import argparse
import getpass
import warnings
import json
import sys
from pathlib import Path

from hc_runtime.qr_public_validator import run_qr_public_validator

from .egress_guard import (
    DECISION_ALLOW,
    DECISION_BLOCK,
    EgressGuardError,
    build_fail_closed_error,
    evaluate_egress_event,
    load_egress_json,
)
from .hashing import calculate_sha256
from .qr_tools import DEMO_RECORD_ID, find_verified_records, generate_qr
from .verification import find_record_files, validate_record, verify_record_hash
from .verification_package import verify_verification_package
from .offline_package import EXIT, create_package, keygen
from .package_io import Unavailable
from cryptography.exceptions import UnsupportedAlgorithm
from .record_selection import RecordSelectionError


def cmd_verify(args):
    if args.package_path is not None:
        return cmd_verify_package(args)
    args.path = args.path or "records"
    candidate = Path(args.repo_root or ".") / args.path
    if candidate.suffix == ".hcpkg" or (candidate.is_dir() and (candidate / "manifest.json").exists()):
        print("Use verify --package for evidence packages.", file=sys.stderr)
        return 2
    try:
        record_files, skipped_files = find_record_files(args.path, repo_root=args.repo_root)
    except RecordSelectionError as exc:
        print(f"ERROR: {exc}")
        return 1
    for skipped in skipped_files:
        print(f"⏭️ SKIP: {skipped}")
    if not record_files:
        print(f"No JSON record files found in: {args.path or 'records'}")
        return 1
    failed = 0
    passed = 0
    print(f"Verifying SHA-256 hashes for {len(record_files)} record(s)...\n")
    for record_path in record_files:
        ok, message = verify_record_hash(record_path)
        if ok:
            passed += 1
            print(f"✅ {message}")
        else:
            failed += 1
            print(f"❌ {message}")
    print(f"\nResults: {passed} passed, {failed} failed")
    return 1 if failed else 0


def cmd_validate_records(args):
    """Use the same strict JSON/schema/format checks as the runtime."""
    try:
        record_files, skipped_files = find_record_files(args.path, repo_root=args.repo_root)
    except RecordSelectionError as exc:
        print(f"ERROR: {exc}")
        return 1
    for skipped in skipped_files:
        print(f"SKIP non-canonical artifact: {skipped}")
    if not record_files:
        print(f"ERROR: no canonical JSON records found in: {args.path}")
        return 1
    failed = 0
    for record_path in record_files:
        ok, message = validate_record(record_path)
        print(message)
        failed += not ok
    print(f"Schema validation: {len(record_files) - failed} passed, {failed} failed")
    return 1 if failed else 0


def cmd_hash(args):
    file_path = args.file_path
    if not Path(file_path).exists():
        print(f"Error: File not found: {file_path}")
        return 1
    print(f"SHA256: {calculate_sha256(file_path)}")
    return 0


def cmd_qr(args):
    if args.batch:
        verified_records = find_verified_records("records")
        if verified_records is None:
            return 1
        if not verified_records:
            print("ℹ️ No verified records found, skipping QR generation.")
            return 0
        if any(record_id != DEMO_RECORD_ID for record_id, *_ in verified_records):
            raise ValueError("Batch contains a record without a published QR target.")
        print(f"{len(verified_records)} published demo navigation target(s).")
        for record_id, content_hash, archive_ref, source_path in verified_records:
            print(f"- Source: {source_path}")
            out, url = generate_qr(record_id, content_hash, archive_ref)
            print(f"✅ Advisory QR navigation helper generated: {out}")
            print(f"🔗 URL: {url}")
        print("✅ Batch QR generation completed.")
        return 0

    out, url = generate_qr(args.record_id, args.content_hash, args.archive_ref)
    print(f"✅ Advisory QR navigation helper generated: {out}")
    print(f"🔗 URL: {url}")
    return 0


def cmd_verify_package(args):
    result = (verify_verification_package(args.package_path, args.trusted_key) if args.trusted_key
              else verify_verification_package(args.package_path))
    if args.summary:
        print(_format_verify_package_summary(result))
    else:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return EXIT[result["status"]]


def cmd_qr_public_validator(args):
    result = run_qr_public_validator(args.payload_json, repo_root=Path.cwd())
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["status"] == "qr_record_validated" else 1


def cmd_egress_evaluate(args):
    try:
        policy = load_egress_json(args.policy_path, document="POLICY")
        event = load_egress_json(args.event_path, document="EVENT")
        result = evaluate_egress_event(event, policy)
    except EgressGuardError as exc:
        print(
            json.dumps(
                build_fail_closed_error(exc),
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
            )
        )
        return 2

    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    if result["decision"] == DECISION_ALLOW:
        return 0
    if result["decision"] == DECISION_BLOCK:
        return 1
    return 2  # pragma: no cover - internal fail-closed guard


def _summary_value(value):
    if value is None:
        return "None"
    return str(value).encode("unicode_escape").decode("ascii")


def _summary_list(values):
    return ", ".join(_summary_value(value) for value in values)


def _format_verify_package_summary(result):
    if "result_dimensions" not in result:
        lines = ["HC verification package summary", f"status: {result['status']}",
                 f"verified: {str(result['verified']).lower()}", "human_review_required: true",
                 "truth_guarantee: false", "identity, capture time and factual accuracy: not established"]
        lines.extend(f"{key}: {value}" for key, value in result["checks"].items())
        lines.extend(_summary_value(reason) for reason in result["reasons"])
        return "\n".join(lines)
    lines = [
        "HC verification package summary",
        f"result_contract_version: {result['result_contract_version']}",
        *(f"{key}: {value}" for key, value in result["result_dimensions"].items()),
        f"human_final_authority: {str(result['human_final_authority']).lower()}",
        f"status: {result['status']}",
        f"verified: {str(result['verified']).lower()}",
        f"package_id: {_summary_value(result.get('package_id'))}",
        f"record_id: {_summary_value(result.get('record_id'))}",
        f"files_checked: {result.get('checks', {}).get('manifest_files_checked')}",
        f"issuer_proof: {result.get('issuer_proof', {}).get('status', 'NOT_PROVIDED')}",
        f"timestamp_proof: {result.get('timestamp_proof', {}).get('status', 'NOT_PROVIDED')}",
        f"witness_proof: {result.get('witness_proof', {}).get('status', 'NOT_PROVIDED')}",
        f"human_review_required: {str(result['human_review_required']).lower()}",
        "advisory_only: true",
        "public_safe: true",
        "truth_guarantee: false",
    ]
    if result.get("missing_evidence"):
        lines.append("missing_evidence: " + _summary_list(result["missing_evidence"]))
    if result.get("conflicting_evidence"):
        lines.append(
            "conflicting_evidence: " + _summary_list(result["conflicting_evidence"])
        )
    if result.get("warnings"):
        lines.append("warnings: " + _summary_list(result["warnings"]))
    return "\n".join(lines)


def _password(prompt):
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass(prompt).encode("utf-8")


def cmd_keygen(args):
    password = _password("New private key passphrase: ")
    if password != _password("Repeat passphrase: "):
        raise ValueError("passphrase_mismatch")
    print(json.dumps({"kid": keygen(args.private_key, args.public_key, password)}))
    return 0


def cmd_create(args):
    password = _password("Private key passphrase: ") if args.signing_key else None
    package_id = create_package(args.input, args.out, signing_key=args.signing_key,
                                unsigned=args.unsigned, metadata=args.metadata, password=password)
    print(json.dumps({"package_id": package_id}))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="hc-trust",
        description=(
            "HC Trust Layer CLI for local advisory evidence checks. "
            "Outputs support human review; they are not trust authority."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser(
        "verify",
        help="Run a local record content-hash check for reviewer handoff",
    )
    p_verify.add_argument("path", nargs="?")
    p_verify.add_argument("--package", dest="package_path", metavar="PATH")
    p_verify.add_argument("--trusted-key", metavar="PUBLIC_PEM")
    p_verify.add_argument("--summary", action="store_true")
    p_verify.add_argument("--repo-root", help="Canonical repository root; relative paths use this root")
    p_verify.set_defaults(func=cmd_verify)

    keys = sub.add_parser("keygen", help="Generate an encrypted Ed25519 key pair")
    keys.add_argument("--private-key", required=True)
    keys.add_argument("--public-key", required=True)
    keys.set_defaults(func=cmd_keygen)

    create = sub.add_parser("create-package", help="Create an offline evidence package")
    create.add_argument("input")
    create.add_argument("--out", required=True)
    mode = create.add_mutually_exclusive_group(required=True)
    mode.add_argument("--signing-key")
    mode.add_argument("--unsigned", action="store_true")
    create.add_argument("--metadata")
    create.set_defaults(func=cmd_create)

    p_hash = sub.add_parser("hash", help="Calculate file SHA256")
    p_hash.add_argument("file_path")
    p_hash.set_defaults(func=cmd_hash)

    p_qr = sub.add_parser(
        "qr",
        help="Generate an advisory QR navigation payload/link helper",
    )
    p_qr.add_argument("record_id", nargs="?")
    p_qr.add_argument("content_hash", nargs="?")
    p_qr.add_argument("archive_ref", nargs="?")
    p_qr.add_argument("--batch", action="store_true")
    p_qr.set_defaults(func=cmd_qr)

    p_validate_records = sub.add_parser(
        "validate-records",
        help="Validate canonical records using shared strict JSON, schema and format checks",
    )
    p_validate_records.add_argument("path", nargs="?", default="records")
    p_validate_records.add_argument("--repo-root", help="Canonical repository root; relative paths use this root")
    p_validate_records.set_defaults(func=cmd_validate_records)

    p_verify_package = sub.add_parser(
        "verify-package",
        help="Run a local HC verification package manifest and file integrity check",
    )
    p_verify_package.add_argument("package_path")
    p_verify_package.add_argument("--trusted-key", metavar="PUBLIC_PEM")
    p_verify_package.add_argument(
        "--summary",
        action="store_true",
        help="Print a short operator summary instead of full JSON",
    )
    p_verify_package.set_defaults(func=cmd_verify_package)

    p_qr_public_validator = sub.add_parser(
        "qr-public-validator",
        help="Check one QR payload against allowed local records",
        description=(
            "Run the combined local QR and Public Validator advisory check. "
            "The command does not fetch URLs, prove QR authenticity, or provide trust authority."
        ),
    )
    p_qr_public_validator.add_argument(
        "payload_json",
        help="One local QR payload JSON string",
    )
    p_qr_public_validator.set_defaults(func=cmd_qr_public_validator)

    p_egress_evaluate = sub.add_parser(
        "egress-evaluate",
        help="Evaluate one local optical egress telemetry event",
        description=(
            "Run the deterministic HC Egress Guard evidence-only evaluator. "
            "It does not authenticate hardware, actuate a shutter, or make a "
            "quantum-security claim."
        ),
    )
    p_egress_evaluate.add_argument(
        "event_path",
        help="Path to one local hc-egress-sensor-event-v1 JSON file",
    )
    p_egress_evaluate.add_argument(
        "--policy",
        dest="policy_path",
        required=True,
        help="Path to one local hc-egress-policy-v1 JSON file",
    )
    p_egress_evaluate.set_defaults(func=cmd_egress_evaluate)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if (
        args.command == "qr"
        and not args.batch
        and not (args.record_id and args.content_hash and args.archive_ref)
    ):
        parser.error(
            "qr requires <record_id> <content_hash> <archive_ref>, or use --batch"
        )
    if (
        args.command == "qr"
        and args.batch
        and (args.record_id or args.content_hash or args.archive_ref)
    ):
        parser.error("--batch cannot be used with positional arguments")
    if args.command == "verify":
        if args.package_path is not None and (args.path is not None or args.repo_root is not None):
            parser.error("--package cannot be combined with a record path or --repo-root")
        if args.package_path is None and (args.trusted_key or args.summary):
            parser.error("--trusted-key and --summary require --package")
    try:
        return args.func(args)
    except (EOFError, getpass.GetPassWarning):
        print("A terminal with hidden passphrase entry is required.", file=sys.stderr)
    except (ValueError, OSError, Unavailable, UnsupportedAlgorithm) as exc:
        print(f"Error: {_summary_value(exc)}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
