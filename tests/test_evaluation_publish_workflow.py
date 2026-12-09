from __future__ import annotations

import re
from pathlib import Path

import yaml


WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github"
    / "workflows"
    / "evaluation-publish-release.yml"
)


def _workflow() -> tuple[str, dict[str, object]]:
    text = WORKFLOW.read_text(encoding="utf-8")
    data = yaml.load(text, Loader=yaml.BaseLoader)
    assert isinstance(data, dict)
    return text, data


def test_publish_workflow_is_manual_tag_bound_and_globally_unprivileged() -> None:
    text, workflow = _workflow()
    trigger = workflow["on"]
    assert isinstance(trigger, dict)
    assert set(trigger) == {"workflow_dispatch"}
    inputs = trigger["workflow_dispatch"]["inputs"]
    assert set(inputs) == {
        "evaluation_release", "expected_index_sha256", "expected_authorizer"
    }
    assert workflow["permissions"] == {}
    assert "This workflow must be dispatched from a Git tag" in text


def test_publish_job_has_only_release_write_authority() -> None:
    _, workflow = _workflow()
    jobs = workflow["jobs"]
    assert set(jobs) == {"publish"}
    publish = jobs["publish"]
    assert publish["environment"] == "evaluation-publication-publish"
    assert publish["permissions"] == {"contents": "write"}
    assert "id-token" not in publish["permissions"]
    assert "attestations" not in publish["permissions"]


def test_publish_workflow_pins_actions_and_verifies_exact_assets() -> None:
    text, _ = _workflow()
    actions = re.findall(r"^\s*uses:\s*([^\s#]+)", text, flags=re.MULTILINE)
    assert actions
    assert all(re.fullmatch(r"[^@]+@[0-9a-f]{40}", action) for action in actions)
    required = (
        "EVALUATION_RELEASE_INDEX_PUBLIC_KEY_PEM",
        "autofix-evaluation-${EVALUATION_RELEASE}.json",
        "autofix-evaluation-${EVALUATION_RELEASE}.index.json",
        "autofix-evaluation-${EVALUATION_RELEASE}.index.sig.json",
        "--json tagName,isDraft,isImmutable,assets",
        "autofix evaluation-verify-publish-gate",
        '--expected-index-sha256 "$EXPECTED_INDEX_SHA256"',
        '--expected-authorizer "$EXPECTED_AUTHORIZER"',
        '--source-digest "$GITHUB_SHA"',
        "Release left draft state after verification; refusing publication",
        'gh release edit "$GITHUB_REF_NAME"',
        "--draft=false --latest=false",
        "Release asset inventory changed during publication",
        "Upload publish gate audit evidence",
        "publish-gate.json",
        "release-state-before.json",
        "release-state-after.json",
    )
    for fragment in required:
        assert fragment in text
    assert "--clobber" not in text
    assert "gh release create" not in text
