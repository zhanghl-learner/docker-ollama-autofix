from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from autofix.evaluation_index import (
    EvaluationIndexError,
    create_evaluation_release_index,
    sign_evaluation_release_index,
    verify_evaluation_release_index_signature,
)


def _chain(tmp_path: Path) -> tuple[Path, Path, Path]:
    publication = tmp_path / "r1.json"
    publication.write_text(json.dumps({"schema":"autofix-evaluation-publication","version":2,"release":"r1"})+"\n", encoding="utf-8")
    psha = hashlib.sha256(publication.read_bytes()).hexdigest()
    provenance = tmp_path / "provenance.json"
    provenance.write_text(json.dumps({"schema":"autofix-evaluation-provenance-verification","version":1,"verified":True,"artifact_sha256":psha,"release":"r1","repository":"owner/repo","source_digest":"a"*40,"source_ref":"refs/tags/r1","signer_workflow":"owner/repo/.github/workflows/release.yml"})+"\n", encoding="utf-8")
    provsha = hashlib.sha256(provenance.read_bytes()).hexdigest()
    binding = tmp_path / "binding.json"
    binding.write_text(json.dumps({"schema":"autofix-evaluation-release-binding","version":1,"verified":True,"publication_sha256":psha,"release_asset_sha256":psha,"release":"r1","repository":"owner/repo","tag":"r1","source_ref":"refs/tags/r1","source_digest":"a"*40,"signer_workflow":"owner/repo/.github/workflows/release.yml","asset_name":"autofix-evaluation-r1.json","provenance_receipt_sha256":provsha})+"\n", encoding="utf-8")
    return publication, provenance, binding


def _keys(tmp_path: Path) -> tuple[Path, Path]:
    key = Ed25519PrivateKey.generate()
    private = tmp_path / "private.pem"
    public = tmp_path / "public.pem"
    private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    public.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    return private, public


def test_release_index_is_deterministic_and_signable(tmp_path: Path) -> None:
    publication, provenance, binding = _chain(tmp_path)
    index = create_evaluation_release_index(publication, provenance, binding, tmp_path / "index.json")
    payload = json.loads(index.read_text(encoding="utf-8"))
    assert payload["publication"]["sha256"] == hashlib.sha256(publication.read_bytes()).hexdigest()
    private, public = _keys(tmp_path)
    digest = hashlib.sha256(index.read_bytes()).hexdigest()
    signature = sign_evaluation_release_index(index, private, tmp_path / "index.sig.json", signer="reviewer", expected_index_sha256=digest)
    verified = verify_evaluation_release_index_signature(index, signature, public)
    assert verified["verified"] is True
    assert verified["index_sha256"] == digest


def test_index_rejects_evidence_chain_drift(tmp_path: Path) -> None:
    publication, provenance, binding = _chain(tmp_path)
    data = json.loads(binding.read_text(encoding="utf-8"))
    data["source_digest"] = "b" * 40
    binding.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(EvaluationIndexError, match="inconsistent"):
        create_evaluation_release_index(publication, provenance, binding, tmp_path / "index.json")


def test_index_signature_rejects_index_tampering(tmp_path: Path) -> None:
    publication, provenance, binding = _chain(tmp_path)
    index = create_evaluation_release_index(publication, provenance, binding, tmp_path / "index.json")
    private, public = _keys(tmp_path)
    signature = sign_evaluation_release_index(index, private, tmp_path / "index.sig.json", signer="reviewer", expected_index_sha256=hashlib.sha256(index.read_bytes()).hexdigest())
    index.write_bytes(index.read_bytes() + b" ")
    with pytest.raises(EvaluationIndexError):
        verify_evaluation_release_index_signature(index, signature, public)


def test_index_signing_requires_reviewed_digest(tmp_path: Path) -> None:
    publication, provenance, binding = _chain(tmp_path)
    index = create_evaluation_release_index(publication, provenance, binding, tmp_path / "index.json")
    private, _ = _keys(tmp_path)
    with pytest.raises(EvaluationIndexError, match="does not match"):
        sign_evaluation_release_index(index, private, tmp_path / "index.sig.json", signer="reviewer", expected_index_sha256="0"*64)
