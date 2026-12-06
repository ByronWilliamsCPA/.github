# python-docs.yml and python-docs-build.yml -- Documentation Build and Deploy

Two reusable workflows share one MkDocs build job:

| Workflow | Jobs | Use it when | Caller grants |
|----------|------|-------------|---------------|
| `python-docs-build.yml` | `build` | You only build and validate the docs (PR checks, docs-only CI) | `contents: read` |
| `python-docs.yml` | `build`, `deploy` | You deploy the site to GitHub Pages | `contents: read`, `pages: write`, `id-token: write` |

The build job checks docstring coverage with interrogate, runs
`mkdocs build --strict`, and uploads the site as the `documentation-site`
workflow artifact (7-day retention). In `python-docs.yml` the deploy job then
publishes that artifact to GitHub Pages on `main`.

## Caller permission contract

GitHub checks every called job's `permissions:` request against the caller's
grant when the run starts, before any `if:` condition is evaluated.
`python-docs.yml`'s deploy job requests `pages: write` and `id-token: write`.
A caller that grants only `contents: read` therefore fails at startup with a
zero-job `startup_failure` ("workflow file issue"), even with
`deploy-to-pages: false`, because the deploy job's `if:` never gets a chance to
skip it. Permissions cannot depend on inputs, so the fix is which file the
caller references:

- **Build-only callers** use `python-docs-build.yml` and grant
  `contents: read`. That file has a single job requesting `contents: read` and
  nothing else.
- **Deploying callers** keep `python-docs.yml` and grant `contents: read`,
  `pages: write`, and `id-token: write`, preferably at calling-job level.

Migrating a build-only caller from `python-docs.yml` takes three edits:

1. Change the `uses:` file to `python-docs-build.yml`.
2. Delete `deploy-to-pages` from `with:`. The build-only file does not declare
   it, and GitHub fails a call that passes an undeclared input.
3. Narrow the grant to `contents: read`.

Build-only callers that currently grant `pages: write` and `id-token: write`
to `python-docs.yml` (for example family-logistics and fragrance-rater) keep
working, because over-granting is not a startup failure, but they should
switch to `python-docs-build.yml` and narrow to `contents: read`.

To confirm a caller passes startup validation, check its newest run with
`gh run view <run-id> --json conclusion`. Any run that started has passed
startup validation, grant included. A `startup_failure` means GitHub rejected
the run before any job started, and a too-narrow grant is only one cause.
Others include a `uses:` reference GitHub cannot resolve and an undeclared
input, such as passing `deploy-to-pages` to `python-docs-build.yml`. A
startup failure has no jobs, so `gh run view <run-id>` prints only a generic
"workflow file issue" line and the run URL. Open that page (or run
`gh run view <run-id> --web`) and read the error shown at the top to find the
actual cause.

## Inputs

Both workflows accept the same inputs, except that `deploy-to-pages` exists only
in `python-docs.yml`. Passing it to `python-docs-build.yml` is an error, because
GitHub rejects undeclared `workflow_call` inputs.

| Input | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `python-version` | string | no | `3.12` | Python version for MkDocs build |
| `docs-directory` | string | no | `docs` | Documentation source directory. Currently unused (reserved): no step reads it, and MkDocs takes `docs_dir` from the caller's `mkdocs.yml` |
| `source-directory` | string | no | `src` | Source code directory for docstring extraction |
| `deploy-to-pages` | boolean | no | `false` | Deploy to GitHub Pages (main branch only). `python-docs.yml` only |
| `docstring-threshold` | number | no | `80` | Minimum docstring coverage percentage |
| `no-build` | boolean | no | `true` | Pass `--no-build` to `uv sync`/`uv run` commands; set `false` for projects with a build backend such as hatchling |

## Outputs

`python-docs-build.yml` exposes one `workflow_call` output:

| Output | Description |
|--------|-------------|
| `state` | Detected repo state: `uv-locked`, `uv-no-lock`, or `skip` (no `pyproject.toml`). The `documentation-site` artifact exists only for `uv-locked` and `uv-no-lock` |

## Usage

Build-only (no Pages deployment):

```yaml
jobs:
  docs:
    uses: ByronWilliamsCPA/.github/.github/workflows/python-docs-build.yml@<sha> # vX.Y.Z
    permissions:
      contents: read
```

Build and deploy to GitHub Pages:

```yaml
jobs:
  docs:
    uses: ByronWilliamsCPA/.github/.github/workflows/python-docs.yml@d5cf99101d4150ae5832d154cb42993705a09e31 # v7.0.1
    with:
      deploy-to-pages: ${{ github.ref == 'refs/heads/main' }}
    permissions:
      contents: read
      pages: write
      id-token: write
```

`python-docs-build.yml` first ships in the release that adds it (see
`CHANGELOG.md`; expected v12.1.0). Pin the full commit SHA of that tag or
later, as with every other org workflow.

## Keeping the two files in sync

`python-docs-build.yml` carries a copy of `python-docs.yml`'s build job rather
than calling it, so both files must change together. The
`scripts/check_docs_build_parity.py` guard, run by `self-test.yml`, fails when
the build job (name, runner, timeout, env, permissions, outputs, steps), the
build inputs (name, type, default, description, required), the declared
secrets, or the workflow-level keys (`env`, `defaults`, `concurrency`,
`permissions`) differ. It also enforces the build-only contract on its own,
whatever `python-docs.yml` says: one job, requesting exactly
`contents: read`, with no job-level `uses:`, only the `workflow_call`
trigger, top-level `permissions: {}`, and no `deploy-to-pages` input. A
permission added to both build jobs in lockstep therefore still fails.

The comparison runs on parsed YAML, so comments, key order, quote style, and
flow vs block style do not matter. Scalar types and string contents are
compared exactly: `true` vs `1`, `true` vs `on` (booleans follow YAML 1.2,
as in GitHub's parser, so `on`, `yes`, and `off` are strings), `15` vs
`"15"`, whitespace inside a `${{ }}` expression or a `run:` script, and
single-line vs block-scalar `run:` all count as drift. Apply formatting edits
to both files.

The check is advisory. No `self-test.yml` job is a required status check
(the same holds for its actionlint job), so a red parity check does not block
a merge by itself; treat it as blocking in review. Run it locally with:

```bash
uvx --python 3.12 --no-build --with 'pyyaml==6.0.2' \
  python scripts/check_docs_build_parity.py
```
