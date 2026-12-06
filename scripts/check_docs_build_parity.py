"""Parity guard: python-docs-build.yml must mirror python-docs.yml's build job.

python-docs-build.yml exists because GitHub validates every called job's
`permissions:` request against the caller's grant at workflow startup, before
any `if:` is evaluated. python-docs.yml's deploy job requests `pages: write`
and `id-token: write`, so a build-only caller granting only `contents: read`
gets a zero-job startup failure even with `deploy-to-pages: false`. The
build-only file carries just the build job, which means the build logic now
lives in two places. This guard keeps the copies identical.

Checks (all on the parsed YAML, so comments, quote style, flow vs block
style, anchors, and key order do not matter):

1. `jobs.build` is identical in both files: name, runs-on, timeout-minutes,
   env, permissions, outputs, and every step.
2. The workflow_call inputs match (name, type, default, description,
   required), ignoring `deploy-to-pages` on the python-docs.yml side. The
   build-only file must not declare `deploy-to-pages` at all. Declared
   workflow_call secrets must match too.
3. Workflow-level keys that change how the build job runs (`env`,
   `defaults`, `concurrency`, `permissions`, and any other top-level key
   except `name`, `on`, and `jobs`) are identical in both files.
4. The build-only file keeps its own contract, independent of
   python-docs.yml: only the workflow_call trigger, top-level
   `permissions: {}`, exactly one job (`build`) that requests exactly
   `contents: read` and is not itself a reusable-workflow call (`uses:`), and
   a workflow_call output `state` wired to `jobs.build.outputs.state`. The
   absolute permission check matters: widening both copies in lockstep would
   pass the parity checks but put every `contents: read` caller back into
   the startup failure this file exists to avoid.

Comparison is strict on scalar types and string contents. `true` vs `1`,
`7` vs `7.0`, and `15` vs `"15"` all count as drift (GitHub stringifies
action inputs, so these can change behaviour). Files are parsed with YAML 1.2
core booleans, as GitHub's parser reads them: only true/false (any of the
three cases YAML allows) are booleans, so `true` vs `on`, `yes`, or `off`
also counts as drift (PyYAML's default YAML 1.1 rules would read those as
booleans and hide it). So does any whitespace
change inside a `${{ }}` expression or a `run:` script, or turning a
single-line `run:` into a block scalar. Apply formatting edits to both files.

Known limit: only booleans are switched to YAML 1.2. PyYAML still reads
other YAML 1.1 numeric forms (octal `010`, `1_000`, sexagesimal `1:30`,
`0b11`), so a number re-spelled that way in one copy can compare equal to a
value GitHub reads differently. Neither file uses such forms today.

Usage:
    check_docs_build_parity.py [--docs PATH] [--build PATH]

Exit codes: 0 parity holds, 1 drift found, 2 a file is unreadable or lacks the
structure needed to compare (missing or malformed workflow_call or inputs,
or no build job).
"""

from __future__ import annotations

import argparse
import functools
import re
import sys
from pathlib import Path
from typing import Any, cast

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - exercised only without PyYAML
    # Recorded, not raised: main() reports the missing dependency with exit 2
    # instead of turning it into a collection error for importers.
    yaml = None  # type: ignore[assignment]

# Structural aliases for parsed YAML, used as cast() targets.
type JsonMap = dict[str, Any]
type JsonList = list[Any]

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOCS = REPO_ROOT / ".github" / "workflows" / "python-docs.yml"
DEFAULT_BUILD = REPO_ROOT / ".github" / "workflows" / "python-docs-build.yml"

BUILD_JOB = "build"
DEPLOY_ONLY_INPUTS = frozenset({"deploy-to-pages"})
STATE_OUTPUT = "state"
STATE_OUTPUT_VALUE = "${{ jobs.build.outputs.state }}"
BUILD_ONLY_JOB_PERMISSIONS: JsonMap = {"contents": "read"}
# Top-level keys that never affect the build job's behaviour. `on` is compared
# through workflow_call (inputs, secrets) and the build-only trigger rule. The
# YAML 1.2 loader keeps a bare `on` key as the string "on"; boolean True (the
# YAML 1.1 reading) is listed too so a loader change cannot leak it in here.
TOP_LEVEL_EXEMPT: frozenset[Any] = frozenset({"name", "on", True, "jobs"})

YAML_BOOL_TAG = "tag:yaml.org,2002:bool"
# YAML 1.2 core schema booleans, the only ones GitHub Actions recognises.
YAML_1_2_BOOL = re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$")


@functools.cache
def _github_yaml_loader() -> type[Any]:
    """Build a SafeLoader subclass whose booleans follow YAML 1.2 core.

    PyYAML resolves YAML 1.1 booleans, so `on`, `off`, `yes`, and `no`
    (lower, Title, or UPPER case) load as True/False. GitHub Actions treats
    them as strings, so `enable-cache: on` and `enable-cache: true` behave
    differently there while comparing equal under the default loader. The
    resolver table is copied onto the subclass; yaml.SafeLoader is left
    untouched for every other importer.

    Raises:
        ParityInputError: If PyYAML is not installed.
    """
    if yaml is None:
        raise ParityInputError("PyYAML is not installed")

    class GitHubYamlLoader(yaml.SafeLoader):
        """SafeLoader with YAML 1.2 core boolean resolution."""

    resolvers: dict[Any, list[tuple[str, re.Pattern[str]]]] = {}
    for first, entries in yaml.SafeLoader.yaml_implicit_resolvers.items():
        kept = [(tag, regexp) for tag, regexp in entries if tag != YAML_BOOL_TAG]
        if kept:
            resolvers[first] = kept
    # What add_implicit_resolver(YAML_BOOL_TAG, YAML_1_2_BOOL, "tTfF") does,
    # applied to the copy so no shared list is touched.
    for first in "tTfF":
        resolvers.setdefault(first, []).append((YAML_BOOL_TAG, YAML_1_2_BOOL))
    GitHubYamlLoader.yaml_implicit_resolvers = resolvers
    return GitHubYamlLoader


class ParityInputError(Exception):
    """A workflow file cannot be read or lacks the structure to compare."""


def typed(value: Any) -> Any:
    """Tag every scalar with its type so `==` stops conflating bool/int/float.

    Python treats True == 1 and 7 == 7.0, but GitHub stringifies action
    inputs, so `enable-cache: true` and `enable-cache: 1` reach the action as
    different strings. Mappings and lists are walked recursively.
    """
    if isinstance(value, dict):
        mapping = cast("dict[Any, Any]", value)
        return {key: typed(item) for key, item in mapping.items()}
    if isinstance(value, list):
        return [typed(item) for item in cast(JsonList, value)]
    return (type(value).__name__, value)


def same(left: Any, right: Any) -> bool:
    """Type-strict structural equality (see `typed`)."""
    return typed(left) == typed(right)


def load_workflow(path: Path) -> dict[str, Any]:
    """Parse a workflow file into a mapping.

    Raises:
        ParityInputError: If the file is missing, unparseable, or not a mapping.
    """
    if yaml is None:
        raise ParityInputError("PyYAML is not installed")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ParityInputError(f"cannot read {path}: {exc}") from exc
    # Equivalent to yaml.load(text, Loader=...): a SafeLoader subclass that
    # differs only in which plain scalars resolve to booleans. Building the
    # loader stays inside the try: its Reader rejects control characters with
    # a YAMLError (ReaderError) before parsing starts.
    loader: Any = None
    try:
        loader = _github_yaml_loader()(text)
        doc = loader.get_single_data()
    except yaml.YAMLError as exc:
        raise ParityInputError(f"cannot parse {path}: {exc}") from exc
    finally:
        if loader is not None:
            loader.dispose()
    if not isinstance(doc, dict):
        raise ParityInputError(f"{path} is not a YAML mapping")
    return cast(JsonMap, doc)


def triggers_of(doc: dict[str, Any]) -> dict[str, Any] | None:
    """Return the `on` mapping, or None when it is absent or not a mapping.

    load_workflow keeps a bare `on` key as the string "on". Boolean True, the
    key a YAML 1.1 loader such as plain yaml.safe_load produces, is still
    accepted so callers passing such a document keep working.
    """
    raw: dict[Any, Any] = doc
    triggers = raw.get("on", raw.get(True))
    if not isinstance(triggers, dict):
        return None
    return cast(JsonMap, triggers)


def workflow_call(doc: dict[str, Any], path: Path) -> dict[str, Any]:
    """Return the `on.workflow_call` mapping (empty mapping if it has no keys)."""
    triggers = triggers_of(doc)
    if triggers is None or "workflow_call" not in triggers:
        raise ParityInputError(f"{path} has no on.workflow_call trigger")
    call = triggers["workflow_call"]
    if call is None:
        return {}
    if not isinstance(call, dict):
        raise ParityInputError(f"{path}: on.workflow_call is not a mapping")
    call_map = cast(JsonMap, call)
    inputs: Any = call_map.get("inputs")
    if inputs is None:
        return call_map
    if not isinstance(inputs, dict):
        raise ParityInputError(f"{path}: on.workflow_call.inputs is not a mapping")
    for name, definition in cast(JsonMap, inputs).items():
        if not isinstance(definition, dict):
            raise ParityInputError(
                f"{path}: on.workflow_call.inputs.{name} is not a mapping"
            )
    return call_map


def jobs_of(doc: dict[str, Any], path: Path) -> dict[str, Any]:
    """Return the `jobs` mapping, requiring a `build` job to be present."""
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or BUILD_JOB not in jobs:
        raise ParityInputError(f"{path} has no jobs.{BUILD_JOB}")
    return cast(JsonMap, jobs)


def _step_label(step: Any, index: int) -> str:
    """Human-readable label for a step in drift messages."""
    if isinstance(step, dict):
        name = cast(JsonMap, step).get("name")
        if name:
            return f"steps[{index}] ({name})"
    return f"steps[{index}]"


def compare_build_jobs(docs_job: Any, build_job: Any) -> list[str]:
    """Compare the two build job mappings key by key and step by step."""
    if not isinstance(docs_job, dict) or not isinstance(build_job, dict):
        return ["jobs.build is not a mapping in one of the files"]
    docs_map = cast(JsonMap, docs_job)
    build_map = cast(JsonMap, build_job)
    problems: list[str] = []
    for key in sorted(set(docs_map) | set(build_map)):
        if key == "steps":
            continue
        if not same(docs_map.get(key), build_map.get(key)):
            problems.append(
                f"jobs.build.{key} differs: python-docs.yml={docs_map.get(key)!r} "
                f"python-docs-build.yml={build_map.get(key)!r}"
            )

    docs_steps: Any = docs_map.get("steps") or []
    build_steps: Any = build_map.get("steps") or []
    if not isinstance(docs_steps, list) or not isinstance(build_steps, list):
        problems.append("jobs.build.steps is not a list in one of the files")
        return problems
    docs_list = cast(JsonList, docs_steps)
    build_list = cast(JsonList, build_steps)
    if len(docs_list) != len(build_list):
        problems.append(
            f"jobs.build step count differs: python-docs.yml={len(docs_list)} "
            f"python-docs-build.yml={len(build_list)}"
        )
    for index, (docs_step, build_step) in enumerate(
        zip(docs_list, build_list, strict=False)
    ):
        if not same(docs_step, build_step):
            problems.append(_step_drift(docs_step, build_step, index))
    return problems


def _step_drift(docs_step: Any, build_step: Any, index: int) -> str:
    """Describe how one step differs, naming the differing keys when possible."""
    label = f"jobs.build.{_step_label(docs_step, index)}"
    if not isinstance(docs_step, dict) or not isinstance(build_step, dict):
        return (
            f"{label} differs: python-docs.yml={docs_step!r} "
            f"python-docs-build.yml={build_step!r}"
        )
    docs_map = cast(JsonMap, docs_step)
    build_map = cast(JsonMap, build_step)
    details = [
        f"{key}: python-docs.yml={docs_map.get(key)!r} "
        f"python-docs-build.yml={build_map.get(key)!r}"
        for key in sorted(set(docs_map) | set(build_map))
        if not same(docs_map.get(key), build_map.get(key))
    ]
    return f"{label} differs; " + "; ".join(details)


def compare_inputs(docs_call: dict[str, Any], build_call: dict[str, Any]) -> list[str]:
    """Compare build-relevant workflow_call inputs."""
    docs_inputs = cast(JsonMap, docs_call.get("inputs") or {})
    build_inputs = cast(JsonMap, build_call.get("inputs") or {})
    problems: list[str] = []
    for name in sorted(DEPLOY_ONLY_INPUTS & set(build_inputs)):
        problems.append(
            f"input {name!r} is deploy-only and must not exist in python-docs-build.yml"
        )
    relevant_docs = {
        k: v for k, v in docs_inputs.items() if k not in DEPLOY_ONLY_INPUTS
    }
    relevant_build = {
        k: v for k, v in build_inputs.items() if k not in DEPLOY_ONLY_INPUTS
    }
    for name in sorted(set(relevant_docs) - set(relevant_build)):
        problems.append(
            f"input {name!r} is in python-docs.yml but not python-docs-build.yml"
        )
    for name in sorted(set(relevant_build) - set(relevant_docs)):
        problems.append(
            f"input {name!r} is in python-docs-build.yml but not python-docs.yml"
        )
    for name in sorted(set(relevant_docs) & set(relevant_build)):
        if not same(relevant_docs[name], relevant_build[name]):
            problems.append(
                f"input {name!r} differs: python-docs.yml={relevant_docs[name]!r} "
                f"python-docs-build.yml={relevant_build[name]!r}"
            )
    docs_secrets = docs_call.get("secrets")
    build_secrets = build_call.get("secrets")
    if not same(docs_secrets, build_secrets):
        problems.append(
            f"workflow_call secrets differ: python-docs.yml={docs_secrets!r} "
            f"python-docs-build.yml={build_secrets!r}"
        )
    return problems


def compare_top_level(docs_doc: dict[str, Any], build_doc: dict[str, Any]) -> list[str]:
    """Compare workflow-level keys that flow into the build job.

    Top-level `env` reaches every step, `defaults.run` changes every `run:`
    step's shell and working directory, and `concurrency` changes whether a
    run is queued or cancelled. Everything except name, on, and jobs must
    therefore match, in both directions.
    """
    raw_docs: dict[Any, Any] = docs_doc
    raw_build: dict[Any, Any] = build_doc
    problems: list[str] = []
    for key in sorted((set(raw_docs) | set(raw_build)) - TOP_LEVEL_EXEMPT, key=str):
        if not same(raw_docs.get(key), raw_build.get(key)):
            problems.append(
                f"top-level {key!s} differs: python-docs.yml={raw_docs.get(key)!r} "
                f"python-docs-build.yml={raw_build.get(key)!r}"
            )
    return problems


def check_build_only_contract(
    build_doc: dict[str, Any], build_jobs: dict[str, Any], build_call: dict[str, Any]
) -> list[str]:
    """Structural rules that make python-docs-build.yml safe for contents: read."""
    problems: list[str] = []
    triggers = triggers_of(build_doc) or {}
    if set(triggers) != {"workflow_call"}:
        problems.append(
            "python-docs-build.yml must be triggered only by workflow_call "
            f"(got {sorted(triggers)})"
        )
    if not same(build_doc.get("permissions"), {}):
        problems.append(
            "python-docs-build.yml top-level permissions must be {} "
            f"(got {build_doc.get('permissions')!r})"
        )
    if set(build_jobs) != {BUILD_JOB}:
        problems.append(
            "python-docs-build.yml must contain exactly one job, 'build' "
            f"(got {sorted(build_jobs)})"
        )
    build_job: Any = build_jobs.get(BUILD_JOB)
    job_map = cast(JsonMap, build_job) if isinstance(build_job, dict) else {}
    if not same(job_map.get("permissions"), BUILD_ONLY_JOB_PERMISSIONS):
        problems.append(
            "python-docs-build.yml jobs.build.permissions must be exactly "
            "{contents: read} (build-only caller contract; a wider request "
            "fails contents: read callers at startup) "
            f"(got {job_map.get('permissions')!r})"
        )
    if "uses" in job_map:
        problems.append(
            "python-docs-build.yml jobs.build must not call a reusable workflow "
            "(`uses:`); the callee's permission requests would join the contract"
        )
    outputs: Any = build_call.get("outputs") or {}
    state = (
        cast(JsonMap, outputs).get(STATE_OUTPUT) if isinstance(outputs, dict) else None
    )
    value = cast(JsonMap, state).get("value") if isinstance(state, dict) else None
    if value != STATE_OUTPUT_VALUE:
        problems.append(
            f"python-docs-build.yml workflow_call output {STATE_OUTPUT!r} must have "
            f"value {STATE_OUTPUT_VALUE!r} (got {value!r})"
        )
    return problems


def find_drift(docs_path: Path, build_path: Path) -> list[str]:
    """Return every parity problem between the two workflow files.

    Raises:
        ParityInputError: If either file cannot be compared at all.
    """
    docs_doc = load_workflow(docs_path)
    build_doc = load_workflow(build_path)
    docs_call = workflow_call(docs_doc, docs_path)
    build_call = workflow_call(build_doc, build_path)
    docs_jobs = jobs_of(docs_doc, docs_path)
    build_jobs = jobs_of(build_doc, build_path)

    problems = compare_build_jobs(docs_jobs[BUILD_JOB], build_jobs[BUILD_JOB])
    problems += compare_inputs(docs_call, build_call)
    problems += compare_top_level(docs_doc, build_doc)
    problems += check_build_only_contract(build_doc, build_jobs, build_call)
    return problems


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns the process exit code."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--docs", type=Path, default=DEFAULT_DOCS)
    parser.add_argument("--build", type=Path, default=DEFAULT_BUILD)
    args = parser.parse_args(argv)
    docs_path = cast("Path", args.docs)
    build_path = cast("Path", args.build)

    try:
        problems = find_drift(docs_path, build_path)
    except ParityInputError as exc:
        print(f"::error::{exc}")
        return 2

    if problems:
        for problem in problems:
            print(f"::error file={build_path}::DRIFT: {problem}")
        print(
            f"FAIL: {len(problems)} parity problem(s) between {docs_path.name} "
            f"and {build_path.name}. Edit both files in the same change."
        )
        return 1
    print(
        f"OK: {build_path.name} build job and inputs match {docs_path.name} "
        "(deploy-to-pages excluded)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
