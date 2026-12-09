"""Verify a signed Draft Release asset set before publication."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from autofix.evaluation_index import (
    EvaluationIndexError,
    verify_evaluation_release_index_signature,
)
from autofix.property_apply import PropertyApplyPolicyError, publish_json_exclusive


PUBLISH_GATE_SCHEMA = "autofix-evaluation-release-publish-gate"
_MAX_BYTES = 4 * 1024 * 1024
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_WORKFLOW = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml$"
)
_GIT_DIGEST = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_INDEX_FIELDS = {
    "schema", "version", "release", "repository", "tag", "source_ref",
    "source_digest", "signer_workflow", "publication", "evidence",
}


class EvaluationPublishGateError(ValueError):
    """Raised when a Draft Release is not safe to publish."""


def _regular_bytes(path: Path | str, label: str) -> tuple[Path, bytes]:
    candidate = Path(path).expanduser()
    if candidate.is_symlink():
        raise EvaluationPublishGateError(f"{label} must be a regular non-symlink file")
    resolved = candidate.resolve()
    if not resolved.is_file():
        raise EvaluationPublishGateError(f"{label} must be a regular non-symlink file")
    raw = resolved.read_bytes()
    if not raw or len(raw) > _MAX_BYTES:
        raise EvaluationPublishGateError(f"{label} has an invalid size")
    return resolved, raw


def _json_object(raw: bytes, label: str) -> dict[str, Any]:
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvaluationPublishGateError(f"{label} must be valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise EvaluationPublishGateError(f"{label} must be a JSON object")
    return value


def _canonical_names(release: str, publication_name: str) -> dict[str, str]:
    if _SAFE.fullmatch(release) is None:
        raise EvaluationPublishGateError("Evaluation release identifier is invalid")
    expected_publication = f"autofix-evaluation-{release}.json"
    if publication_name != expected_publication:
        raise EvaluationPublishGateError(
            f"Publication asset name must be exactly {expected_publication}"
        )
    return {
        "publication": publication_name,
        "index": f"autofix-evaluation-{release}.index.json",
        "signature": f"autofix-evaluation-{release}.index.sig.json",
    }


def _release_assets(metadata: dict[str, Any], *, tag: str) -> dict[str, int]:
    if set(metadata) != {"tagName", "isDraft", "isImmutable", "assets"}:
        raise EvaluationPublishGateError("Release metadata has an unsupported structure")
    if metadata.get("tagName") != tag:
        raise EvaluationPublishGateError("Release metadata tag does not match")
    if metadata.get("isDraft") is not True or metadata.get("isImmutable") is not False:
        raise EvaluationPublishGateError("A mutable Draft Release is required")
    assets = metadata.get("assets")
    if not isinstance(assets, list):
        raise EvaluationPublishGateError("Release asset inventory is invalid")
    result: dict[str, int] = {}
    for asset in assets:
        if not isinstance(asset, dict):
            raise EvaluationPublishGateError("Release asset inventory is invalid")
        name = asset.get("name")
        size = asset.get("size")
        if (
            not isinstance(name, str)
            or Path(name).name != name
            or not isinstance(size, int)
            or isinstance(size, bool)
            or size <= 0
            or name in result
        ):
            raise EvaluationPublishGateError("Release asset identity is invalid")
        result[name] = size
    return result


def verify_evaluation_release_publish_gate(
    publication_path: Path | str,
    index_path: Path | str,
    signature_path: Path | str,
    release_metadata_path: Path | str,
    public_key_path: Path | str,
    output_path: Path | str,
    *,
    repository: str,
    tag: str,
    expected_source_digest: str,
    expected_signer_workflow: str,
    expected_index_sha256: str,
    expected_authorizer: str,
) -> Path:
    """Verify exact downloaded assets and publish a path-free gate receipt."""

    repository = repository.strip()
    tag = tag.strip()
    expected_source_digest = expected_source_digest.strip().lower()
    expected_signer_workflow = expected_signer_workflow.strip()
    expected_index_sha256 = expected_index_sha256.strip().lower()
    expected_authorizer = expected_authorizer.strip()
    if _REPOSITORY.fullmatch(repository) is None:
        raise EvaluationPublishGateError("Repository must use exact owner/repository form")
    if _SAFE.fullmatch(tag) is None:
        raise EvaluationPublishGateError("Tag must be a safe release identifier")
    if _GIT_DIGEST.fullmatch(expected_source_digest) is None:
        raise EvaluationPublishGateError("Source digest must be a 40- or 64-digit Git digest")
    if _WORKFLOW.fullmatch(expected_signer_workflow) is None:
        raise EvaluationPublishGateError("Signer workflow identity is invalid")
    if _SHA256.fullmatch(expected_index_sha256) is None:
        raise EvaluationPublishGateError("Expected index SHA-256 is invalid")
    if not expected_authorizer or len(expected_authorizer) > 200:
        raise EvaluationPublishGateError("Expected authorizer must contain 1 to 200 characters")

    publication_file, publication_raw = _regular_bytes(publication_path, "Publication asset")
    index_file, index_raw = _regular_bytes(index_path, "Release index asset")
    signature_file, signature_raw = _regular_bytes(signature_path, "Index signature asset")
    _, metadata_raw = _regular_bytes(release_metadata_path, "Release metadata")
    index = _json_object(index_raw, "Release index")
    if set(index) != _INDEX_FIELDS:
        raise EvaluationPublishGateError("Release index has an unsupported structure")
    publication = index.get("publication")
    evidence = index.get("evidence")
    if (
        not isinstance(publication, dict)
        or set(publication) != {"asset_name", "sha256", "schema_version"}
        or not isinstance(evidence, dict)
        or set(evidence) != {"provenance_receipt_sha256", "release_binding_sha256"}
    ):
        raise EvaluationPublishGateError("Release index publication identity is invalid")
    release = index.get("release")
    publication_name = publication.get("asset_name")
    if not isinstance(release, str) or not isinstance(publication_name, str):
        raise EvaluationPublishGateError("Release index publication identity is invalid")
    names = _canonical_names(release, publication_name)
    paths = {
        "publication": publication_file,
        "index": index_file,
        "signature": signature_file,
    }
    for role, asset_path in paths.items():
        if asset_path.name != names[role]:
            raise EvaluationPublishGateError(
                f"{role.capitalize()} asset filename must be exactly {names[role]}"
            )

    publication_sha256 = hashlib.sha256(publication_raw).hexdigest()
    index_sha256 = hashlib.sha256(index_raw).hexdigest()
    signature_sha256 = hashlib.sha256(signature_raw).hexdigest()
    if publication.get("sha256") != publication_sha256:
        raise EvaluationPublishGateError("Publication bytes do not match the signed index")
    if index_sha256 != expected_index_sha256:
        raise EvaluationPublishGateError("Release index does not match the reviewed SHA-256")
    publication_payload = _json_object(publication_raw, "Publication asset")
    if (
        publication_payload.get("schema") != "autofix-evaluation-publication"
        or publication_payload.get("version") not in {1, 2}
        or publication_payload.get("release") != release
        or publication.get("schema_version") != publication_payload.get("version")
    ):
        raise EvaluationPublishGateError("Publication identity does not match the release index")

    if (
        index.get("repository") != repository
        or index.get("tag") != tag
        or index.get("source_ref") != f"refs/tags/{tag}"
        or index.get("source_digest") != expected_source_digest
        or index.get("signer_workflow") != expected_signer_workflow
    ):
        raise EvaluationPublishGateError("Release index does not match the trusted release policy")
    try:
        authorization = verify_evaluation_release_index_signature(
            index_file, signature_file, public_key_path
        )
    except (OSError, EvaluationIndexError) as exc:
        raise EvaluationPublishGateError(str(exc)) from exc
    if authorization.get("signer") != expected_authorizer:
        raise EvaluationPublishGateError("Index signer label does not match the expected authorizer")

    metadata = _json_object(metadata_raw, "Release metadata")
    inventory = _release_assets(metadata, tag=tag)
    if set(inventory) != set(names.values()):
        raise EvaluationPublishGateError("Draft Release asset set is not exactly the signed publication set")
    raw_by_role = {
        "publication": publication_raw,
        "index": index_raw,
        "signature": signature_raw,
    }
    for role, name in names.items():
        if inventory[name] != len(raw_by_role[role]):
            raise EvaluationPublishGateError(f"Draft Release {role} asset size does not match")

    payload = {
        "schema": PUBLISH_GATE_SCHEMA,
        "version": 1,
        "verified": True,
        "provider": "github",
        "repository": repository,
        "tag": tag,
        "source_ref": f"refs/tags/{tag}",
        "source_digest": expected_source_digest,
        "signer_workflow": expected_signer_workflow,
        "evaluation_release": release,
        "release_state": {
            "is_draft": True,
            "is_immutable": False,
            "asset_names": [names[role] for role in ("publication", "index", "signature")],
        },
        "assets": [
            {
                "role": "publication",
                "name": names["publication"],
                "sha256": publication_sha256,
                "size": len(publication_raw),
            },
            {
                "role": "index",
                "name": names["index"],
                "sha256": index_sha256,
                "size": len(index_raw),
            },
            {
                "role": "signature",
                "name": names["signature"],
                "sha256": signature_sha256,
                "size": len(signature_raw),
            },
        ],
        "authorization": {
            "algorithm": authorization["algorithm"],
            "public_key_sha256": authorization["public_key_sha256"],
            "signer": authorization["signer"],
            "signed_at": authorization["signed_at"],
            "index_sha256": authorization["index_sha256"],
        },
    }
    destination = Path(output_path).expanduser().resolve()
    try:
        publish_json_exclusive(destination, payload, label="Evaluation release publish gate")
    except PropertyApplyPolicyError as exc:
        raise EvaluationPublishGateError(str(exc)) from exc
    return destination
