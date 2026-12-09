from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from autofix.evaluation_index import (
    create_evaluation_release_index,
    sign_evaluation_release_index,
)
from autofix.evaluation_publish_gate import (
    EvaluationPublishGateError,
    verify_evaluation_release_publish_gate,
)


RELEASE = "r1"
REPOSITORY = "owner/repo"
TAG = "v1"
SOURCE_DIGEST = "a" * 40
WORKFLOW = "owner/repo/.github/workflows/evaluation-publication-provenance.yml"
AUTHORIZER = "release-reviewer"


def _json(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _assets(tmp_path: Path) -> tuple[Path, Path, Path, Path, Path, str]:
    publication = _json(
        tmp_path / f"autofix-evaluation-{RELEASE}.json",
        {"schema": "autofix-evaluation-publication", "version": 2, "release": RELEASE},
    )
    publication_sha = hashlib.sha256(publication.read_bytes()).hexdigest()
    provenance = _json(
        tmp_path / "provenance.json",
        {
            "schema": "autofix-evaluation-provenance-verification",
            "version": 1,
            "verified": True,
            "artifact_sha256": publication_sha,
            "release": RELEASE,
            "repository": REPOSITORY,
            "source_digest": SOURCE_DIGEST,
            "source_ref": f"refs/tags/{TAG}",
            "signer_workflow": WORKFLOW,
        },
    )
    provenance_sha = hashlib.sha256(provenance.read_bytes()).hexdigest()
    binding = _json(
        tmp_path / "binding.json",
        {
            "schema": "autofix-evaluation-release-binding",
            "version": 1,
            "verified": True,
            "publication_sha256": publication_sha,
            "release_asset_sha256": publication_sha,
            "release": RELEASE,
            "repository": REPOSITORY,
            "tag": TAG,
            "source_ref": f"refs/tags/{TAG}",
            "source_digest": SOURCE_DIGEST,
            "signer_workflow": WORKFLOW,
            "asset_name": publication.name,
            "provenance_receipt_sha256": provenance_sha,
        },
    )
    index = create_evaluation_release_index(
        publication,
        provenance,
        binding,
        tmp_path / f"autofix-evaluation-{RELEASE}.index.json",
    )
    index_sha = hashlib.sha256(index.read_bytes()).hexdigest()
    key = Ed25519PrivateKey.generate()
    private_key = tmp_path / "private.pem"
    public_key = tmp_path / "public.pem"
    private_key.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    public_key.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    signature = sign_evaluation_release_index(
        index,
        private_key,
        tmp_path / f"autofix-evaluation-{RELEASE}.index.sig.json",
        signer=AUTHORIZER,
        expected_index_sha256=index_sha,
    )
    metadata = _json(
        tmp_path / "release.json",
        {
            "tagName": TAG,
            "isDraft": True,
            "isImmutable": False,
            "assets": [
                {"name": publication.name, "size": publication.stat().st_size},
                {"name": index.name, "size": index.stat().st_size},
                {"name": signature.name, "size": signature.stat().st_size},
            ],
        },
    )
    return publication, index, signature, metadata, public_key, index_sha


def _verify(tmp_path: Path, **overrides: object) -> Path:
    publication, index, signature, metadata, public_key, index_sha = _assets(tmp_path)
    values = {
        "repository": REPOSITORY,
        "tag": TAG,
        "expected_source_digest": SOURCE_DIGEST,
        "expected_signer_workflow": WORKFLOW,
        "expected_index_sha256": index_sha,
        "expected_authorizer": AUTHORIZER,
    }
    values.update(overrides)
    return verify_evaluation_release_publish_gate(
        publication,
        index,
        signature,
        metadata,
        public_key,
        tmp_path / "gate.json",
        **values,  # type: ignore[arg-type]
    )


def test_publish_gate_verifies_exact_signed_draft_asset_set(tmp_path: Path) -> None:
    receipt = _verify(tmp_path)
    payload = json.loads(receipt.read_text(encoding="utf-8"))
    assert payload["verified"] is True
    assert payload["release_state"]["is_draft"] is True
    assert [asset["role"] for asset in payload["assets"]] == [
        "publication", "index", "signature"
    ]
    assert payload["authorization"]["signer"] == AUTHORIZER
    assert str(tmp_path) not in receipt.read_text(encoding="utf-8")


def test_publish_gate_rejects_unexpected_release_asset(tmp_path: Path) -> None:
    publication, index, signature, metadata, public_key, index_sha = _assets(tmp_path)
    payload = json.loads(metadata.read_text(encoding="utf-8"))
    payload["assets"].append({"name": "extra.zip", "size": 12})
    _json(metadata, payload)
    with pytest.raises(EvaluationPublishGateError, match="not exactly"):
        verify_evaluation_release_publish_gate(
            publication, index, signature, metadata, public_key, tmp_path / "gate.json",
            repository=REPOSITORY, tag=TAG, expected_source_digest=SOURCE_DIGEST,
            expected_signer_workflow=WORKFLOW, expected_index_sha256=index_sha,
            expected_authorizer=AUTHORIZER,
        )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("repository", "other/repo", "trusted release policy"),
        ("expected_source_digest", "b" * 40, "trusted release policy"),
        ("expected_authorizer", "other-reviewer", "authorizer"),
        ("expected_index_sha256", "0" * 64, "reviewed SHA-256"),
    ],
)
def test_publish_gate_rejects_trusted_policy_drift(
    tmp_path: Path, field: str, value: str, message: str
) -> None:
    with pytest.raises(EvaluationPublishGateError, match=message):
        _verify(tmp_path, **{field: value})


def test_publish_gate_rejects_non_draft_or_size_drift(tmp_path: Path) -> None:
    publication, index, signature, metadata, public_key, index_sha = _assets(tmp_path)
    payload = json.loads(metadata.read_text(encoding="utf-8"))
    payload["isDraft"] = False
    _json(metadata, payload)
    with pytest.raises(EvaluationPublishGateError, match="mutable Draft"):
        verify_evaluation_release_publish_gate(
            publication, index, signature, metadata, public_key, tmp_path / "gate.json",
            repository=REPOSITORY, tag=TAG, expected_source_digest=SOURCE_DIGEST,
            expected_signer_workflow=WORKFLOW, expected_index_sha256=index_sha,
            expected_authorizer=AUTHORIZER,
        )


def test_publish_gate_rejects_publication_byte_drift(tmp_path: Path) -> None:
    publication, index, signature, metadata, public_key, index_sha = _assets(tmp_path)
    publication.write_bytes(publication.read_bytes() + b" ")
    payload = json.loads(metadata.read_text(encoding="utf-8"))
    payload["assets"][0]["size"] = publication.stat().st_size
    _json(metadata, payload)
    with pytest.raises(EvaluationPublishGateError, match="signed index"):
        verify_evaluation_release_publish_gate(
            publication, index, signature, metadata, public_key, tmp_path / "gate.json",
            repository=REPOSITORY, tag=TAG, expected_source_digest=SOURCE_DIGEST,
            expected_signer_workflow=WORKFLOW, expected_index_sha256=index_sha,
            expected_authorizer=AUTHORIZER,
        )
