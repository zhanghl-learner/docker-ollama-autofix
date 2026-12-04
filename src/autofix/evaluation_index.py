"""Deterministic release indexes and Ed25519 authorization evidence."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from autofix.property_apply import PropertyApplyPolicyError, publish_json_exclusive


INDEX_SCHEMA = "autofix-evaluation-release-index"
INDEX_SIGNATURE_SCHEMA = "autofix-evaluation-release-index-signature"
INDEX_VERIFICATION_SCHEMA = "autofix-evaluation-release-index-signature-verification"
INDEX_NAMESPACE = "autofix-evaluation-release-index-v1"
_MAX_BYTES = 4 * 1024 * 1024
_MAX_KEY_BYTES = 64 * 1024
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_INDEX_FIELDS = {
    "schema", "version", "release", "repository", "tag", "source_ref",
    "source_digest", "signer_workflow", "publication", "evidence",
}
_SIGNATURE_FIELDS = {
    "schema", "version", "algorithm", "namespace", "index_sha256",
    "release", "repository", "tag", "signed_at", "signer",
    "public_key_sha256", "signature",
}


class EvaluationIndexError(ValueError):
    """Raised when release index evidence is malformed or inconsistent."""


def _bytes(path: Path | str, label: str, limit: int = _MAX_BYTES) -> bytes:
    candidate = Path(path).expanduser()
    if candidate.is_symlink() or not candidate.resolve().is_file():
        raise EvaluationIndexError(f"{label} must be a regular non-symlink file")
    raw = candidate.resolve().read_bytes()
    if not raw or len(raw) > limit:
        raise EvaluationIndexError(f"{label} has an invalid size")
    return raw


def _object(raw: bytes, label: str) -> dict[str, Any]:
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvaluationIndexError(f"{label} must be valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise EvaluationIndexError(f"{label} must be a JSON object")
    return value


def _publish(path: Path | str, payload: dict[str, Any], label: str) -> Path:
    destination = Path(path).expanduser().resolve()
    try:
        publish_json_exclusive(destination, payload, label=label)
    except PropertyApplyPolicyError as exc:
        raise EvaluationIndexError(str(exc)) from exc
    return destination


def create_evaluation_release_index(
    publication_path: Path | str,
    provenance_path: Path | str,
    binding_path: Path | str,
    output_path: Path | str,
) -> Path:
    """Reauthenticate the release evidence chain and publish a deterministic index."""

    publication_raw = _bytes(publication_path, "Publication")
    provenance_raw = _bytes(provenance_path, "Provenance receipt")
    binding_raw = _bytes(binding_path, "Release binding")
    publication = _object(publication_raw, "Publication")
    provenance = _object(provenance_raw, "Provenance receipt")
    binding = _object(binding_raw, "Release binding")
    publication_sha = hashlib.sha256(publication_raw).hexdigest()
    provenance_sha = hashlib.sha256(provenance_raw).hexdigest()
    binding_sha = hashlib.sha256(binding_raw).hexdigest()
    release = publication.get("release")
    if (
        publication.get("schema") != "autofix-evaluation-publication"
        or publication.get("version") not in {1, 2}
        or not isinstance(release, str)
        or _SAFE.fullmatch(release) is None
    ):
        raise EvaluationIndexError("Publication identity is invalid")
    common = (
        provenance.get("repository"), provenance.get("source_digest"),
        provenance.get("source_ref"), provenance.get("signer_workflow"),
    )
    if (
        provenance.get("schema") != "autofix-evaluation-provenance-verification"
        or provenance.get("version") != 1
        or provenance.get("verified") is not True
        or provenance.get("artifact_sha256") != publication_sha
        or provenance.get("release") != release
        or binding.get("schema") != "autofix-evaluation-release-binding"
        or binding.get("version") != 1
        or binding.get("verified") is not True
        or binding.get("publication_sha256") != publication_sha
        or binding.get("release_asset_sha256") != publication_sha
        or binding.get("release") != release
        or binding.get("provenance_receipt_sha256") != provenance_sha
        or common != (
            binding.get("repository"), binding.get("source_digest"),
            binding.get("source_ref"), binding.get("signer_workflow"),
        )
        or binding.get("tag") is None
        or binding.get("source_ref") != f"refs/tags/{binding['tag']}"
    ):
        raise EvaluationIndexError("Release evidence chain is inconsistent")
    repository, source_digest, source_ref, signer_workflow = common
    asset_name = binding.get("asset_name")
    if not all(isinstance(value, str) and value for value in common):
        raise EvaluationIndexError("Release identity values are invalid")
    if not isinstance(asset_name, str) or Path(asset_name).name != asset_name:
        raise EvaluationIndexError("Release asset name is invalid")
    payload = {
        "schema": INDEX_SCHEMA,
        "version": 1,
        "release": release,
        "repository": repository,
        "tag": binding["tag"],
        "source_ref": source_ref,
        "source_digest": source_digest,
        "signer_workflow": signer_workflow,
        "publication": {
            "asset_name": asset_name,
            "sha256": publication_sha,
            "schema_version": publication["version"],
        },
        "evidence": {
            "provenance_receipt_sha256": provenance_sha,
            "release_binding_sha256": binding_sha,
        },
    }
    return _publish(output_path, payload, "Evaluation release index")


def _index(raw: bytes) -> dict[str, Any]:
    data = _object(raw, "Release index")
    if set(data) != _INDEX_FIELDS or data.get("schema") != INDEX_SCHEMA or data.get("version") != 1:
        raise EvaluationIndexError("Release index has an unsupported structure")
    if not all(isinstance(data.get(key), str) and data[key] for key in ("release", "repository", "tag", "source_ref", "source_digest", "signer_workflow")):
        raise EvaluationIndexError("Release index identity is invalid")
    if not isinstance(data.get("publication"), dict) or not isinstance(data.get("evidence"), dict):
        raise EvaluationIndexError("Release index evidence is invalid")
    for value in (
        data["publication"].get("sha256"),
        data["evidence"].get("provenance_receipt_sha256"),
        data["evidence"].get("release_binding_sha256"),
    ):
        if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
            raise EvaluationIndexError("Release index contains an invalid digest")
    return data


def _fingerprint(key: Ed25519PublicKey) -> str:
    raw = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(raw).hexdigest()


def _message(payload: dict[str, Any]) -> bytes:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return INDEX_NAMESPACE.encode("ascii") + b"\0" + canonical


def sign_evaluation_release_index(
    index_path: Path | str,
    private_key_path: Path | str,
    output_path: Path | str,
    *,
    signer: str,
    expected_index_sha256: str,
) -> Path:
    """Sign exact release index bytes with an explicit Ed25519 private key."""

    raw = _bytes(index_path, "Release index")
    index = _index(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if expected_index_sha256.lower() != digest:
        raise EvaluationIndexError("Expected release index SHA-256 does not match")
    try:
        key = serialization.load_pem_private_key(_bytes(private_key_path, "Private key", _MAX_KEY_BYTES), password=None)
    except (TypeError, ValueError) as exc:
        raise EvaluationIndexError("Private key must be unencrypted PEM Ed25519") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise EvaluationIndexError("Private key algorithm must be Ed25519")
    signer = signer.strip()
    if not signer or len(signer) > 200:
        raise EvaluationIndexError("Signer must contain between 1 and 200 characters")
    payload = {
        "schema": INDEX_SIGNATURE_SCHEMA,
        "version": 1,
        "algorithm": "ed25519",
        "namespace": INDEX_NAMESPACE,
        "index_sha256": digest,
        "release": index["release"],
        "repository": index["repository"],
        "tag": index["tag"],
        "signed_at": datetime.now(timezone.utc).isoformat(),
        "signer": signer,
        "public_key_sha256": _fingerprint(key.public_key()),
    }
    payload["signature"] = base64.b64encode(key.sign(_message(payload))).decode("ascii")
    return _publish(output_path, payload, "Evaluation release index signature")


def verify_evaluation_release_index_signature(
    index_path: Path | str,
    signature_path: Path | str,
    public_key_path: Path | str,
) -> dict[str, Any]:
    """Verify exact index bytes and signed identity using an external trusted key."""

    raw = _bytes(index_path, "Release index")
    index = _index(raw)
    evidence = _object(_bytes(signature_path, "Index signature"), "Index signature")
    if (
        set(evidence) != _SIGNATURE_FIELDS
        or evidence.get("schema") != INDEX_SIGNATURE_SCHEMA
        or evidence.get("version") != 1
        or evidence.get("algorithm") != "ed25519"
        or evidence.get("namespace") != INDEX_NAMESPACE
        or not isinstance(evidence.get("signer"), str)
        or not evidence["signer"]
        or not isinstance(evidence.get("signed_at"), str)
    ):
        raise EvaluationIndexError("Index signature has an unsupported structure")
    digest = hashlib.sha256(raw).hexdigest()
    if evidence.get("index_sha256") != digest or any(evidence.get(key) != index[key] for key in ("release", "repository", "tag")):
        raise EvaluationIndexError("Index identity does not match signature evidence")
    try:
        key = serialization.load_pem_public_key(_bytes(public_key_path, "Public key", _MAX_KEY_BYTES))
    except (TypeError, ValueError) as exc:
        raise EvaluationIndexError("Public key must be PEM Ed25519") from exc
    if not isinstance(key, Ed25519PublicKey) or evidence.get("public_key_sha256") != _fingerprint(key):
        raise EvaluationIndexError("Trusted Ed25519 public key does not match")
    try:
        signature = base64.b64decode(evidence.get("signature", ""), validate=True)
        if len(signature) != 64:
            raise ValueError("invalid Ed25519 signature length")
        statement = dict(evidence)
        statement.pop("signature")
        key.verify(signature, _message(statement))
    except (binascii.Error, InvalidSignature, ValueError) as exc:
        raise EvaluationIndexError("Release index signature verification failed") from exc
    return {
        "schema": INDEX_VERIFICATION_SCHEMA,
        "version": 1,
        "verified": True,
        "algorithm": "ed25519",
        "namespace": INDEX_NAMESPACE,
        "index_sha256": digest,
        "release": index["release"],
        "repository": index["repository"],
        "tag": index["tag"],
        "signer": evidence["signer"],
        "public_key_sha256": evidence["public_key_sha256"],
        "signed_at": evidence["signed_at"],
    }
