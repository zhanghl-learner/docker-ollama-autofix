"""Bind a downloaded GitHub Release asset to verified evaluation provenance."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from autofix.property_apply import PropertyApplyPolicyError, publish_json_exclusive


RELEASE_BINDING_SCHEMA = "autofix-evaluation-release-binding"
RELEASE_BINDING_VERSION = 1
_MAX_JSON_BYTES = 4 * 1024 * 1024
_SAFE_RELEASE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_WORKFLOW = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml$"
)
_GIT_DIGEST = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_PROVENANCE_FIELDS = {
    "schema", "version", "verified", "provider", "artifact_type",
    "artifact_sha256", "publication_version", "release", "repository",
    "signer_workflow", "source_digest", "source_ref", "oidc_issuer",
    "predicate_type", "deny_self_hosted_runners", "verification_mode",
    "bundle_sha256", "trusted_root_sha256", "attestation_count", "verifier",
}


class EvaluationReleaseError(ValueError):
    """Raised when a release asset cannot be bound to trusted evidence."""


@dataclass(frozen=True)
class EvaluationReleaseBinding:
    """Successful byte-for-byte release asset binding evidence."""

    publication_sha256: str
    publication_version: int
    release: str
    repository: str
    tag: str
    asset_name: str
    source_digest: str
    signer_workflow: str
    provenance_receipt_sha256: str

    def to_dict(self) -> dict[str, Any]:
        """Return a stable path-free release binding receipt."""

        return {
            "schema": RELEASE_BINDING_SCHEMA,
            "version": RELEASE_BINDING_VERSION,
            "verified": True,
            "provider": "github",
            "publication_sha256": self.publication_sha256,
            "release_asset_sha256": self.publication_sha256,
            "publication_version": self.publication_version,
            "release": self.release,
            "repository": self.repository,
            "tag": self.tag,
            "source_ref": f"refs/tags/{self.tag}",
            "source_digest": self.source_digest,
            "signer_workflow": self.signer_workflow,
            "asset_name": self.asset_name,
            "provenance_receipt_sha256": self.provenance_receipt_sha256,
        }


def _regular_bytes(path: Path | str, *, label: str) -> bytes:
    candidate = Path(path).expanduser()
    if candidate.is_symlink():
        raise EvaluationReleaseError(f"{label} must be a regular non-symlink file")
    resolved = candidate.resolve()
    if not resolved.is_file():
        raise EvaluationReleaseError(f"{label} must be a regular non-symlink file")
    try:
        size = resolved.stat().st_size
        if size <= 0 or size > _MAX_JSON_BYTES:
            raise EvaluationReleaseError(
                f"{label} must contain between 1 and {_MAX_JSON_BYTES} bytes"
            )
        return resolved.read_bytes()
    except OSError as exc:
        raise EvaluationReleaseError(f"Unable to read {label.lower()}") from exc


def _json_object(raw: bytes, label: str) -> dict[str, Any]:
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvaluationReleaseError(f"{label} must be valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise EvaluationReleaseError(f"{label} must be a JSON object")
    return value


def bind_evaluation_release_asset(
    publication_path: Path | str,
    release_asset_path: Path | str,
    provenance_receipt_path: Path | str,
    output_path: Path | str,
    *,
    repository: str,
    tag: str,
    asset_name: str,
    expected_source_digest: str,
    expected_signer_workflow: str,
) -> Path:
    """Verify downloaded release bytes and publish immutable binding evidence."""

    repository = repository.strip()
    tag = tag.strip()
    asset_name = asset_name.strip()
    expected_source_digest = expected_source_digest.strip().lower()
    expected_signer_workflow = expected_signer_workflow.strip()
    if _REPOSITORY.fullmatch(repository) is None:
        raise EvaluationReleaseError("Repository must use exact owner/repository form")
    if _SAFE_RELEASE.fullmatch(tag) is None:
        raise EvaluationReleaseError("Tag must be a safe release identifier")
    if _GIT_DIGEST.fullmatch(expected_source_digest) is None:
        raise EvaluationReleaseError("Source digest must be a 40- or 64-digit Git digest")
    if _WORKFLOW.fullmatch(expected_signer_workflow) is None:
        raise EvaluationReleaseError("Signer workflow identity is invalid")

    publication_raw = _regular_bytes(publication_path, label="Publication")
    asset_raw = _regular_bytes(release_asset_path, label="Release asset")
    if asset_raw != publication_raw:
        raise EvaluationReleaseError("Downloaded release asset bytes do not match publication")
    publication = _json_object(publication_raw, "Publication")
    release = publication.get("release")
    if (
        publication.get("schema") != "autofix-evaluation-publication"
        or publication.get("version") not in {1, 2}
        or not isinstance(release, str)
        or _SAFE_RELEASE.fullmatch(release) is None
    ):
        raise EvaluationReleaseError("Publication has an unsupported identity")
    expected_asset_name = f"autofix-evaluation-{release}.json"
    if asset_name != expected_asset_name or Path(asset_name).name != asset_name:
        raise EvaluationReleaseError(
            f"Release asset name must be exactly {expected_asset_name}"
        )

    receipt_raw = _regular_bytes(provenance_receipt_path, label="Provenance receipt")
    receipt = _json_object(receipt_raw, "Provenance receipt")
    if set(receipt) != _PROVENANCE_FIELDS:
        raise EvaluationReleaseError("Provenance receipt has an unsupported structure")
    publication_sha256 = hashlib.sha256(publication_raw).hexdigest()
    verifier = receipt.get("verifier")
    verification_mode = receipt.get("verification_mode")
    bundle_sha256 = receipt.get("bundle_sha256")
    trusted_root_sha256 = receipt.get("trusted_root_sha256")
    if (
        receipt.get("schema") != "autofix-evaluation-provenance-verification"
        or receipt.get("version") != 1
        or receipt.get("verified") is not True
        or receipt.get("provider") != "github"
        or receipt.get("artifact_type") != "evaluation-publication"
        or receipt.get("artifact_sha256") != publication_sha256
        or receipt.get("publication_version") != publication["version"]
        or receipt.get("release") != release
        or receipt.get("repository") != repository
        or receipt.get("signer_workflow") != expected_signer_workflow
        or receipt.get("source_digest") != expected_source_digest
        or receipt.get("source_ref") != f"refs/tags/{tag}"
        or receipt.get("oidc_issuer") != "https://token.actions.githubusercontent.com"
        or receipt.get("predicate_type") != "https://slsa.dev/provenance/v1"
        or receipt.get("deny_self_hosted_runners") is not True
        or not isinstance(receipt.get("attestation_count"), int)
        or receipt["attestation_count"] < 1
        or verification_mode not in {"online-api", "offline-bundle"}
        or (
            verification_mode == "online-api"
            and (bundle_sha256 is not None or trusted_root_sha256 is not None)
        )
        or (
            verification_mode == "offline-bundle"
            and (
                not isinstance(bundle_sha256, str)
                or _SHA256.fullmatch(bundle_sha256) is None
                or not isinstance(trusted_root_sha256, str)
                or _SHA256.fullmatch(trusted_root_sha256) is None
            )
        )
        or not isinstance(verifier, dict)
        or set(verifier) != {"name", "version", "output_sha256"}
        or verifier.get("name") != "gh"
        or not isinstance(verifier.get("version"), str)
        or not verifier["version"]
        or not isinstance(verifier.get("output_sha256"), str)
        or _SHA256.fullmatch(verifier["output_sha256"]) is None
    ):
        raise EvaluationReleaseError(
            "Provenance receipt does not match the release publication policy"
        )

    binding = EvaluationReleaseBinding(
        publication_sha256=publication_sha256,
        publication_version=publication["version"],
        release=release,
        repository=repository,
        tag=tag,
        asset_name=asset_name,
        source_digest=expected_source_digest,
        signer_workflow=expected_signer_workflow,
        provenance_receipt_sha256=hashlib.sha256(receipt_raw).hexdigest(),
    )
    try:
        publish_json_exclusive(
            Path(output_path).expanduser().resolve(),
            binding.to_dict(),
            label="Evaluation release binding",
        )
    except PropertyApplyPolicyError as exc:
        raise EvaluationReleaseError(str(exc)) from exc
    return Path(output_path).expanduser().resolve()
