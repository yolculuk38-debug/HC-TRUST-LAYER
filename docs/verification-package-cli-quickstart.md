# Offline package CLI and Python quickstart

On Linux with CPython 3.14, install the wheel and its locked dependencies before going offline. Key generation and publication use directory descriptors, procfs and a filesystem supporting exclusive rename. They stop if those guarantees are unavailable. V2 path comparisons require Unicode 16.0.0.

Create the key pair once. Enter its passphrase at the terminal. Keep the private key outside the input directory. Send the public key independently and confirm its printed SHA-256 fingerprint through a trusted channel.

```sh
hc-trust keygen --private-key desk.pem --public-key desk-public.pem
hc-trust create-package evidence --out delivery.hcpkg --signing-key desk.pem
hc-trust verify --package delivery.hcpkg --trusted-key desk-public.pem --summary
```

The input can be one file or a directory. A destination without the `.hcpkg` suffix creates a directory. Portable packages use uncompressed classic ZIP and must be smaller than 4 GiB. Select `--unsigned` explicitly for an integrity-only package. Use `--metadata claims.json` to include signed descriptive claims. Reviewers accept exit 0 only for a matching independently trusted key and verified signature, complete inventory, file sizes, SHA-256 and BLAKE3. Exit 3 is unsigned integrity, 1 is invalid, 4 is incomplete verification and 2 is a CLI usage error. The Python entry point is `verify_verification_package(path, trusted_key=public_key_path)`.

See the [approved format and threat model](HC-Offline-Paket-V2-Tasarim.md) and [canonical manifest schema](../schema/manifest-v2.schema.json).

## Supply descriptive metadata

Save the following JSON as `claims.json` outside the evidence directory and add
`--metadata claims.json` to `create-package`.

```json
{"author":"News desk","title":"Interview notes","created_at":"2026-12-01T12:00:00Z"}
```

Optional fields are `record_id`, `author`, `title`, `source`, `created_at`,
`witnesses`, and `status`. Use an array of distinct strings for `witnesses`
and UTC in the format shown for `created_at`. A signing key authenticates these
claims as supplied. The author, event time and witness identities still need
independent evidence.

## Choose a trusted key

The receiving newsroom or archive chooses who may sign for each purpose.
For example, an editor confirms the desk custodian's full `sha256:` fingerprint
by calling a previously known number. To compute the fingerprint of the
received public key in the installed HC environment, run:

```sh
python - desk-public.pem <<'PYTHON'
import hashlib
import sys
from pathlib import Path
from cryptography.hazmat.primitives.serialization import load_pem_public_key

key = load_pem_public_key(Path(sys.argv[1]).read_bytes())
print("sha256:" + hashlib.sha256(key.public_bytes_raw()).hexdigest())
PYTHON
```

Compare every digit with the custodian's fingerprint. Keep the approved PEM
outside deliveries, alongside the custodian's name, permitted use and date of
approval. Pass this local copy to `--trusted-key`. If a key is replaced, repeat
the independent check. If it is lost or compromised, stop accepting it for
new deliveries and review earlier packages using independently dated records.
The offline verifier has no revocation feed or authenticated signing time.

## Legacy V1 example

The repository includes a minimal sample package:

```text
examples/verification-package/valid/
├── issuer-proof.json
├── manifest.json
├── metadata/source-info.txt
└── time-evidence.json
```

The manifest lists the file path and expected SHA-256 digest for package evidence. It also references optional issuer proof evidence and local time-existence evidence.

The local directory manifest uses `schema_version: "HC-LOCAL-VERIFICATION-MANIFEST-V1"`, non-empty `package_id` and `record_id`, and a non-empty `files` array. Each file entry uses a canonical relative `path` and lowercase `sha256`; an optional `role` can be `payload`, `proof`, `metadata`, `documentation`, or `opaque`. Optional proof references use the same `path` and `sha256` shape. For example:

```json
{
  "schema_version": "HC-LOCAL-VERIFICATION-MANIFEST-V1",
  "package_id": "HC-PKG-EXAMPLE",
  "record_id": "HC-RECORD-EXAMPLE",
  "files": [
    {"path": "payload.bin", "sha256": "<64 lowercase hex characters>", "role": "payload"}
  ],
  "extensions": {"urn:example:label": "opaque metadata"}
}
```

The verifier inventories the package directory: every regular file other than the root `manifest.json` must appear in `files[]` or in a recognized issuer, timestamp, or witness proof reference. Duplicate JSON keys or paths, unknown fields, non-canonical paths, symlinks, and special filesystem objects make the package invalid. Empty directories do not affect the result. Extension values and unparsed payload bytes remain opaque.

## Run the verifier

Open the repository root with Python 3.14 or newer. In a Bash shell, create a virtual environment beside the checkout, activate it, and install the package:

```bash
python -m venv ../hc-trust-venv
source ../hc-trust-venv/bin/activate
python -m pip install .
```

Run the installed CLI on the sample directory from the same repository root:

```bash
hc-trust verify-package examples/verification-package/valid
```

For a valid package, the command returns exit code `3` and prints JSON with:

```json
{
  "status": "INTEGRITY_ONLY",
  "result_contract_version": "HC-LOCAL-VERIFICATION-RESULT-V2",
  "result_dimensions": {
    "integrity": "INTEGRITY_ONLY",
    "authentication": "NOT_PERFORMED",
    "identity_trust": "NOT_ESTABLISHED",
    "time": "NOT_AUTHENTICATED",
    "policy": "NOT_EVALUATED"
  },
  "human_final_authority": true,
  "verified": false,
  "advisory_only": true,
  "public_safe": true,
  "truth_guarantee": false,
  "checks": {
    "manifest_files_checked": 1,
    "sha256_only": true,
    "issuer_identity_verified": false,
    "external_timestamp_verified": false,
    "signatures_verified": false,
    "witnesses_verified": false
  },
  "issuer_proof": {
    "status": "PRESENT",
    "issuer": "HC-SAMPLE-ISSUER"
  },
  "timestamp_proof": {
    "status": "PRESENT",
    "external_verified": false
  }
}
```

`issuer_proof.status: PRESENT` and `timestamp_proof.status: PRESENT` describe included files that were locally parsed and matched against the manifest. They do not mean issuer identity or an external clock was verified. The CLI can return exit code `3` while those stronger checks remain false.

## Run the operator summary

For a shorter human-readable view:

```bash
hc-trust verify-package examples/verification-package/valid --summary
```

Expected summary fields include:

```text
HC verification package summary
result_contract_version: HC-LOCAL-VERIFICATION-RESULT-V2
integrity: INTEGRITY_ONLY
authentication: NOT_PERFORMED
identity_trust: NOT_ESTABLISHED
time: NOT_AUTHENTICATED
policy: NOT_EVALUATED
human_final_authority: true
status: INTEGRITY_ONLY
verified: false
files_checked: 1
issuer_proof: PRESENT
timestamp_proof: PRESENT
advisory_only: true
public_safe: true
truth_guarantee: false
```

The current V1 package verifier returns `INTEGRITY_ONLY` with exit code `3` when the local integrity checks pass, or `INVALID` with exit code `1` when evidence is missing or conflicting. `REVIEW_REQUIRED` is reserved in the result contract and also maps to exit code `1`. An empty file list is `INVALID` under the V1 manifest schema.

`human_review_required` describes the integrity result. An `INTEGRITY_ONLY` result sets this field to `true` and preserves `human_final_authority: true` for consequential interpretation.

SDK and JSON consumers can select the result contract using `result_contract_version`; `schema_version` identifies the input manifest. The legacy `status` field is the value of `result_dimensions.integrity`. For example, a manifest may match the bytes of a signed invoice, while the signer and the time of signing both remain unverified.

## Try a changed file

Copy the sample to a temporary directory and change one file in the copy:

```bash
scratch_dir=$(mktemp -d)
cp -R examples/verification-package/valid "$scratch_dir/package"
printf '\nchanged copy\n' >> "$scratch_dir/package/metadata/source-info.txt"
exit_code=0
hc-trust verify-package "$scratch_dir/package" --summary || exit_code=$?
printf 'Exit code: %s\n' "$exit_code"
```

The summary reports `integrity: INVALID` and `sha256_mismatch:metadata/source-info.txt`. The command exits with code `1`.

## Use the Python SDK

Run this from the repository root in the same environment. The SDK takes a
directory path and returns a dictionary with the same fields as the CLI JSON:

```python
from pathlib import Path

from hc_trust.verification_package import verify_verification_package

package = Path("examples/verification-package/valid")
result = verify_verification_package(package)
print(result["result_contract_version"])
print(result["result_dimensions"]["integrity"])
print(result["result_dimensions"]["authentication"])
```

The included example prints `HC-LOCAL-VERIFICATION-RESULT-V2`, `INTEGRITY_ONLY`, and
`NOT_PERFORMED` on separate lines.

## Inspect the signature/witness fixture package

A second non-canonical example package is available at:

```text
examples/verification-package/signature-witness-fixture/
```

Run the full JSON verifier output for this fixture package:

```bash
hc-trust verify-package examples/verification-package/signature-witness-fixture
```

This package demonstrates local fixture files for `signature-proof.json` and `witness-proof.json` without granting new verification authority. In the full JSON output, inspect the fixture-related checks for the expected boundary:

```text
advisory_only: true
public_safe: true
truth_guarantee: false
checks.signatures_verified: false
checks.witnesses_verified: false
```

Use `--summary` only when you need the shorter operator summary fields; the fixture-specific signature and witness check keys are visible in the full JSON output.

If a listed file is missing, its bytes do not match the declared digest, or its path is outside the package boundary, the command returns non-zero and reports `missing_evidence` or `conflicting_evidence`. Malformed manifest or parsed proof JSON also fails; other listed payload content is not parsed, so malformed payload bytes can still match their declared digest.

## What this proves

This shows only that the manifest-listed local files match their declared SHA-256 digests and that any optional issuer, local-time, or witness fixture file included in the package was present, well-formed for this local parser, and internally bound as described. These files and their declarations are not authenticated by an external issuer, timestamp service, or witness authority.

## What this does not prove

This does not verify:

- legal truth;
- identity;
- witness authority;
- QR authenticity;
- media provenance;
- external timestamp authority;
- signing validity;
- federation state;
- production readiness.

Those are later layers.
