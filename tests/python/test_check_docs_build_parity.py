"""Tests for scripts/check_docs_build_parity.py.

python-docs-build.yml is a build-only copy of the build job in python-docs.yml
(it exists so callers that grant only `contents: read` do not hit a startup
failure on the deploy job's `pages: write` / `id-token: write` request). The
parity guard fails when the two copies drift. Covered here:

1. The committed pair passes
2. Comment-only and key-order differences pass (parsed comparison)
3. A mutated build step fails, in either file
4. Changed job permissions, runs-on, timeout, env, or outputs fail
5. Build-relevant input drift fails (default, type, description, missing,
   extra); deploy-to-pages is ignored on the python-docs.yml side and
   rejected on the python-docs-build.yml side
6. Structural contract of the build-only file: top-level `permissions: {}`,
   exactly one job requesting exactly `contents: read` (even when both
   copies are widened in lockstep), no job-level `uses:`, only the
   workflow_call trigger, and a `state` workflow_call output wired to the job
7. Unreadable or malformed inputs exit 2, including a non-mapping
   workflow_call, inputs block, or input definition
8. Workflow-level keys (env, defaults, concurrency) drift on either side
9. Type-strict comparison: bool vs int and int vs float count as drift, and
   YAML 1.1 booleans (on, yes, off) load as strings, as GitHub reads them
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import check_docs_build_parity as parity

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_YML = REPO_ROOT / ".github" / "workflows" / "python-docs.yml"
BUILD_YML = REPO_ROOT / ".github" / "workflows" / "python-docs-build.yml"


def copy_with(
    tmp_path: Path, source: Path, old: str = "", new: str = "", count: int = 1
) -> Path:
    """Copy a workflow into tmp_path, optionally replacing one text fragment.

    The replacement must hit, otherwise the test would silently exercise the
    unmodified file and pass for the wrong reason.
    """
    text = source.read_text(encoding="utf-8")
    if old:
        assert old in text, f"fixture fragment not found in {source.name}: {old!r}"
        text = text.replace(old, new, count)
    dest = tmp_path / source.name
    dest.write_text(text, encoding="utf-8")
    return dest


def run(docs: Path, build: Path) -> int:
    """Invoke the guard's CLI entry point on an explicit file pair."""
    return parity.main(["--docs", str(docs), "--build", str(build)])


# ---------------------------------------------------------------------------
# 1-2. Passing cases
# ---------------------------------------------------------------------------


def test_committed_pair_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(DOCS_YML, BUILD_YML) == 0
    assert "OK" in capsys.readouterr().out


def test_default_paths_point_at_committed_pair() -> None:
    assert parity.main([]) == 0


def test_comment_only_difference_passes(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "      - name: Build MkDocs site\n",
        "      # A comment the parsed comparison must ignore.\n"
        "      - name: Build MkDocs site\n",
    )
    assert run(DOCS_YML, build) == 0


def test_step_key_order_difference_passes(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "      - name: Build MkDocs site\n"
        "        if: steps.detect.outputs.state == 'uv-locked'"
        " || steps.detect.outputs.state == 'uv-no-lock'\n",
        "      - if: steps.detect.outputs.state == 'uv-locked'"
        " || steps.detect.outputs.state == 'uv-no-lock'\n"
        "        name: Build MkDocs site\n",
    )
    assert run(DOCS_YML, build) == 0


# ---------------------------------------------------------------------------
# 3. Step drift
# ---------------------------------------------------------------------------


def test_mutated_step_in_build_file_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = copy_with(
        tmp_path, BUILD_YML, "mkdocs build --strict --verbose", "mkdocs build --verbose"
    )
    assert run(DOCS_YML, build) == 1
    out = capsys.readouterr().out
    assert "DRIFT" in out
    assert "steps[" in out
    assert "Build MkDocs site" in out


def test_mutated_step_in_docs_file_fails(tmp_path: Path) -> None:
    """python-docs.yml is the source of truth; drift on its side also fails."""
    docs = copy_with(tmp_path, DOCS_YML, "retention-days: 7", "retention-days: 30")
    assert run(docs, BUILD_YML) == 1


def test_changed_action_pin_fails(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9",
        "actions/upload-artifact@0000000000000000000000000000000000000000",
    )
    assert run(DOCS_YML, build) == 1


def test_removed_step_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "      - name: Harden Runner\n"
        "        uses: step-security/harden-runner@"
        "dc2769abcc0fcfbadfc1df54081c1608579ef6b2  # v2.22.2\n"
        "        with:\n"
        "          egress-policy: audit\n\n",
        "",
    )
    assert run(DOCS_YML, build) == 1
    assert "step count" in capsys.readouterr().out


def test_renamed_artifact_fails(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path, BUILD_YML, "name: documentation-site", "name: docs-site"
    )
    assert run(DOCS_YML, build) == 1


# ---------------------------------------------------------------------------
# 4. Job-level drift
# ---------------------------------------------------------------------------


def test_widened_permissions_fail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "    permissions:\n      contents: read\n",
        "    permissions:\n      contents: read\n      pages: write\n",
    )
    assert run(DOCS_YML, build) == 1
    assert "permissions" in capsys.readouterr().out


def test_changed_runs_on_fails(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path, BUILD_YML, "runs-on: ubuntu-latest", "runs-on: ubuntu-24.04"
    )
    assert run(DOCS_YML, build) == 1


def test_changed_timeout_fails(tmp_path: Path) -> None:
    build = copy_with(tmp_path, BUILD_YML, "timeout-minutes: 15", "timeout-minutes: 30")
    assert run(DOCS_YML, build) == 1


def test_changed_job_env_fails(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "NO_BUILD_FLAG: ${{ inputs.no-build && '--no-build' || '' }}",
        "NO_BUILD_FLAG: ''",
    )
    assert run(DOCS_YML, build) == 1


def test_changed_job_outputs_fail(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "      state: ${{ steps.detect.outputs.state }}",
        "      state: ${{ steps.other.outputs.state }}",
    )
    assert run(DOCS_YML, build) == 1


# ---------------------------------------------------------------------------
# 5. Input drift
# ---------------------------------------------------------------------------


def test_changed_input_default_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "        required: false\n        default: 80\n",
        "        required: false\n        default: 70\n",
    )
    assert run(DOCS_YML, build) == 1
    assert "docstring-threshold" in capsys.readouterr().out


def test_changed_input_type_fails(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "        type: number\n",
        "        type: string\n",
    )
    assert run(DOCS_YML, build) == 1


def test_changed_input_description_fails(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "description: 'Documentation source directory'",
        "description: 'Docs dir'",
    )
    assert run(DOCS_YML, build) == 1


def test_input_missing_from_build_file_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    docs = copy_with(
        tmp_path,
        DOCS_YML,
        "      no-build:\n",
        "      new-input:\n"
        "        description: 'Added to python-docs.yml only'\n"
        "        type: string\n"
        "        required: false\n"
        "        default: ''\n"
        "      no-build:\n",
    )
    assert run(docs, BUILD_YML) == 1
    assert "new-input" in capsys.readouterr().out


def test_deploy_to_pages_in_build_file_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "      no-build:\n",
        "      deploy-to-pages:\n"
        "        description: 'Deploy to GitHub Pages (main branch only)'\n"
        "        type: boolean\n"
        "        required: false\n"
        "        default: false\n"
        "      no-build:\n",
    )
    assert run(DOCS_YML, build) == 1
    assert "deploy-to-pages" in capsys.readouterr().out


def test_deploy_to_pages_change_in_docs_file_is_ignored(tmp_path: Path) -> None:
    docs = copy_with(
        tmp_path,
        DOCS_YML,
        "description: 'Deploy to GitHub Pages (main branch only)'",
        "description: 'Deploy the site to GitHub Pages'",
    )
    assert run(docs, BUILD_YML) == 0


# ---------------------------------------------------------------------------
# 6. Structural contract of the build-only file
# ---------------------------------------------------------------------------


def test_extra_job_in_build_file_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = BUILD_YML.read_text(encoding="utf-8")
    dest = tmp_path / BUILD_YML.name
    dest.write_text(
        text + "\n  deploy:\n"
        "    runs-on: ubuntu-latest\n"
        "    permissions:\n"
        "      pages: write\n"
        "    steps:\n"
        "      - run: echo deploy\n",
        encoding="utf-8",
    )
    assert run(DOCS_YML, dest) == 1
    assert "exactly one job" in capsys.readouterr().out


def test_non_empty_top_level_permissions_fail(tmp_path: Path) -> None:
    build = copy_with(
        tmp_path, BUILD_YML, "\npermissions: {}\n", "\npermissions:\n  contents: read\n"
    )
    assert run(DOCS_YML, build) == 1


def test_missing_state_output_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "        value: ${{ jobs.build.outputs.state }}",
        "        value: ${{ jobs.build.outputs.other }}",
    )
    assert run(DOCS_YML, build) == 1
    assert "workflow_call output" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 7. Unreadable input
# ---------------------------------------------------------------------------


def test_missing_file_exits_2(tmp_path: Path) -> None:
    assert run(DOCS_YML, tmp_path / "absent.yml") == 2


def test_malformed_yaml_exits_2(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yml"
    bad.write_text("jobs: [unclosed\n", encoding="utf-8")
    assert run(DOCS_YML, bad) == 2


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(b'x: "\x07"\n', id="control-character"),
        pytest.param(b"x: \xff\xfe\n", id="invalid-utf-8"),
    ],
)
def test_unreadable_text_exits_2(
    tmp_path: Path, payload: bytes, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.yml"
    bad.write_bytes(b"on:\n  workflow_call:\njobs:\n  build: {}\n" + payload)
    assert run(bad, BUILD_YML) == 2
    assert "::error::" in capsys.readouterr().out


def test_missing_build_job_exits_2(tmp_path: Path) -> None:
    bad = tmp_path / "nobuild.yml"
    bad.write_text("on:\n  workflow_call: {}\njobs:\n  other: {}\n", encoding="utf-8")
    assert run(DOCS_YML, bad) == 2


@pytest.mark.parametrize(
    "call_body",
    [
        "  workflow_call: invalid\n",
        "  workflow_call:\n    inputs: invalid\n",
        "  workflow_call:\n    inputs: []\n",
        "  workflow_call:\n    inputs: [python-version]\n",
        "  workflow_call:\n    inputs:\n      python-version: invalid\n",
    ],
    ids=["call-string", "inputs-string", "inputs-empty-list", "inputs-list", "def"],
)
@pytest.mark.parametrize("side", ["build", "docs"])
def test_non_mapping_workflow_call_shape_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], call_body: str, side: str
) -> None:
    """A wrongly shaped workflow_call is unreadable input (2), not a crash."""
    bad = tmp_path / "shape.yml"
    bad.write_text(f"on:\n{call_body}jobs:\n  build: {{}}\n", encoding="utf-8")
    docs, build = (DOCS_YML, bad) if side == "build" else (bad, BUILD_YML)
    assert run(docs, build) == 2
    assert "::error::" in capsys.readouterr().out


@pytest.mark.parametrize(
    "call_body",
    ["  workflow_call:\n", "  workflow_call:\n    inputs:\n"],
    ids=["no-inputs-key", "null-inputs"],
)
def test_absent_inputs_stay_valid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], call_body: str
) -> None:
    """Absent or null `inputs:` is valid: the pair is compared, not rejected."""
    bare = tmp_path / "bare.yml"
    bare.write_text(f"on:\n{call_body}jobs:\n  build: {{}}\n", encoding="utf-8")
    # Exit 1 from the build-only contract (no permissions: {}, no state
    # output), never exit 2 from an input-shape error.
    assert run(bare, bare) == 1
    assert "not a mapping" not in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 6 (cont). Absolute build-only contract, independent of parity
# ---------------------------------------------------------------------------

JOB_PERMS = "    permissions:\n      contents: read\n    # Expose"
WIDE_PERMS = (
    "    permissions:\n      contents: read\n      id-token: write\n    # Expose"
)


def test_permissions_widened_in_lockstep_fail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Parity alone would pass; the absolute contents: read rule must not."""
    docs = copy_with(tmp_path, DOCS_YML, JOB_PERMS, WIDE_PERMS)
    build = copy_with(tmp_path, BUILD_YML, JOB_PERMS, WIDE_PERMS)
    assert run(docs, build) == 1
    out = capsys.readouterr().out
    assert "exactly {contents: read}" in out
    assert "jobs.build.permissions differs" not in out


def test_job_level_uses_in_lockstep_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fragment = "    timeout-minutes: 15\n    env:\n"
    nested = (
        "    timeout-minutes: 15\n    uses: ./.github/workflows/other.yml\n    env:\n"
    )
    docs = copy_with(tmp_path, DOCS_YML, fragment, nested)
    build = copy_with(tmp_path, BUILD_YML, fragment, nested)
    assert run(docs, build) == 1
    assert "must not call a reusable workflow" in capsys.readouterr().out


def test_extra_trigger_in_build_file_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build = copy_with(
        tmp_path,
        BUILD_YML,
        "on:\n  workflow_call:\n",
        "on:\n  push:\n  workflow_call:\n",
    )
    assert run(DOCS_YML, build) == 1
    assert "only by workflow_call" in capsys.readouterr().out


def test_secret_declared_on_one_side_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    docs = copy_with(
        tmp_path,
        DOCS_YML,
        "\npermissions: {}\n",
        "    secrets:\n      DOCS_TOKEN:\n        required: false\n\npermissions: {}\n",
    )
    assert run(docs, BUILD_YML) == 1
    assert "secrets differ" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 8. Workflow-level keys
# ---------------------------------------------------------------------------

TOP_LEVEL_ADDITIONS = {
    "env": 'env:\n  UV_NO_SYNC: "1"\n',
    "defaults": "defaults:\n  run:\n    working-directory: elsewhere\n",
    "concurrency": "concurrency:\n  group: docs\n  cancel-in-progress: true\n",
}


@pytest.mark.parametrize("key", sorted(TOP_LEVEL_ADDITIONS))
@pytest.mark.parametrize("side", ["build", "docs"])
def test_top_level_key_on_one_side_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], key: str, side: str
) -> None:
    addition = TOP_LEVEL_ADDITIONS[key]
    source = BUILD_YML if side == "build" else DOCS_YML
    mutated = copy_with(
        tmp_path, source, "\npermissions: {}\n", f"\npermissions: {{}}\n{addition}"
    )
    docs, build = (DOCS_YML, mutated) if side == "build" else (mutated, BUILD_YML)
    assert run(docs, build) == 1
    assert f"top-level {key} differs" in capsys.readouterr().out


def test_same_top_level_env_on_both_sides_passes(tmp_path: Path) -> None:
    addition = TOP_LEVEL_ADDITIONS["env"]
    docs = copy_with(
        tmp_path, DOCS_YML, "\npermissions: {}\n", f"\npermissions: {{}}\n{addition}"
    )
    build = copy_with(
        tmp_path, BUILD_YML, "\npermissions: {}\n", f"\npermissions: {{}}\n{addition}"
    )
    assert run(docs, build) == 0


# ---------------------------------------------------------------------------
# 9. Type-strict scalar comparison
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("enable-cache: true", "enable-cache: 1"),
        ("fetch-depth: 0  #", "fetch-depth: false  #"),
        ("retention-days: 7", "retention-days: 7.0"),
        # YAML 1.1 booleans: PyYAML's default loader reads these as True/False,
        # but GitHub Actions reads them as the strings "on", "yes", "off".
        ("enable-cache: true", "enable-cache: on"),
        ("enable-cache: true", "enable-cache: yes"),
        ("enable-cache: true", "enable-cache: ON"),
        ("fetch-depth: 0  #", "fetch-depth: off  #"),
    ],
)
def test_scalar_type_change_fails(tmp_path: Path, old: str, new: str) -> None:
    build = copy_with(tmp_path, BUILD_YML, old, new)
    assert run(DOCS_YML, build) == 1


def test_yaml_1_2_bool_spelling_change_passes(tmp_path: Path) -> None:
    """`True` and `true` are the same YAML 1.2 core boolean for GitHub too."""
    build = copy_with(tmp_path, BUILD_YML, "enable-cache: true", "enable-cache: True")
    assert run(DOCS_YML, build) == 0


def test_loader_uses_yaml_1_2_booleans(tmp_path: Path) -> None:
    path = tmp_path / "bools.yml"
    path.write_text(
        "on:\n  workflow_call:\na: on\nb: yes\nc: NO\nd: Off\ne: true\nf: FALSE\n",
        encoding="utf-8",
    )
    doc = parity.load_workflow(path)
    assert doc["a"] == "on"
    assert doc["b"] == "yes"
    assert doc["c"] == "NO"
    assert doc["d"] == "Off"
    assert doc["e"] is True
    assert doc["f"] is False
    # The trigger key stays the string "on", as GitHub reads it.
    assert "on" in doc
    assert True not in doc


def test_triggers_of_accepts_either_on_spelling() -> None:
    call: dict[str, Any] = {"workflow_call": None}
    yaml_1_1_doc: dict[Any, Any] = {True: call}
    assert parity.triggers_of({"on": call}) == call
    assert parity.triggers_of(yaml_1_1_doc) == call


def test_typed_distinguishes_bool_int_float() -> None:
    assert not parity.same(True, 1)
    assert not parity.same(7, 7.0)
    assert not parity.same({"a": [False]}, {"a": [0]})
    assert parity.same({"a": [1, "x"]}, {"a": [1, "x"]})
