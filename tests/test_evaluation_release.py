from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from autofix.cli import app
from autofix.evaluation_release import (
    EvaluationReleaseError,
    bind_evaluation_release_asset,
)


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "zhanghl-learner/docker-ollama-autofix"
TAG = "2026.11-qwen25"
SOURCE_DIGEST = "a" * 40
WORKFLOW = f"{REPOSITORY}/.github/workflows/evaluation-publication-provenance.yml"
ASSET_NAME = f"autofix-evaluation-{TAG}.json"
runner = CliRunner()


def _evidence(tmp_path: Path) -> tuple[Path, Path, Path]:
    publication = tmp_path / f"{TAG}.json"
    payload = {
        "schema": "autofix-evaluation-publication",
        "version": 2,
        "release": TAG,
    }
    raw = json.dumps(payload, indent=2).encode("utf-8") + b"\n"
    publication.write_bytes(raw)
    asset = tmp_path / ASSET_NAME
    asset.write_bytes(raw)
    receipt = tmp_path / "provenance.json"
    receipt.write_text(
        json.dumps(
            {
                "schema": "autofix-evaluation-provenance-verification",
                "version": 1,
                "verified": True,
                "provider": "github",
                "artifact_type": "evaluation-publication",
                "artifact_sha256": hashlib.sha256(raw).hexdigest(),
                "publication_version": 2,
                "release": TAG,
                "repository": REPOSITORY,
                "signer_workflow": WORKFLOW,
                "source_digest": SOURCE_DIGEST,
                "source_ref": f"refs/tags/{TAG}",
                "oidc_issuer": "https://token.actions.githubusercontent.com",
                "predicate_type": "https://slsa.dev/provenance/v1",
                "deny_self_hosted_runners": True,
                "verification_mode": "online-api",
                "bundle_sha256": None,
                "trusted_root_sha256": None,
                "attestation_count": 1,
                "verifier": {
                    "name": "gh",
                    "version": "gh version 2.82.1",
                    "output_sha256": "b" * 64,
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return publication, asset, receipt


def _bind(tmp_path: Path, **overrides: object) -> Path:
    publication, asset, receipt = _evidence(tmp_path)
    values: dict[str, object] = {
        "repository": REPOSITORY,
        "tag": TAG,
        "asset_name": ASSET_NAME,
        "expected_source_digest": SOURCE_DIGEST,
        "expected_signer_workflow": WORKFLOW,
    }
    values.update(overrides)
    return bind_evaluation_release_asset(
        publication,
        asset,
        receipt,
        tmp_path / "binding.json",
        **values,  # type: ignore[arg-type]
    )


def test_release_binding_matches_downloaded_bytes_and_provenance(tmp_path: Path) -> None:
    destination = _bind(tmp_path)
    binding = json.loads(destination.read_text(encoding="utf-8"))
    schema = json.loads(
        (ROOT / "schemas" / "autofix-evaluation-release-binding-v1.schema.json").read_text(
            encoding="utf-8"
        )
    )
    assert set(binding) == set(schema["required"])
    assert binding["publication_sha256"] == binding["release_asset_sha256"]
    assert binding["source_ref"] == f"refs/tags/{TAG}"
    assert binding["asset_name"] == ASSET_NAME


def test_release_binding_rejects_downloaded_asset_drift(tmp_path: Path) -> None:
    publication, asset, receipt = _evidence(tmp_path)
    asset.write_bytes(asset.read_bytes() + b" ")
    with pytest.raises(EvaluationReleaseError, match="bytes do not match"):
        bind_evaluation_release_asset(
            publication,
            asset,
            receipt,
            tmp_path / "binding.json",
            repository=REPOSITORY,
            tag=TAG,
            asset_name=ASSET_NAME,
            expected_source_digest=SOURCE_DIGEST,
            expected_signer_workflow=WORKFLOW,
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("repository", "attacker/repository"),
        ("source_digest", "f" * 40),
        ("source_ref", "refs/tags/other"),
        ("signer_workflow", "attacker/repository/.github/workflows/release.yml"),
        ("verified", False),
    ],
)
def test_release_binding_rejects_provenance_identity_drift(
    tmp_path: Path, field: str, value: object
) -> None:
    publication, asset, receipt = _evidence(tmp_path)
    payload = json.loads(receipt.read_text(encoding="utf-8"))
    payload[field] = value
    receipt.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(EvaluationReleaseError, match="does not match"):
        bind_evaluation_release_asset(
            publication,
            asset,
            receipt,
            tmp_path / "binding.json",
            repository=REPOSITORY,
            tag=TAG,
            asset_name=ASSET_NAME,
            expected_source_digest=SOURCE_DIGEST,
            expected_signer_workflow=WORKFLOW,
        )


def test_release_binding_rejects_noncanonical_asset_name(tmp_path: Path) -> None:
    with pytest.raises(EvaluationReleaseError, match="must be exactly"):
        _bind(tmp_path, asset_name="publication.json")


def test_release_binding_refuses_to_overwrite_receipt(tmp_path: Path) -> None:
    _bind(tmp_path)
    publication, asset, receipt = _evidence(tmp_path)
    with pytest.raises(EvaluationReleaseError, match="already exists"):
        bind_evaluation_release_asset(
            publication,
            asset,
            receipt,
            tmp_path / "binding.json",
            repository=REPOSITORY,
            tag=TAG,
            asset_name=ASSET_NAME,
            expected_source_digest=SOURCE_DIGEST,
            expected_signer_workflow=WORKFLOW,
        )


def test_release_binding_cli_success(tmp_path: Path) -> None:
    publication, asset, receipt = _evidence(tmp_path)
    output = tmp_path / "binding.json"
    result = runner.invoke(
        app,
        [
            "evaluation-bind-release",
            str(publication),
            str(asset),
            str(receipt),
            "--repo", REPOSITORY,
            "--tag", TAG,
            "--asset-name", ASSET_NAME,
            "--source-digest", SOURCE_DIGEST,
            "--signer-workflow", WORKFLOW,
            "--output", str(output),
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert output.is_file()
