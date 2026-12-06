# Changelog

All notable changes to this project's shared workflow templates are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

This changelog uses date-based section headers (e.g. `[2025-01-07]`) because
the library ships continuously; every push to `main` also cuts an immutable
semver point tag (`vX.Y.Z`) via `release-tag.yml`. There is no floating major
tag: the org tag-protection ruleset forbids re-pointing any `v*` tag. Consumers
pin a full 40-character commit SHA (Renovate advances it release by release) or
an immutable point tag; see `USAGE_EXAMPLES.md` for the pinning guidance.

## [Unreleased]

### Removed

- CodeQL code scanning and GitHub's dependency-review action are removed
  fleet-wide. Both require GitHub Advanced Security (Code Security), which
  GitHub now bills separately, so neither functioned any longer.
- Deleted `.github/workflows/codeql.yml` (repo-local CodeQL SAST on the
  `actions` language) and `.github/workflows/dependency-review.yml`
  (repo-local PR dependency and license gate).
- `python-security-analysis.yml`: deleted the `codeql` and `dependency-review`
  jobs, dropped both from the `security-gate` job's `needs:` list, and dropped
  their result checks from the gate's validation script. The `security-gate`
  job keeps its `name: Security Gate Validation`, which is a required status
  check in the org branch ruleset. The `security-events: write`, `actions:
  read`, and `pull-requests: write` grants went away with the jobs that
  requested them; the caller permission contract is now `contents: read` plus
  `pull-requests: read`.
- `workflow-templates/python-security-analysis.yml`: deleted the
  `codeql-analysis` and `dependency-security` jobs and pruned them from the
  `security-gate` aggregator. The `owasp-dependency-check` job and its SARIF
  upload are unchanged.
- **BREAKING** All `github/codeql-action/upload-sarif` call sites removed
  fleet-wide: `python-container-security.yml` (2), `python-fuzzing.yml` (1),
  `python-sbom.yml` (2), `python-scorecard.yml` (1), `python-snyk-iac.yml` (3),
  `python-snyk.yml` (2), `python-docker.yml` (1),
  `supply-chain-promote-core.yml` (1), and the `python-cifuzzy.yml` workflow
  template (1). `upload-sarif` is GitHub's generic SARIF-ingestion endpoint
  into the Security tab, used by every non-CodeQL scanner in this repo
  (Trivy, Hadolint, Grype, OSV-Scanner, Snyk Code/IaC, ClusterFuzzLite,
  OpenSSF Scorecard); it is not CodeQL scanning and does not remove any
  scanner. GitHub now requires paid GitHub Advanced Security for SARIF
  ingestion into the Security tab, so these uploads no longer publish
  anywhere. Every scanner still runs; SARIF output is now published as a
  plain `actions/upload-artifact` workflow artifact instead (added where no
  equivalent artifact already existed) so findings remain retrievable from
  the run. Callers no longer need to grant `security-events: write` to these
  reusable workflows; that permission has been pruned from job- and
  workflow-level `permissions:` blocks that no longer consume it, including
  `sbom-nightly.yml` and the `python-scorecard.yml` / `python-container-security.yml`
  workflow templates. The `upload-sarif` input on `python-container-security.yml`,
  `python-fuzzing.yml`, and `python-scorecard.yml` is kept for backward
  compatibility but is now a no-op (deprecated, matching the existing
  `publish-results` precedent in `python-scorecard.yml`).

### Deprecated

- `python-security-analysis.yml`: the `run-codeql` and `run-dependency-review`
  inputs are retained as inert no-ops and their defaults changed from `true` to
  `false`. No job reads either one. They are kept only because sixteen caller
  repositories still pass them, and GitHub hard-fails a `workflow_call` when a
  caller passes an undeclared input, so deleting them now would break CI in
  sixteen repositories at once. A follow-up change removes them once every
  caller has dropped them from its `with:` block.

### Added

- `python-docs-build.yml`: new build-only reusable workflow for MkDocs
  documentation. It runs the same build job as `python-docs.yml` (docstring
  coverage, `mkdocs build --strict`, `documentation-site` artifact upload),
  accepts the same inputs except `deploy-to-pages`, and exposes the detected
  repo `state` as a `workflow_call` output. It exists because GitHub validates
  every called job's permissions against the caller's grant at startup,
  regardless of `if:`: `python-docs.yml`'s deploy job requests `pages: write`
  and `id-token: write`, so build-only callers granting just `contents: read`
  hit a zero-job `startup_failure` on every run. Deploying callers keep
  `python-docs.yml` and grant `contents: read`, `pages: write`, and
  `id-token: write`. `python-docs.yml` changes only by the
  behaviour-preserving shell quoting listed under Fixed, shared with the new
  file.
  - **Migrating a build-only caller** takes three edits: change the `uses:`
    file to `python-docs-build.yml`, delete `deploy-to-pages` from `with:`
    (the new file does not declare it, and GitHub fails a call that passes an
    undeclared input), and narrow the grant to `contents: read`.
  - Build-only callers that currently grant `pages: write` and
    `id-token: write` to `python-docs.yml` (for example family-logistics and
    fragrance-rater) keep working, because over-granting is not a startup
    failure, but should switch to `python-docs-build.yml` and narrow to
    `contents: read`.
- `scripts/check_docs_build_parity.py`, run by `self-test.yml`: fails when the
  build job, build inputs, declared secrets, or workflow-level keys (`env`,
  `defaults`, `concurrency`, `permissions`) in `python-docs-build.yml` drift
  from `python-docs.yml`, and when `python-docs-build.yml` breaks its own
  contract (a second job, a trigger other than `workflow_call`, a top-level
  permission, a build job requesting anything but exactly `contents: read`, a
  job-level `uses:`, or the `deploy-to-pages` input). Scalar types are
  compared strictly (`true` is not `1`, and YAML 1.1 spellings such as `on`
  or `yes` stay strings, as GitHub reads them). The check is advisory: no
  self-test job is a required status check. Covered by
  `tests/python/test_check_docs_build_parity.py`.
- `python-container-revisit.yml`: new reusable workflow that holds container
  CVEs with no upstream fix to a revisit deadline. It scans at full scope on the
  weekly schedule and maintains one tracker issue where each unfixed CVE carries
  a first-seen date and a due date (first sighting + `revisit-horizon-days`,
  90 by default). Due dates are carried forward across runs, resolved findings
  drop off, an empty tracker is closed, and an overdue finding fails the run.
  Requires `issues: write` on the calling job, which is why it is a separate
  workflow rather than another job in `python-container-security.yml`.
- `python-container-security.yml`: `ignore-unfixed` input (default `false`).
  Callers set it to `${{ github.event_name == 'pull_request' || github.event_name == 'merge_group' }}`
  so pull requests gate on fixable findings only while push, schedule, and
  manual runs keep the full inventory in the Security tab.
- `python-container-security.yml`: `enforce-ignore-expiry` (default `true`),
  `ignore-expiry-horizon-days` (default `90`), `allow-legacy-trivyignore`
  (default `false`), and `central-checker-ref` inputs, plus a new
  `Suppression Revisit Dates` job. Every `.trivyignore.yaml` entry must carry a
  `statement` and an `expired_at` revisit date within the horizon; a plain-text
  `.trivyignore`, which cannot express an expiry at all, fails the job unless
  explicitly allowed.
- `python-docker.yml`: `trivy-ignore-unfixed` input (default `false`) for the
  same PR-versus-scheduled split.

### Fixed

- `sonarcloud.yml` (this repo's own analysis): SonarCloud now sees real Python
  coverage. The job runs the `tests/python` suite under pytest-cov (`uvx
  --no-build`, pinned `pytest`, `pyyaml`, `pytest-cov`, and `coverage`) before
  the scan, and `sonar-project.properties` imports the result through
  `sonar.python.coverage.reportPaths=coverage.xml`. Previously no report was
  imported, so any PR adding a Python script showed 0.0% new-code coverage
  and failed the quality gate however well tested it was. A new `.coveragerc`
  sets `relative_files = True` so report filenames are repo-relative
  (`scripts/<name>.py`). `tests/` is now indexed through `sonar.tests` and
  excluded from the main source set, so test code no longer counts as source.
  The test step needs no secrets and also runs on fork PRs, where the scan
  itself is skipped; a failing test fails the job. The header comment claiming
  "no Python configuration required" is corrected.
- `python-docs.yml` and `python-docs-build.yml`: shellcheck hygiene in the
  build job's `run:` blocks, applied to both files in lockstep. Redirects to
  `$GITHUB_OUTPUT` and `$GITHUB_STEP_SUMMARY` are quoted, the skip-notice
  step groups its three summary lines into one `{ ...; } >>` redirect, and
  `$NO_BUILD_FLAG` expands as `${NO_BUILD_FLAG:+"$NO_BUILD_FLAG"}`, which
  passes `--no-build` when the `no-build` input is true and no argument at
  all when it is false, exactly as the unquoted form did. Behaviour is
  unchanged for callers, deploying ones included.
- `python-container-security.yml`: the Trivy steps now pass a detected
  `.trivyignore.yaml` (or `.trivyignore.yml`) to the scanner. Trivy's default
  ignore file is the plain-text `.trivyignore` and the YAML variant is not
  auto-detected, so a YAML suppression file previously had no effect on the
  scan. The repository is also checked out unconditionally now, so suppressions
  apply to registry-image scans (`build-image: false`) as well.
- `scripts/check_trivy_ignore_expiry.py` and `scripts/track_unfixed_cves.py`,
  with test suites in `tests/python/`.

### Changed

- **BREAKING** `python-fips-compatibility.yml`: the checker CLI contract now
  includes `--pqc-mode {off,warn,error}`, passed on every invocation.
  Caller-local custom checkers must accept the flag (one argparse line; see
  `docs/workflows/python-fips-compatibility.md`). Repos with no local script,
  which previously soft-skipped, now run the org-central checker by default
  and can surface real findings for the first time; set
  `use-central-checker: false` to restore the old soft-skip. All v7 inputs,
  artifact names, and the PR-comment shape are kept; `fips-report.json` gains
  `summary.pqc_findings`, `pqc_mode`, and `inventory` keys, and the artifact
  adds `fips-inventory.json`.

### Fixed

- `scripts/check_fips_compatibility.py`: an unparseable `pyproject.toml` now
  fails closed. Previously a `TOMLDecodeError` was swallowed and dependency
  scanning returned zero findings, so a broken manifest declaring a non-FIPS
  package reported a false pass (exit 0). It now emits
  `FIPS-MANIFEST-UNPARSEABLE` at error severity and exits non-zero. On
  Python < 3.11 (no `tomllib`) it emits `FIPS-TOML-UNAVAILABLE` (warning)
  instead of silently skipping dependency scanning.
- `scripts/check_fips_compatibility.py`: classical-only signature and RSA/DSA
  key-generation primitives (`ec.ECDSA`, `padding.PSS`, `padding.PKCS1v15`,
  `Ed25519`/`Ed448`, `rsa.generate_private_key`, `dsa.generate_private_key`)
  are now detected under `PQC-CLASSICAL-SIG`, and inventory labels reflect the
  matched primitive rather than a static rule name. Line suppressions
  (`# fips: ignore`) are applied before the inventory append, so a suppressed
  line no longer appears in the algorithm inventory.
- `scripts/check_fips_compatibility.py`: `--root` now validates that its
  argument is an existing directory, exiting `2` (usage error) instead of
  producing an empty clean report for a nonexistent path.

### Security

- `python-fips-compatibility.yml`: counts extracted from the checker's JSON
  are shape-guarded (integer regex) before being written to `GITHUB_OUTPUT`,
  preventing a caller-local (pre-v8) checker from injecting extra
  `key=value` output lines via a newline-bearing value. The PR-comment
  `github-script` step now reads step outputs from `env` instead of
  interpolating expressions into the script body, and its PQC text is
  mode-aware (it no longer claims findings "do not block" when `pqc-mode`
  is `error`).

### Added

- `python-fips-compatibility.yml`: PQC (post-quantum cryptography) readiness
  support driving the org's hybrid-crypto transition. New inputs: `pqc-mode`
  (`off`/`warn`/`error` ratchet, default `warn`; `warn` reports
  quantum-vulnerable key establishment/signatures without failing, `error`
  gates on them), `use-central-checker` (default `true`; falls back to the
  org-central checker fetched from this repo so rule updates roll out
  fleet-wide without per-repo scripts), `central-checker-ref` (default
  `main`; pin an immutable tag/SHA for supply-chain rigor), and
  `fail-on-missing-script` (default `false`; flips the soft-skip into a
  failure). The optional runtime-test job becomes a matrix with an
  informational `pqc-probe` leg reporting ML-KEM/ML-DSA availability of the
  runner OpenSSL and the project's `cryptography` build. PQC findings are
  exempt from `strict-mode` so the classic FIPS ratchet and the PQC ratchet
  move independently.

- `scripts/check_fips_compatibility.py`: new org-central FIPS/PQC checker
  (stdlib-only, Python 3.11+). Classic FIPS denylist rules (`FIPS-*`: MD5/SHA-1
  without `usedforsecurity=False`, DES/RC4/Blowfish/ChaCha20 ciphers, ECB mode,
  non-validated crypto dependencies), PQC readiness rules (`PQC-*`:
  classical-only KEX/signatures, TLS-context OpenSSL 3.5+ note, dependency
  capability checks, non-validated PQC libs), line-level suppression via
  `# fips: ignore[CODE]`, and a CBOM-style algorithm inventory
  (`fips-inventory.json`) whose `quantum_vulnerable` counter is the
  fleet-wide migration progress metric.

- `python-ci.yml`: opt-in `parallel-tests` input (default `false`). Splits
  the unit/integration/security pytest buckets out of `quality-checks` into
  three parallel jobs (`test-unit`, `test-integration`, `test-security`)
  plus a `coverage-combine` job that merges their coverage data back into
  the same `coverage-reports` artifact existing callers already consume, so
  adopting it requires no downstream changes. Existing callers are
  unaffected: every step this touches in `quality-checks` gained
  `&& !inputs.parallel-tests`, a no-op when the input is unset. Requires the
  caller's `pyproject.toml` to set `[tool.coverage.run] relative_files =
  true`; `coverage-combine` fails fast with an actionable error if it is
  missing. See `docs/workflows/python-ci.md` for the input and
  `docs/sonarcloud-nosonar-patterns.md` for why the new jobs' `--no-build`/
  `--frozen` suppressions use Pattern A.

### Deprecated

- `python-supplemental-checks.yml`: deprecated per-PR CHANGELOG enforcement.
  `enable-changelog-check` is now a no-op that emits a deprecation warning and
  passes; the `changelog-check` job id and display name are unchanged for
  required-check compatibility, and the `changelog-path` and
  `changelog-skip-labels` inputs are retained for backward compatibility. Every
  PR editing the same `CHANGELOG.md` produced textual conflicts in the org merge
  queue (which stacks PRs speculatively), so only one PR could sit in the queue
  at a time. The changelog is already generated at release by
  python-semantic-release from Conventional Commits, so the per-PR edit was
  redundant. Migrate by setting `enable-commit-lint: true` here and
  `semantic-release: true` in your release job, then drop
  `enable-changelog-check`. See `docs/workflows/python-supplemental-checks.md`.

### Fixed

- `python-ci.yml`: the `parallel-tests` per-bucket jobs (`test-unit`,
  `test-integration`, `test-security`) now pass `--cov-fail-under=0`, so a
  caller's whole-suite coverage threshold set in `pyproject.toml` addopts no
  longer false-fails a bucket that only exercises its own slice (a security
  bucket covering ~50% of the tree would fail an 80% gate on its own). The
  real threshold is unchanged: `coverage-combine` enforces `coverage-threshold`
  once, after merging all three buckets. The sequential `quality-checks` path
  is unaffected (it accumulates coverage across steps in one job). Surfaced by
  the first real caller of the opt-in (`cyo-adventure`).

- Retired the frozen `v1` floating-tag scheme. The `v1` tag was created before
  the org tag-protection ruleset made all `v*` tags immutable and had been
  frozen at the `v1.1.0` commit ever since, while docs and `renovate.json`
  still told consumers it moved; any `@v1` caller was silently stuck with
  v1.1.0-era workflow code (including the Trivy scanner that PR #229 replaced
  with Grype after Trivy's release infrastructure was compromised). Removed
  `followTag: "v1"` from `renovate.json` so Renovate can advance SHA pins to
  the latest release tag, rewrote the version-pinning guidance in
  `USAGE_EXAMPLES.md`, swept `@v1` out of every workflow header, doc, and
  example in favor of SHA pins with a release-tag comment, and added a
  pre-commit guard (`check-no-floating-v1.sh`) that blocks reintroduction.
  The stale `v1` tag itself is deleted separately by an org admin (tag
  deletion requires a ruleset bypass).

### Added

- `python-snyk.yml`: new reusable Snyk AI-code-security workflow. Runs Snyk Code
  (SAST) as the primary added value over Bandit, an advisory Snyk Open Source
  (SCA) cross-check that is default-off and `continue-on-error` (OSV plus Renovate
  remain the primary SCA gate), and an AI-BOM inventory for LLM/RAG/MCP repos. The
  workflow is opt-in and token-gated: it no-ops cleanly when `SNYK_TOKEN` is absent.
  It is uv-only (Poetry repos are rejected), and the OSS job exports the committed
  `uv.lock` to a requirements file because Snyk SCA does not parse `uv.lock`.
  Callers must grant `contents: read` and `security-events: write`. Documented in
  `docs/workflows/python-snyk.md` and ADR-003.
- `python-snyk-iac.yml`: new reusable Snyk IaC scanning workflow. Covers
  Terraform, Kubernetes manifests, and Docker Compose files with independent
  SARIF uploads per category (`snyk-iac-terraform`, `snyk-iac-kubernetes`,
  `snyk-iac-compose`). Token-gated and detect-then-scan: a preflight job probes
  for IaC file presence before any scan runs, preventing `snyk iac test` exit 2
  on repos with no supported files. No-ops cleanly when `SNYK_TOKEN` is absent.
  Callers must grant `contents: read` and `security-events: write`. Documented
  in `docs/workflows/python-snyk-iac.md` and ADR-003.
- `python-standard-stack.yml`: optional `run-snyk` input (default `false`),
  `enable-aibom` input, and a `SNYK_TOKEN` secret passthrough that wire the Snyk
  Code/OSS/AI-BOM layer into the quickstart composite when enabled. Covered by
  the repo self-test.
- `claude-baseline-review.yml`: repo-local Tier 0 PR triage review powered by
  `anthropics/claude-code-action` (SHA-pinned, advisory-only). Classifies each
  non-draft same-repo PR (renovate-deps, pattern-series, docs-only, config-tweak,
  substantive), runs class-appropriate spot checks including tag-to-SHA
  verification on Renovate action bumps, and posts a sticky BASELINE-OK or
  ESCALATE verdict comment. ESCALATE applies the `needs-deep-review` label,
  queueing the PR for the full pr-review skill (Tier 1). Requires the
  `ANTHROPIC_API_KEY` repository secret and the Claude GitHub App (or a
  `github_token` input) to operate; until those are configured the job fails
  at startup without blocking other checks.

### Fixed

- `claude-baseline-review.yml`: initialize submodules as a best-effort step
  (`git submodule update --init --recursive` with `continue-on-error: true`)
  instead of `submodules: recursive` on `actions/checkout`. Third-party
  submodules (e.g. `obra/superpowers`) rebase and force-push, so a pinned commit
  can vanish upstream; recursive checkout then fails with `git` exit 128 and
  blocks the entire review job on every PR, fleet-wide. The best-effort step
  degrades gracefully so a stale upstream pin in one consumer leaves a symlink
  dangling rather than breaking all reviews.
- `sbom-nightly.yml`: grant `contents: read` and `security-events: write` on the
  calling job. The caller previously set `permissions: {}`, which is below the
  ceiling the reusable `python-sbom.yml` SARIF-upload jobs require, so every
  scheduled run failed with `startup_failure` (since 2026-05-30) before any job
  executed and the nightly parity feed gathered no data. Corrected the
  accompanying RAD comment: a called workflow's token is bounded by the caller's
  permissions, not the callee's own per-job blocks (refs #152).
- `python-sbom.yml`: the `parity-summary` job compared raw SARIF rule IDs, so
  Trivy's CVE-namespace IDs and Grype's GHSA-namespace IDs for the same
  vulnerability registered as total divergence; it also globbed `*.sarif`, which
  missed the Grype artifact (downloaded without a `.sarif` extension), reading
  Grype findings as zero. Both defects masked true detection parity (refs #152).
- `scripts/compare_scanner_parity.py`: made SARIF data loss observable so it
  cannot masquerade as a clean result. A failed parse, an unrecognized JSON
  shape, or a result that yields no parseable artifact (the signature of a
  scanner output-format change) is now counted, surfaced as a report warning and
  in the machine-readable line, and downgrades a zero-finding verdict from
  "parity at zero" to "inconclusive". Also guarded against a phantom empty-version
  Trivy finding and a `GITHUB_STEP_SUMMARY` write failure breaking the exit-0
  contract (refs #152).
- `python-release.yml`: move PSR step before build so `dist/` carries the bumped version. PSR with `commit: "false"` stamps the bump into the working tree and tags the pre-bump commit, so a post-PSR same-commit tag checkout with a version guard now protects the uncommitted bump that `uv build` reads (fixes #204).
- `supply-chain-build-verify.yml`: add `actions/upload-artifact` step and `artifact_name` output so the built `image.tar` is accessible to `supply-chain-promote-core` running on a separate runner. Without this step, passing `source_kind: oci-tar` to promote-core silently finds an empty artifact download because the tar existed only on the build runner's local filesystem. Fix header comment to show the correct caller wiring (`source_kind: oci-tar` + `source_artifact: ${{ needs.build.outputs.artifact_name }}`). Change workflow-level `permissions: contents: read` to `permissions: {}` (jobs that need permissions set them explicitly). Add fail-closed uv-installer checksum gate with a `UV_INSTALLER_SHA256` env variable that must be filled in before callers are wired (fails with a clear error if empty).
- `supply-chain-promote-core.yml`: fix Snyk token gate: `if: env.SNYK_TOKEN != ''` evaluated step-level env which GHA never exposes to `if:` expressions, so Snyk never ran. Replace with a dedicated `check-snyk-token` step that writes `has-token` to step outputs and gate the scan on `steps.check-snyk-token.outputs.has-token == 'true'`. Pin Snyk CLI to a specific version and remove `|| true` output suppression. Add masking for `AUTH_B64` and `AUTH_HEADER` (the GHA log scrubber masks exact strings only; base64 derivatives of a masked secret are not redacted automatically). Add `source_ref` digest shape-guard before `crane pull` to enforce the digest-pinned trust model. Add lock_file path traversal guard. Change workflow-level `permissions: contents: read` to `permissions: {}`. Add `#CRITICAL` RAD marker on the Trivy re-introduction (Trivy was removed in PR #229 due to confirmed supply-chain compromise; the re-introduction requires ADR-012 and documented re-vetting before merge).
- `supply-chain-consume-verify.yml`: propagate lock membership failure to the `verified` output when `enforce: false` (WARN mode). Previously, a digest not in the approved lock wrote only a `::warning::` and exited 0; the subsequent cosign step could then write `verified=true`, masking the failure. Now the lock-check step writes `lock_passed` to its step outputs and the verify step demotes `verified` to `false` when lock failed even if cosign passed. Fix `expected_issuer_regexp` default to anchored and dot-escaped form (`'^https://token\.actions\.githubusercontent\.com$'`); the unescaped dot matched any character.
- `supply-chain-mirror-verify.yml`: fix semantic inversion in `verified` output: when `require_upstream_signature=false`, the output contract documents "true when verified OR verification was not required," but the code wrote `verified=false`. Change to `verified=true`. Add shape-guards for `upstream_registry` and `upstream_name` before writing to `GITHUB_OUTPUT` to prevent newline injection (GITHUB_OUTPUT injection is a literal key=value substitution; a newline in a caller-controlled input injects extra output variables). Fix `expected_issuer_regexp` default to anchored and dot-escaped form. Change workflow-level `permissions: contents: read` to `permissions: {}`.
- `supply-chain-build-verify.yml`, `supply-chain-mirror-verify.yml`, `supply-chain-promote-core.yml`: add `--proto '=https'` to all `curl --location` invocations (SonarCloud S6506). Without this flag, `--location` follows redirects to any protocol; `--proto '=https'` restricts redirects to HTTPS only, preventing protocol-downgrade attacks during tool downloads (uv installer, crane tarball).
- `supply-chain-promote-core.yml`: add `--ignore-scripts` to `npm install -g snyk` (SonarCloud S6505). Without this flag, npm executes arbitrary lifecycle hooks (preinstall, postinstall, prepare) during package installation; `--ignore-scripts` disables all lifecycle scripts.

### Changed

- **Snyk now runs weekly, not per-PR.** New `snyk-weekly.yml` scheduled caller
  (Monday 03:43 UTC + `workflow_dispatch`) is the single entry point for
  `python-snyk.yml` and `python-snyk-iac.yml`; the per-PR `self-test.yml` no
  longer invokes either. Snyk hosted tests are metered (the org plan caps the
  monthly test count), so per-PR scanning exhausted the quota. This mirrors the
  `sbom-nightly.yml` pattern: a dedicated scheduled caller scans the org repo's
  own `scripts/` to keep the reusables' trigger and permission machinery
  validated, and maintainers can validate a change immediately via
  `workflow_dispatch`. The usage headers of both Snyk reusables now document the
  weekly-schedule (not `pull_request`) convention for downstream callers that opt
  into `run-snyk: true`.
- `python-sbom.yml`: **Grype is now the gating runtime-dependency CVE scanner**,
  completing the issue #152 Trivy-to-Grype cutover. The parallel-run window
  confirmed package-level and severity-level detection parity (Grype missed
  nothing Trivy caught, at identical CVSS scores, including HIGH findings) before
  cutover. The promoted Grype job keeps the status-check name `Scan Runtime
  Dependencies` (the name the former Trivy job used) so consumer rulesets that
  require that context keep passing without per-repo reconfiguration. Motivation:
  Trivy's release infrastructure was compromised in March 2026 with vulnerability
  database updates suspended, making the scanner itself a supply-chain risk;
  Grype (Anchore) is unaffected. OSV-Scanner remains a second keyless gate.
- `claude-baseline-review.yml`: converted the Tier 0 baseline reviewer from a
  repo-local `pull_request` workflow into a `workflow_call` reusable. Repo-specific
  framing (`repo-description`, `sensitive-paths`, `escalation-guidance`) is now
  supplied by a thin per-repo caller, so the shared prompt is tuned in one place.
  This repo calls it via the new `claude-baseline-review-pr.yml`. Also added a
  guard that skips bot-initiated `edited` events (CodeRabbit body edits), which
  were failing the `claude-code-action` OIDC exchange on every PR; Renovate runs
  as a User in this org and is unaffected. First downstream consumers: the
  `.claude` and `homelab-infra` repos (issue: tiered-pr-review Phase 3 eval cohort).
- `python-sbom.yml`: rewrote the `parity-summary` (issue #152) comparison to
  join Trivy and Grype findings by affected artifact (ecosystem, PEP 503 package
  name, version) instead of raw advisory ID, so the same vulnerability reported
  under a CVE ID by Trivy and a GHSA ID by Grype is correctly counted as parity,
  not divergence. The logic is extracted to `scripts/compare_scanner_parity.py`
  (typed, env-var driven, mirrors `check_licenses.py`) with a 23-case pytest
  suite; the job sparse-checks out the script pinned to `job.workflow_sha`. The
  script reads SARIF by content rather than filename and prints a
  machine-readable `parity pkg_both=... pkg_trivy_only=... pkg_grype_only=...`
  line (plus per-scanner `*_files_failed` and `*_dropped` data-loss counts) to
  stdout so results are aggregatable from run logs, not locked in the step
  summary.
- `python-sbom.yml`: extracted the `license-compliance` inline Python checker
  to `scripts/check_licenses.py` (importable module with typed API) and added
  a pytest suite (`tests/python/`) covering all nine issue-#193 acceptance
  cases; the workflow step now invokes the script via
  `python _checker/scripts/check_licenses.py` with inputs still passed via
  `env:`. The checkout of the script is pinned to `job.workflow_sha` (the
  reusable workflow's own commit) so callers pinning `python-sbom.yml@<sha>`
  get exactly that commit's checker. The script now validates inventory file
  shape, reports corrupt or unreadable files with `::error::` annotations,
  and surfaces advisory-mode findings as `::warning::` annotations instead
  of bare log lines.
- `workflow-templates/python-security-analysis.yml`: corrected OWASP Dependency-Check pin comment from `v1.1.0` to `1.1.0` to match the upstream tag scheme (no `v` prefix), restoring Renovate digest tracking.
- Node 20 deprecation sweep ahead of GitHub's 2026-06-16 forced cutover to
  Node 24. Audit result: every `actions/setup-python` (v6.2.0) and
  `astral-sh/setup-uv` (v8.2.0) pin in the live reusable workflows and
  `workflow-templates/` already declares `node24`, as do all other SHA-pinned
  JavaScript actions in `.github/workflows/`. The remaining node20 surfaces
  were stale documentation examples and one third-party internal pin, fixed as
  follows: `QLTY_INTEGRATION.md` examples bumped from `setup-python` v5.5.0 and
  `checkout` v4.2.2 (both node20) to the v6.2.0 / v6.0.3 SHAs used by the live
  workflows; `USAGE_EXAMPLES.md` legacy snippet bumped from `@v4` tags to the
  same SHA-pinned v6.0.3 / v6.2.0 references;
  `examples/fuzzing-migration-example.md` bumped `harden-runner` v2.10.1
  and `checkout` v4.2.2 to the current v2.19.4 / v6.0.3 SHAs; the
  `python-codecov.yml` usage comment now shows `upload-artifact` v7.0.1,
  SHA-pinned. Known
  residual: `pypa/gh-action-pypi-publish` v1.14.0 (latest release) internally
  pins `actions/setup-python` v5.6.0 (node20); upstream has already bumped to
  v6.2.0 on its `unstable/v1` branch, and the publish workflows carry a
  `#VERIFY` note to re-pin when the next release ships. This emits a
  deprecation warning only; after the cutover GitHub runs node20 actions on
  node24 automatically.

### Added

- `python-sbom.yml`: the dormant `license-compliance` job now performs real
  copyleft detection. It reads the CycloneDX `id`, `name`, and `expression`
  fields (previously `id` only) and maps free-text license names to copyleft
  families (GPL/AGPL/LGPL/MPL) with word-boundary matching, closing the blind
  spot that let PyMuPDF's free-text AGPL and `hypothesis`'s PEP 639
  `License-Expression` pass silently. The default denylist expands beyond
  GPL/AGPL to include LGPL (2.0/2.1/3.0) and MPL-2.0. New `allowed-packages`
  input (default `["certifi:MPL"]`) exempts ubiquitous copyleft-but-accepted
  transitive deps; entries are `name` (blanket) or `name:FAMILY` (scoped to one
  family, so a later license change is still caught). `generate-sbom` now also
  emits `pip-licenses.json` (installed-distribution metadata), which the job
  cross-checks to cover PEP 639 packages that `cyclonedx-bom==7.3.0` omits from
  the SBOM. Behavior is unchanged for callers: `fail-on-forbidden-licenses`
  still defaults `false`, so the gate stays advisory; only the warning output
  changes. Malformed `forbidden-licenses`/`allowed-packages` JSON and a missing
  inventory now fail with a clear `::error::` instead of a traceback or a false
  "all compatible" pass.
- `python-qlty-gate.yml`: new reusable workflow that runs `qlty check` as a
  blocking CI gate. Two modes via the `check-all` input: diff mode (default)
  analyzes only files changed against the `upstream` ref for PR gates, and full
  scan mode (`check-all: true`) runs `qlty check --all` for scheduled health
  scans. Inputs: `fail-level` (default `medium`, validated against
  `note/fmt/low/medium/high`), `no-fail` (informational runs that always exit 0),
  `upstream` (required in diff mode; the gate fails fast when neither `check-all`
  nor `upstream` is set), and `timeout-minutes` (default 15). Carries
  deny-by-default `permissions: {}` with a job-scoped `contents: read`, sets
  `persist-credentials: false` on checkout, and SHA-pins all actions. Callers
  must use job id `qlty-gate` so the resulting `qlty-gate / Qlty Gate` CheckRun
  matches the `required_status_checks` entry across repos. Documented in
  `docs/workflows/python-qlty-gate.md`.
- `.github/workflows/qlty.yml`: repo-local caller that wires
  `python-qlty-gate.yml` into this repo. A `qlty-gate` job runs the diff-mode
  gate on every PR (`fail-level: medium`), producing the `qlty-gate / Qlty Gate`
  required check; a `qlty-health` job runs a weekly full-codebase scan (Monday
  07:00 UTC) plus `workflow_dispatch`, informational only (`no-fail: true`).
  Carries deny-by-default `permissions: {}` with job-scoped `contents: read` and
  SHA-pins the reusable workflow.
- Repo-local `.github/workflows/pre-commit.yml` lint gate (yamllint, markdownlint, the mandatory no-em-dash guard, and secret scans) now runs on every push and PR, closing the gap where these hooks ran only for developers who had run `pre-commit install`. Carries deny-by-default `permissions: {}` and installs pre-commit via the locked `uv pip install --no-build` pattern (not bare pip), satisfying the S8541/S8544 supply-chain gates.
- Operator scripts: `scripts/transfer-repos.sh` gains `--dry-run` (and `--help`) and surfaces the underlying `gh` error on failure instead of discarding it; `scripts/sync-secrets.sh` surfaces `gh` errors with a `GH_DEBUG`/`GH_PAGER` guard so a secret cannot leak into the failure output. New Bats suites cover `transfer-repos.sh`, `sync-secrets.sh`, and `sync_org_files.sh`.
- `python-sbom.yml`: OSV-Scanner runs alongside Trivy and Grype as a third
  SBOM-ingest sibling job (`scan-runtime-osv`) for fast keyless CVE coverage
  per issue #152 follow-up. Adds new optional input `run-osv` (default `true`)
  that lets callers opt out. The job ingests the same `sbom-runtime.json`
  artifact that Trivy and Grype use, so no second resolver pass occurs.
  SARIF is uploaded under category `osv-sbom-runtime-deps`, surfacing
  alongside Trivy and Grype categories on the Security > Code scanning tab.
  Reuses the OSV-Scanner action SHA already pinned in
  `python-security-analysis.yml` (no new third-party surface). Gating mirrors
  Trivy: when `fail-on-vulnerabilities: true` (the default), an OSV finding
  fails the workflow. Caller surface is backwards-compatible; one new check
  entry appears in PR Checks UI for repos that keep the default.
- `sbom-nightly.yml`: org-level nightly workflow that calls `python-sbom.yml`
  on a daily 02:17 UTC schedule plus `workflow_dispatch`. Skips cleanly in
  `.github` (no `pyproject.toml`); serves as the reference pattern for
  downstream repos that want nightly CVE database coverage between PR builds.
  Documents the schedule-trigger snippet downstream repos can paste into
  their own `python-sbom.yml` caller workflows so vulnerabilities disclosed
  after the last PR build are caught within 24 hours.

- `python-sbom.yml`: Grype scanning runs alongside Trivy as a non-gating sibling
  job (`scan-runtime-grype`) for a 30-day parity window per issue #152. Adds new
  optional input `grype-config-path` (default `.grype.yaml`) and a
  `parity-summary` job that downloads both scanners' SARIF artifacts and writes
  a CVE-level set-diff (findings detected by both, by Trivy only, by Grype only)
  to the run summary. Trivy remains the gating scanner during parallel-run; the
  Grype job is non-gating via `continue-on-error: true` at the job level so
  genuine action failures still surface as a failed step in the logs while the
  workflow caller never blocks on Grype. The caller-supplied `grype-config-path`
  is validated against path-traversal (`..`) and absolute-path patterns before
  it reaches `actions/checkout` sparse-checkout or `anchore/scan-action`.
  Scanner SARIF is also uploaded as a workflow artifact (`trivy-sarif`,
  `grype-sarif`, 7-day retention) so the parity comparison can run on the
  actual finding sets rather than on job results alone. Caller surface is
  backwards-compatible; two new check entries appear in PR Checks UI. The
  `trivyignore-path` input is marked deprecation-pending for removal at the
  Trivy cutover. Motivation: Trivy release infrastructure compromise (March
  2026) makes the SBOM scanner itself a supply-chain risk; Grype (Anchore) is
  unaffected.

- `scripts/fleet-audit-sha-pins.sh`: new `STRICT_AUDIT=1` environment toggle.
  When set, the script exits with status 2 if any repo emitted a `repo,error`
  row or if any org's repo count saturated `REPO_LIMIT`. CI gates that need
  fail-closed semantics opt in via `STRICT_AUDIT=1`; the default flow remains
  report-only (exit 0) so existing consumers are unaffected. Companion
  change: `REPO_LIMIT` now reads from environment with a default of 1000
  (`REPO_LIMIT="${REPO_LIMIT:-1000}"`), letting tests exercise the
  saturation WARN with a small stub-friendly value and giving operators an
  escape hatch for fleets that grow beyond the default.
- `scripts/fleet-audit-sha-pins.sh`: `STRICT_AUDIT` now accepts the
  case-insensitive truthy spellings `1`, `true`, and `yes`; previously only
  the literal `"1"` was honoured and `STRICT_AUDIT=true` silently degraded
  to report-only.

### Breaking Changes

- `python-sbom.yml`: the issue #152 Trivy cutover removes Trivy and its
  parallel-run scaffolding. Downstream-visible surface changes:

  1. **`trivyignore-path` input removed.** Trivy no longer runs, so the input
     has no effect. Unlike the `run-safety` removal below, this is verified safe:
     no caller in the org passes `trivyignore-path` (checked every consumer's
     SBOM caller), so no `workflow_call` input-validation startup_failure can
     occur. Use `grype-config-path` (default `.grype.yaml`) for CVE suppression.
  2. **Gating scanner swapped Trivy to Grype.** The merge gate is now Grype
     (Anchore) plus the existing OSV-Scanner gate. Parity was validated over the
     parallel-run window (zero divergence in either direction, identical CVSS
     scores). The gating job retains the `Scan Runtime Dependencies` check name,
     so required-status-check configuration in consumer rulesets is unaffected.
  3. **`parity-summary` job and `scripts/compare_scanner_parity.py` removed.**
     These existed only to compare the two scanners during parallel-run.

- `python-security-analysis.yml`: the `safety` SCA scanner has been
  removed from the reusable workflow and its `workflow-templates/`
  mirror. Three downstream-visible surfaces change:

  1. **Input deprecated to a no-op.** The `run-safety` boolean input
     no longer controls anything. It was initially removed outright,
     which made callers still passing `run-safety:` fail workflow-call
     input validation at startup; the input has since been restored as
     an ignored no-op (see Fixed below) so those callers keep running.
     The restoration applies to the reusable workflow only: the
     `workflow-templates/` mirror is a standalone workflow with no
     `workflow_call` inputs, so the removal there stands unchanged.
     Remove it from `with:` blocks; it will be deleted in a future
     major revision.
  2. **Required-check name change.** The `python-security` job display
     name changed from `Python Security Scan` to `Python SAST (Bandit)`.
     Consumer repos with branch protection rules or required-check
     configurations referencing the old name will see merges silently
     blocked until those rules are updated.
  3. **Conditional narrowed.** The `python-security` job's `if:`
     condition changed from `run-bandit || run-safety` to `run-bandit`
     alone. Callers that previously set `run-bandit: false,
     run-safety: true` to scope scanning to dependency CVEs only now
     receive no Python security job at all.

  Migration:

  1. Remove `run-safety:` from any `with:` block in caller workflows.
  2. Rename references to `Python Security Scan` in branch protection
     rules and required-check configurations to `Python SAST (Bandit)`.
  3. If you depended on the `run-bandit: false, run-safety: true`
     configuration, drop the `run-safety: true` line; dependency
     vulnerability scanning is now performed exclusively by OSV-Scanner
     and the Dependency-Review action.

  Rationale: `safety` is the only Python dep CVE scanner in the fleet
  whose data sources are a strict subset of OSV-Scanner's. Removal
  eliminates the cascading regressions traced in PRs #136/#137/#138
  and the editable-install blocker from #138's merged form.

- `python-precommit.yml`: the `fail-fast` input has been renamed to `show-diff-on-failure` to accurately reflect what it controls. Callers passing `fail-fast:` in their `with:` block must update to `show-diff-on-failure:`. Default value (`true`) and type (`boolean`) are unchanged.

  Migration: update your caller workflow's `with:` block as follows.

  Before:
  ```yaml
  with:
    python-version: '3.12'
    fail-fast: true
  ```

  After:
  ```yaml
  with:
    python-version: '3.12'
    show-diff-on-failure: true
  ```

### Added

- All 11 reusable Python workflows: `no-build` boolean input (default `true`) controls whether `--no-build` is passed to `uv sync`/`uv run` commands; allows repos with a build backend (hatchling, setuptools) to opt out of the flag that prevented local package installation; routed through a job-level `NO_BUILD_FLAG` env var so callers need only set `no-build: false` in their `with:` block
- `SECURITY.md`: Security Surface Areas section documenting the threat model for this workflow library
- `python-precommit.yml`: new reusable workflow that runs `pre-commit run --all-files` in the project virtualenv via `uv run`; inputs `config-path`, `python-version`, `show-diff-on-failure`, `no-build`; all inputs via env vars; SHA-pinned actions
- `python-standard-stack.yml`: new composite reusable workflow chaining `python-ci.yml`, `python-security-analysis.yml`, and `python-sbom.yml` via `needs:`; recommended quickstart for new repos; exposes `python-version`, `source-directory`, `coverage-threshold`, `fail-on-high`; optional `SONAR_TOKEN`/`CODECOV_TOKEN` passthroughs
- `python-supplemental-checks.yml`: `enable-commit-lint` input (default false) that validates PR titles against Conventional Commits format via SHA-pinned `amannn/action-semantic-pull-request`; commit-lint status added to supplemental summary
- `python-scorecard.yml`: `min-score` input (type: number, default 0 = gate disabled) and `Evaluate Scorecard Scores` step that parses SARIF output and fails CI if any of Branch-Protection, Code-Review, Dangerous-Workflow, Token-Permissions, or Pinned-Dependencies scores below the threshold
- `workflow-templates/python-ci.yml`, `python-security-analysis.yml`, `python-sonarcloud.yml`, `python-cifuzzy.yml`, `python-compatibility.yml`, `python-container-security.yml`, `python-docs.yml`, `python-fips-compatibility.yml`, `python-reuse.yml`: unfiltered `merge_group:` trigger so each gate produces a check on the queue's speculative merge commit. Without it, repos that enable `merge_queue` in their branch ruleset cannot satisfy required-status-check policies for PRs that list these workflows as required. The trigger is purely additive and inert until a consumer repo enables `merge_queue`. `python-pr-validation.yml` is intentionally excluded because the reusable workflow it calls is deprecated. See standards-manifest `CI-040`; refs #154.
- `scripts/update-pinned-actions.sh`: developer tool to scan workflow files for outdated pinned action SHAs and propose or apply updates within the same major version
- `CHANGELOG.md`: required OpenSSF baseline file
- Actionlint static analysis for GitHub Actions workflows via `.qlty/qlty.toml`
- `.yamllint` configuration file for YAML style enforcement
- `tests/update-pinned-actions.bats`: 38 automated tests covering dry-run, apply mode, annotated tag resolution, and sandbox PATH validation for the action-pinning script
- `tests/libs/bats-core`, `tests/libs/bats-support`, `tests/libs/bats-assert` submodules for test infrastructure
- `.github/workflows/shell-tests.yml`: CI workflow that runs bats tests on pushes and pull requests touching `scripts/`, `tests/`, or the workflow file itself
- `.pre-commit-config.yaml`: five new SHA-pinned pre-commit hooks: commitizen at `commit-msg` stage (PC-008), yamllint (PC-009), markdownlint-cli (PC-010), no-em-dash guard (PC-011), and detect-secrets (PC-013); all `rev:` values are 40-character commit SHAs
- `.cz.toml`: commitizen conventional commits configuration with `allow_abort = true` to permit merge and revert commit messages
- `.yamllint.yml`: yamllint config extending default with `document-start: disable`, relaxed line-length (150-char, warning) and truthy (warning) rules
- `.markdownlint.yml`: markdownlint config disabling 14 rules with pre-existing violations; MD060 (table-column-style) suppresses violations across USAGE_EXAMPLES.md, AGENTS.md, and docs/workflows/
- `scripts/check-no-em-dash.sh`: byte-sequence grep hook that blocks em-dash (U+2014) characters in staged text files; uses `language: script` with `types: [text]` to skip binary files
- `.secrets.baseline`: detect-secrets baseline with 5 SHA-pin false positives in `.pre-commit-config.yaml`
- `scorecard.yml`: add `self-scorecard` direct job with `publish_results: true` and `id-token: write`; runs `ossf/scorecard-action` without the reusable wrapper so the OIDC token `repository` claim resolves to `ByronWilliamsCPA/.github` (see ADR-001); includes SCORECARD_TOKEN guard, harden-runner, and job summary step
- `.codecov.yml`: Codecov configuration for `ByronWilliamsCPA/.github` with 80% project and 90% patch coverage targets
- `--pin-tags` mode in `scripts/update-pinned-actions.sh` to convert `@vN` tag refs to 40-character commit SHA pins. Closes #153.
- `scripts/fleet-audit-sha-pins.sh` for read-only enumeration of third-party tag/branch refs across both orgs.

### Changed

- `python-ci.yml`: remove `check-secrets` job, `sonarcloud-quality-gate` job, and 7 Codecov upload/analytics steps; use `python-sonarcloud.yml` and `python-codecov.yml` directly for those integrations
- `python-ci.yml`: replace `safety` with `uvx`-free `uv run pip-audit` for dependency vulnerability scanning (CLAUDE.md standard); add `-c pyproject.toml` flag to bandit
- `python-ci.yml`: simplify `ci-gate` from 5-job to 3-job dependency (`quality-checks`, `llm-governance`, `matrix-testing`)
- `python-supplemental-checks.yml`: replace PR-title string parsing for major/minor/patch classification with label-based detection (`major`, `minor`, `patch`, `semver:*`, `version-update:semver-*` labels) -- not spoofable via title text
- `python-pr-validation.yml`: replace 7-job implementation with single hard-fail migration stub; callers must migrate to `python-ci.yml` and `python-supplemental-checks.yml` (breaking change)
- Rename `ci-summary` to `CI Gate` in `python-ci.yml`; upgrade from passive summary to active gate that fails when required upstream jobs (`quality-checks`, `llm-governance`) fail or are cancelled; optional jobs (`sonarcloud-quality-gate`, `matrix-testing`) pass when skipped
- Rename `Security Gate` to `Security Gate Validation` in `python-security-analysis.yml` to match CI-015 branch protection context
- Rename `Validation Summary` to `Dependency & Standards Validation` in `python-pr-validation.yml` to match CI-016 branch protection context
- Align `workflow-templates/python-security-analysis.yml` job display names with renamed check context
- Replace em-dash with semicolon in `SUPPORT.md`
- Prose cleanup across 18 documentation files to remove AI-pattern language and improve plain-language clarity
- `python-scorecard.yml`: add `Warn on deprecated publish-results input` step that emits a `::warning::` annotation when a caller passes `publish-results: true`; surfaces the deprecation in CI logs so callers know to remove the now-ignored input
- `.github/workflows/pr-validation.yml`: add `Dependency & Standards Validation` job to satisfy the required branch protection check context that no workflow in this repo was previously reporting; gates on the same title-check and body-check results as `PR Validation Gate`
- `.claude/CLAUDE.md`: project-scoped Claude Code instructions with Model Selection table, RAD tagging rules, no-em-dash writing rule, and git workflow conventions (CLAUDE-001 through CLAUDE-006)
- `.claude/settings.json`: explicit allow/deny permission block scoping Claude Code operations to safe repo commands (CLAUDE-002)
- `AGENTS.md`: agent catalog and model assignment table for subagents operating in this repo (CLAUDE-003)
- `GEMINI.md`: Gemini CLI context stub with repo summary, writing rules, and branch naming convention (CLAUDE-004)
- `docs/known-vulnerabilities.md`: empty CVE baseline satisfying the OpenSSF FOUND-007 foundation check; no known vulnerabilities as of 2026-05-14
- `docs/architecture/adr-000-index.md`, `docs/architecture/adr-001-scorecard-publish-results.md`: ADR infrastructure and first decision record documenting the `publish-results: false` constraint in the reusable scorecard workflow and the plan for a direct `self-scorecard` job (FOUND-008)
- `.gitignore`: narrow `.claude/` exclusion from directory-level to specific transient subdirs so `.claude/CLAUDE.md` and `.claude/settings.json` are tracked by git
- `python-ci.yml`: add `Validate source layout` precondition step that fails fast with an actionable `::error::` block when `source-directory` or `test-directory` does not exist, replacing the previous opaque `Failed to format src: No such file or directory` failure from ruff; step uses explicit `shell: bash` and reads inputs via `env:`; behavior change for misuse cases (callers without `src/`/`tests/` now fail one step earlier with a clearer message), no breaking change for correctly configured callers
- `docs/workflows/python-ci.md`: new docs page documenting the required `src/` layout, when to use vs not use the workflow, flat-layout support via `source-directory: '.'` override, minimal usage example, and selected inputs

### Fixed

- `python-security-analysis.yml`: restore `run-safety` as a deprecated no-op input. PR #140 deleted the input outright, which made every caller still passing `run-safety:` fail at startup with the opaque "workflow file issue" error, and turned callers pinned to pre-#140 SHAs into time bombs that detonate when Renovate bumps their pin (observed in DeQA-Doc, audio-processor, llc-manager, taxdome Renovate branches; maester-tests broken outright). The input is accepted and ignored; no job reads it. Callers should still remove it from their `with:` blocks; it will be deleted again in a future major revision with a deprecation window.
- `python-security-analysis.yml`: document the caller permission contract in the usage header. The `codeql` job requests `actions: read` and `security-events: write`, and `dependency-review` requests `pull-requests: write` (the remaining jobs request only `contents: read` and `pull-requests: read`, both covered by the same grants); a caller granting less fails the whole run at startup before any job executes, with no specific error surfaced. The usage example now shows the minimum `permissions:` block a caller must grant. This undocumented contract caused months of silent `startup_failure` runs in `python-libs` and `Unify`.
- `workflow-templates/python-codecov.yml`: rename the `file:` input to `files:` in all five per-version Codecov upload steps; `codecov/codecov-action` declares only `files:` (the singular `file:` is undeclared and silently ignored by GitHub Actions), so the named coverage XML was never passed to the uploader and uploads relied on the CLI's auto-discovery; surfaced during the v7 input-compatibility review on PR #199
- `workflow-templates/python-slsa.yml`: the `provenance` job referenced the org reusable `python-slsa.yml`, which exposes only `on: workflow_dispatch` (no `workflow_call`) and so could not be loaded via `uses:`; the starter template failed for any adopter. It now calls the SLSA generator (`slsa-framework/slsa-github-generator`) directly, pinned to the v2.1.0 SHA, and scopes the `build` job to `contents: read` so it no longer inherits `id-token: write` from the top-level permissions block. The justification comment is corrected: the cause was the missing `workflow_call` trigger, not reusable-call nesting depth (GitHub permits up to four levels).
- `docs/workflows/python-fips-compatibility.md`: correct the `uses:` path in three doc examples from the single-`.github` form to the doubled-`.github` form (`ByronWilliamsCPA/.github/.github/workflows/python-fips-compatibility.yml`), matching the template path fix recorded below; the documented snippet would otherwise 404 at runtime when copied.
- `python-docs.yml`: gate the `deploy` job on the `build` job's detected state to prevent `actions/download-artifact` from failing with "artifact not found" when a caller passes `deploy-to-pages: true` from a repo without `pyproject.toml`. The build job now exposes `steps.detect.outputs.state` as a job-level output, and `deploy`'s `if:` clause requires `needs.build.outputs.state != 'skip'`. Without this guard, build succeeded in skip mode (only the skip-notice step ran; the upload-artifact step was already conditionally skipped) and `needs: build` falsely cleared deploy to run against a missing artifact (PR #171, addresses Copilot inline review)
- `python-mutation.yml`: apply the Wave 1C strengthened detect-state pattern (per #166, #170): split the prior single `Install dependencies` step into two `if:`-guarded single-line `run:` steps (`uv-locked` carries literal `--frozen`; `uv-no-lock` omits it), reject Poetry repos with an actionable error, and skip cleanly when no `pyproject.toml` is present. The skip path now emits deterministic `score=0`, `passed=true`, and `skipped=true` outputs (via a coalescing job-output expression) so downstream callers no longer receive empty strings that silently fail `passed == 'true'` conditionals; `skipped` is exposed as a new `workflow_call` output so sophisticated callers can distinguish "skipped" from "tested and passed". The nested `uv run mutmut results --json` subprocess inside the analyze step's Python heredoc now honors `--frozen` and `$NO_BUILD_FLAG`, restoring the lockfile/no-build guarantee that the other `uv run` invocations carry (PR #172)
- `python-ci.yml`: replace `DEAD_CODE_COUNT=$(echo "$VULTURE_OUTPUT" | grep -c ":" || echo "0")` with `... || true` on line 228; `grep -c PATTERN` prints `0` to stdout on no-match and exits 1, so the previous `|| echo "0"` cascade appended a second `0` to the count on the edge case where `vulture` (running with `2>&1`) emits non-finding output containing no `:` (Python traceback, env warning, UnicodeError, etc.), producing a `"0\n0"` value that rendered as a broken `**Found 0\n0 potential dead code issue(s)**` markdown line in the step summary; the common path (vulture finds dead code with `file:line:` patterns) was unaffected and remains unchanged; same family of bash subtlety as the #126 backtick bug fixed in #127; fixes #132
- `python-ci.yml`: escape backticks around `` `.vulture_whitelist.py` `` in the Vulture step's `GITHUB_STEP_SUMMARY` write (line 240); the unescaped backticks inside a double-quoted `echo` triggered bash command substitution, which tried to execute `.vulture_whitelist.py` as a command, exited 127, and failed the step under `set -e` even when callers passed `fail-on-dead-code: false`; the failure manifested as `command not found` after the dead-code check itself had already succeeded, blocking CI Gate green in every downstream caller; fixes #126
- `python-reuse.yml`: replace `uv pip install --no-build 'reuse==5.0.2'` in the SPDX generation step with a second invocation of `fsfe/reuse-action` (pinned to v6.0.0) passing `args: spdx -o reuse-spdx.spdx`; PyPI publishes only one wheel per `reuse` release (e.g., 5.0.2 cp313-only, 6.2.0 cp310-only), so the runner's `uv venv` against system CPython 3.12 found no matching wheel and `--no-build` (the S8541/S8544 mitigation from #110) forbade the sdist fallback, causing the job to fail after a successful REUSE lint; the Docker image carries `reuse` for the correct Python ABI, sidestepping the wheel mismatch without weakening the host-side `--no-build` posture; also gate `Upload SPDX artifact` on the SPDX step outcome (`steps.spdx.outcome == 'success'`), move `${{ steps.*.outcome }}` interpolations into env vars in the Summary step (workflow-injection mitigation), distinguish `success`, upload failure, `skipped`, and `failure` in the SPDX status line of the job summary, and add an `#ASSUME` comment documenting that SPDX still runs against a non-compliant tree when callers pass `fail-on-missing: false`; fixes #124
- `workflow-templates/python-fips-compatibility.yml`: correct `uses:` path from `ByronWilliamsCPA/.github/workflows/python-fips-compatibility.yml` to `ByronWilliamsCPA/.github/.github/workflows/python-fips-compatibility.yml`; the previous single-`.github` path 404'd at runtime for any consumer copying this starter template; aligns with the doubled-`.github` pattern used by all other `workflow-templates/*.yml` callers
- `workflow-templates/python-cifuzzy.yml`: tighten the `github/codeql-action/upload-sarif` SHA tag comment from `# v4` to `# v4.35.4` to match the tag that resolves to the pinned SHA `68bde559dea0fdcac2102bfdf6230c5f70eb485e`
- `python-sbom.yml`, `python-publish-pypi.yml`, `python-reuse.yml`, `python-supplemental-checks.yml`: ensure a virtual environment exists before `uv pip install --no-build` runs; `uv pip install` operates on an existing `.venv` and does not create one automatically, so the first `Install` step failed in any downstream consumer with: `error: No virtual environment found`. `python-sbom.yml` swaps the existing `uv sync --frozen` step ahead of the `cyclonedx-bom` install; the other three workflows had no `uv sync` step and add a `uv venv` step (or run-block prefix) to materialise a bare venv before the tool install; observed in `ByronWilliamsCPA/gleif` PR #37 for the sbom workflow; fixes #106
- `python-performance-regression.yml`: fix `$NO_BUILD_FLAG` reference in the `Post PR Comment` step; the flag appeared as a literal string in the PR body because the step uses `actions/github-script` (JavaScript), not bash; add `NO_BUILD_FLAG` to the step `env:` block and use `${noBuildFlag}` (via `process.env.NO_BUILD_FLAG`) in the template literal
- `python-scorecard.yml`: replace `if: ${{ secrets.SCORECARD_TOKEN == '' }}` guard with an env-var + shell check pattern (`[ -z "$HAS_SCORECARD_TOKEN" ]`); direct secret comparison in `if:` expressions is unreliable in GitHub Actions (runner issue #520) because secrets are redacted before expression evaluation
- `python-compatibility.yml`: add `shell: bash` to the `Install dependencies` step to prevent silent failure on Windows matrix legs where the default shell is PowerShell and `$NO_BUILD_FLAG` expands to nothing
- `python-slsa.yml`, `python-standard-stack.yml`, `scorecard.yml`, `security-analysis.yml`: remove `timeout-minutes` from 6 reusable-workflow-call jobs (`provenance`, `ci`, `security`, `sbom`, `scorecard`); GitHub Actions disallows `timeout-minutes` on jobs that use `uses:`, causing actionlint CI failure
- `python-scorecard.yml`: hard-code `publish_results: false` in the `ossf/scorecard-action` step and remove `id-token: write` from the workflow permissions; the OIDC token `repository` claim resolves to the `.github` org repo when the workflow runs as a reusable callee, causing scorecard-action to publish to the wrong repository and error; the `publish-results` input is retained for backwards compatibility but is now deprecated and always treated as false; SARIF upload to the Security tab is unaffected
- `scorecard.yml`: remove `publish-results: true` and `id-token: write` from the `.github` org repo's own scorecard caller to align with the reusable workflow fix
- `workflow-templates/python-scorecard.yml`: remove `id-token: write` from top-level and job-level permissions and remove `publish-results: true` from the `with:` block; aligns the starter template with the reusable workflow fix so new repos generated from this template get the correct permission set
- `python-compatibility.yml`: move `# shellcheck disable=SC1033,...` directives from YAML-level comments into the `run: |` block body for the Ubuntu and macOS system-deps steps; shellcheck only processes content inside the run block, so YAML-level disable comments were silently ignored, causing the self-test CI to fail on shellcheck SC1073/SC1033/SC1050/SC1072/SC1140
- `python-compatibility.yml`: extract package-name regex into a `pkg_pattern` variable for the Ubuntu and macOS system-deps steps; shellcheck cannot parse bracket-class regex (`[a-zA-Z0-9_\-\. ]`) inline in `[[ =~ ]]` expressions and reports SC1073/SC1033/SC1050/SC1072/SC1140; using an unquoted variable reference causes shellcheck to treat the value as an opaque string and skip regex parsing; fixes pre-existing self-test CI failure introduced in #77
- `python-publish-pypi.yml`: install `pip-audit==2.10.0` and `bandit[toml]==1.9.4` via `uv pip install --no-build` and invoke them directly; an earlier approach using `uv run --with` was superseded when SonarCloud S8541 flagged it for arbitrary build-script execution risk; see the Security section for the current remediation
- Fix stale `williaby` org reference in usage example comments for `python-fuzzing.yml`, `python-performance-regression.yml`, and `python-qlty-coverage.yml`
- Add `timeout-minutes: 5` to `build-matrix` and `compatibility-summary` jobs in `python-compatibility.yml`
- Add `timeout-minutes: 5` to `check-configuration` jobs in `python-sonarcloud.yml` and `python-qlty-coverage.yml`
- `scripts/update-pinned-actions.sh`: `usage()` function now exits with code 1 instead of 0 on invalid usage
- `.claude/settings.json`: replace broad `Bash(git *)` allow entry with 21 explicit subcommand entries (`git status`, `git diff`, `git add`, `git commit`, `git log`, `git fetch`, `git pull`, `git branch`, `git stash`, `git show`, `git rev-parse`, `git merge-base`, `git worktree`, `git tag`, `git describe`, `git blame`, `git ls-files`, `git remote`, `git config`, `git rebase`, `git apply`) to eliminate allow/deny ordering ambiguity reported in Claude Code bug #26276
- `.claude/settings.json`: replace broad `Bash(gh pr *)` allow entry with four read-only subcommands (`gh pr view*`, `gh pr list*`, `gh pr checks*`, `gh pr diff*`) to prevent unintended `gh pr merge`, `gh pr close`, and `gh pr create` operations
- `.claude/settings.json`: remove unbounded `Write(*.json)` and `Edit(*.json)` allow entries; all legitimate JSON write targets are already covered by the path-scoped `.github/**`, `docs/**`, and `.claude/**` patterns
- `.claude/settings.json`: add wildcard-middle deny patterns for mutating HTTP methods (`Bash(gh api * -X POST*)`, `Bash(gh api * --method POST*)`, `Bash(gh api * -X PUT*)`, `Bash(gh api * --method PUT*)`, `Bash(gh api * -X DELETE*)`, `Bash(gh api * --method DELETE*)`, `Bash(gh api * -X PATCH*)`, `Bash(gh api * --method PATCH*)`) to block flag orderings where the method flag appears after the endpoint URL; existing prefix-only patterns (e.g. `Bash(gh api -X POST*)`) are retained to cover the flag-first ordering
- `.claude/settings.json`: add `Bash(rm -fr*)` deny entry to block the `-fr` flag-order variant not covered by the existing `Bash(rm -r*)` and `Bash(rm -f*)` entries
- `.claude/settings.json`: `Write(.claude/**)` and `Edit(.claude/**)` intentionally kept broad to allow transient writes to gitignore'd subdirectories (worktree state, tool caches); these paths are excluded from the repo via `.gitignore`
- `.gitignore`: replace 8 enumerated `.claude/<subdir>/` exclusion entries with a catch-all `.claude/*` plus negations for `!.claude/CLAUDE.md` and `!.claude/settings.json`; new repos and new transient subdirs are excluded automatically without requiring manual `.gitignore` updates
- `.github/workflows/pr-validation.yml`, `USAGE_EXAMPLES.md`, `docs/audits/2026-05-01-security-audit.md`: replace em-dash characters with colons and commas in error messages, list bullets, and documentation prose; resolves `no-em-dash` pre-commit hook violations (CLAUDE-007)
- Rename org identity from `williaby` to `ByronWilliamsCPA` across 19 community health, documentation, and example files: `CODEOWNERS`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `FUNDING.yml`, `GOVERNANCE.md`, `ISSUE_TEMPLATE/config.yml`, `QLTY_INTEGRATION.md`, `README.md`, `REUSE.toml`, `SUPPORT.md`, `pull_request_template.md`, `profile/README.md`, and seven workflow documentation and example files; updates all GitHub URLs, workflow `uses:` references, and contact pointers; extends copyright year to `2025-2026`
- `scripts/fleet-audit-sha-pins.sh`: bump `gh repo list --limit` from 200 to 1000 and warn when the result saturates the limit, so a fleet that grows beyond the bound surfaces an audible WARN instead of silently truncating

### Fixed

- `scripts/fleet-audit-sha-pins.sh`: distinguish legitimate HTTP 404 (no workflows directory) from real API failures (rate limit, 5xx, auth loss); real failures now emit a `repo,error` sentinel row and a stderr WARN line instead of silently appearing as `repo,0`. The 404 discriminator now requires the exact `(HTTP 404)` parenthesized form so an upstream 5xx response containing the substring "Not Found" cannot be misclassified as a missing resource. Replaces the regex-based `SKIP_OWNERS` check with a literal `case` match so operator-supplied values containing regex metacharacters (e.g., `.*`) cannot silently classify every owner as skipped. Adds a stderr WARN when a per-file 404 occurs mid-iteration (the directory listing succeeded but the specific file fetch returned 404, indicating a race or scope mismatch). Replaces the silent `|| true` masking on the base64 decode with explicit rc handling that propagates decode failures to the `repo,error` sentinel. Addresses the silent-failure and regex-injection findings from the PR #175 follow-up review.
- `scripts/update-pinned-actions.sh`: `extract_tag_pins` and `extract_branch_pins` now accept refs that carry an inline `# comment` (e.g., `actions/checkout@v4  # stable`); the converter previously required the ref to be the last non-whitespace content on the line, leaving inline-annotated refs as lingering audit violations. The sed substitution in `--pin-tags --apply` now spans to end-of-line so any pre-existing inline comment is replaced cleanly by the new `# <tag>` comment. Escapes sed-replacement metacharacters (`\`, `&`, `|`) in the resolved tag name AND sed-pattern metacharacters in `current_tag` and `full_action` before splicing into the substitution; a semver `.` in `current_tag` no longer matches arbitrary characters and tags containing the sed delimiter `|` no longer terminate the pattern field. Replaces the regex-based `--owner-allowlist` filter in both extractors with an awk literal-string lookup, eliminating the regex-injection vector where `--owner-allowlist '.*'` would silently classify every action as first-party. Replaces the `{ pipeline; } || true` wrappers in both extractors with explicit grep rc handling so a real failure (rc>=2: unreadable directory, permission denied) surfaces as a stderr WARN and a non-zero return instead of a silent empty result. Replaces the two-call `resolve_tag_sha` pattern with a single composite-jq fetch, removing the race window where a force-push or rate-limit hit between two fetches of the same ref could return disagreeing values. Makes the EXIT trap BSD-compatible by using `${VAR:+"$VAR"}` so `rm -f` never receives an empty-string argument on macOS. Hoists the `CHANGE_LOG` temp file and its cleanup trap to script scope so `pin_tags_main` no longer relies on a function-local `RETURN` trap; both extractor pipelines tolerate zero matches under `set -euo pipefail` via the new rc-aware path.
- `tests/update-pinned-actions.bats`, `tests/fleet-audit-sha-pins.bats`: add eight new test cases covering the hardening above. The five from the original PR #175 follow-up commit (inline-comment conversion, custom `--owner-allowlist`, two-step annotated-tag dereferencing, audit emits `repo,error` on non-404 failure, audit treats 404 on the workflows directory as a legitimate zero) are joined by three regression-vector tests: sed-escape of `&` and `|` characters in tag-name comments, `--skip-owners` with regex metacharacters still counts violations, and mixed-success inner-loop (one workflow file fetches OK, a second fails, repo row flips to `error` not a partial numeric count).
- `scripts/update-pinned-actions.sh`: `resolve_tag_sha` now validates that the `gh api` composite jq response contains non-empty, non-`"null"` values for `.object.type` and `.object.sha`. The previous code accepted the literal string `"null"` (emitted by `jq -r` for missing fields) as a successful resolution, which produced patterns like `actions/checkout@null` that the caller wrote into the workflow file. The same guard now also fires after the second annotated-tag dereferencing call. Action refs that fail validation are marked SKIPPED rather than written with a malformed SHA.
- `tests/fleet-audit-sha-pins.bats`, `tests/update-pinned-actions.bats`: add nine more regression-vector tests guarding the Suggested-tier fixes. fleet-audit gains: REPO_LIMIT saturation WARN with env-overridable REPO_LIMIT, STRICT_AUDIT=1 fail-closed on saturation, STRICT_AUDIT=1 fail-closed on per-repo error, STRICT_AUDIT=1 clean-run regression guard, SKIP_OWNERS edge cases (single value, empty, double internal commas). update-pinned-actions gains: extract_branch_pins reports comment-annotated branch refs, --pin-tags --apply succeeds with only-first-party fixtures, --pin-tags --apply skips when annotated-tag dereferencing returns missing `.object.sha`.
- `scripts/fleet-audit-sha-pins.sh`: workflows-listing failure path now sets `audit_incomplete=true` before continuing, matching the per-file-fetch error path. The previous code emitted a `repo,error` sentinel but left the flag unset, so `STRICT_AUDIT=1` could exit 0 even when error rows were present. Verified by the new `STRICT_AUDIT=1 exits non-zero on workflows-listing failure` regression test. (Critical from the PR #177 self-review.)
- `.github/workflows/shell-tests.yml`: bats runner now discovers all `tests/*.bats` files via `find ... -print0 | xargs -0`. Previously it named only `tests/update-pinned-actions.bats`, so the 13 cases in `tests/fleet-audit-sha-pins.bats` (including the STRICT_AUDIT and REPO_LIMIT regression cases added in PR #176 and PR #177) never ran in CI. (Critical from the PR #177 self-review.)
- `scripts/fleet-audit-sha-pins.sh`: `gh repo list` invocation now captures stdout to a temp file rather than reading through process substitution, so the command's exit code surfaces. An auth-loss or rate-limit hit during enumeration now flags the audit as incomplete and emits a stderr WARN; previously the failure was discarded and the org silently contributed zero rows.
- `scripts/fleet-audit-sha-pins.sh`: validate `REPO_LIMIT` as a positive integer up front and exit 1 with a clear error message when it is empty, zero, negative, or non-numeric. Previously a bad value would crash mid-loop inside `[[ ... -eq $REPO_LIMIT ]]` under `set -euo pipefail`.
- `scripts/update-pinned-actions.sh`: `resolve_tag_sha` null guards now emit a stderr WARN before returning empty, so operators can distinguish a malformed GitHub API response from a missing tag. The action is still marked SKIPPED; only the diagnostic surface changes.
- `scripts/fleet-audit-sha-pins.sh`: strip trailing CR from each line before regex matching in the violation counter, so workflow files checked out on Windows or proxied through CRLF-normalizing intermediaries no longer leak `\r` into `BASH_REMATCH[4]` and inflate violation counts.

### Security

- Phase 1 security remediation across four reusable workflows (PR #117):
  - `python-qlty-coverage.yml`: move `${{ github.event.repository.name }}` and `${{ github.repository_owner }}` into the step `env:` block in the Coverage Upload Summary step; the values are now referenced as `$REPO_NAME` and `$REPO_OWNER` instead of being interpolated as raw text inside the shell `run:` body
  - `python-fips-compatibility.yml`: add allowlist regex validation for the `script-path` input before any file or execution step; rejects absolute paths, `..` traversal, and any characters outside `[a-zA-Z0-9_./-]`; requires a `.py` extension; additionally resolve the path via `realpath -e` when the file exists and confirm the canonical target stays inside `$GITHUB_WORKSPACE`, blocking symlink-escape attempts that bypass the regex
  - `python-performance-regression.yml`: same allowlist regex applied to the `benchmark-script` input in the Validate Benchmark Script step, plus the same `realpath -e` workspace-containment check
  - `python-security-analysis.yml`: remove `|| true` from the Bandit Static Analysis step so real findings fail the job; collapse the duplicate fail-only invocation into a single call that writes the JSON report and propagates the exit code; apply the same fix to the Safety Vulnerability Scan step (remove `|| true` from the JSON-producing call and drop the redundant fail-only invocation); false positives should be handled via `.bandit` config or inline `# nosec` for Bandit, and via Safety's ignore mechanism or a policy file for Safety, not exit-code suppression
- `python-security-analysis.yml`: `security-gate` job `harden-runner` `egress-policy` remains `audit`; an attempt in #121 to set it to `block` was reverted in #136 because `step-security/harden-runner@v2.19.2` with `egress-policy: block` and no `allowed-endpoints` configuration fails at workflow load time, producing `startup_failure` in every consumer repo's Security Analysis run before any job is materialized (observed in `ByronWilliamsCPA/fragrance-rater` PR #22 and `ByronWilliamsCPA/llc-manager` main); the `security-gate` job has no outbound network calls so `block` remains the correct least-privilege target, but the proper fix is `egress-policy: block` paired with an explicit `allowed-endpoints` allowlist (or `allowed-endpoints: ""`), not `block` alone; the other jobs (`codeql`, `dependency-review`, `python-security`, `osv-scanner`) retain `egress-policy: audit` because they perform legitimate network operations (dependency fetch, CodeQL upload, OSV database queries); relates to #116
- `.pre-commit-config.yaml`: upgrade TruffleHog from `repo: local` with a pinned system binary to `repo: https://github.com/trufflesecurity/trufflehog` at SHA `05cccb53bc9e13bc6d17997db5a6bcc3df44bf2f` (v3.92.3); upstream repo is the recommended distribution channel; adds `scorecard.yml` warning about the `SCORECARD_TOKEN` scope requirement
- Remediate SonarCloud S7630 script injection in 9 workflow files: move all `${{ inputs.* }}` references used in `run:` shell bodies to `env:` blocks; affects `python-ci.yml`, `python-compatibility.yml`, `python-docs.yml`, `python-mutation.yml`, `python-publish-pypi.yml`, `python-release.yml`, `python-sbom.yml`, `python-sonarcloud.yml`, `python-performance-regression.yml`
- Remediate SonarCloud S8233/S8264 permission over-grant in 14 workflow files: move workflow-level `permissions:` blocks to per-job scope to enforce least-privilege; `id-token: write` and `pages: write` grants preserved at per-job level where required
- Remediate SonarCloud S8541/S8544 in 7 workflow files: add `--frozen --no-build` to `uv sync` and `uv pip install` commands; add `--only-binary :all:` to `pip install cyclonedx-bom==7.3.0` (`python-sbom.yml`, `python-release.yml`) and `pip install twine==6.2.0` (`python-publish-pypi.yml`)
- Remediate SonarCloud S6506 TLS enforcement: add `--proto '=https' --tlsv1.2` to all `curl` invocations in `sync_org_files.sh` (including the per-file download loop at line 67 that was missed in the initial remediation) and `self-test.yml`
- Remediate SonarCloud S6573 glob safety: replace `sha256sum *` with `sha256sum ./*` in `self-test.yml`
- Fix CodeQL code injection in `python-container-security.yml`: move `${{ steps.check-dockerfile.outputs.exists }}` from `run:` shell body to `env:` block as `EXISTS`
- Fix shell injection via unquoted `$EXTRAS` expansion in `python-sonarcloud.yml` and `python-performance-regression.yml`: replace string-splitting pattern with bash array (`EXTRA_ARGS=()` / `"${EXTRA_ARGS[@]}"`) so each extra name is a distinct quoted argument
- Pin loose version constraints: `mutmut>=2.0.0` to `mutmut==2.5.1` in `python-mutation.yml`; `reuse>=5.0` to `reuse==5.0.2` in `python-reuse.yml`
- `python-publish-pypi.yml`, `python-reuse.yml`: remediate SonarCloud S8541 and S8544 in tool install steps; `uv run --with pip-audit==2.10.0` and `uv run --with bandit[toml]==1.9.4` flagged S8541 for executing arbitrary build scripts from source distributions; `pip install --only-binary :all: reuse==5.0.2` flagged S8544 for unlocked transitive dependencies; replace with `uv pip install --no-build 'pkg==version'` plus direct invocation; add conditional `astral-sh/setup-uv` step to `python-reuse.yml` so `uv` is available when `generate-spdx: true`
- Fix script injection vulnerability in `python-codecov.yml`: move `inputs.coverage-files` to env var before shell use (SonarCloud S7630)
- Pin `slsa-framework/slsa-github-generator` to full commit SHA in `python-slsa.yml` (SonarCloud S7637)
- Swept consumer repos to pin third-party GitHub Actions by commit SHA. Defends against retroactive tag-pointer manipulation (CVE-2025-30066 class). Per-repo PRs filed; CI-060 promoted to `severity: important` in the standards manifest after sweep completes.

## [2026-04-13]

### Fixed

- LLM governance: replace `fromJSON` with direct numeric comparison for `critical_tags`
- LLM governance: only block PRs on `#CRITICAL` tags; demote `#ASSUME` to warning
- Security: add `pull-requests: read` permission to detect-changes job
- CI: move `fromJSON` to outer level in matrix strategy ternary

## [2026-04-10]

### Changed

- Update action pins ahead of Node.js 20 deprecation deadlines

### Fixed

- SBOM: use exact filename for `upload-artifact` path
- SBOM: resolve `upload-artifact` path via `github.workspace` context
- SBOM: downgrade `upload-artifact` to v4.5.0 to fix glob resolver
- SBOM: anchor SBOM output path to `GITHUB_WORKSPACE`
- SBOM: repair silent generation failure in `python-sbom` workflow

## [2026-04-05]

### Added

- Trivy `.trivyignore` file support in container security workflow
- Harbor registry setup documentation

## [2025-11-23]

### Added

- Initial reusable workflow library for Python projects
- Workflows: CI, PR validation, coverage upload, SLSA provenance, SBOM, security analysis, SonarCloud, ScoreCard, release, publish to PyPI
- Shared community health files: SECURITY.md, CONTRIBUTING.md, SUPPORT.md, issue templates

[Unreleased]: https://github.com/ByronWilliamsCPA/.github/compare/2026-04-13...HEAD
[2026-04-13]: https://github.com/ByronWilliamsCPA/.github/compare/2026-04-10...2026-04-13
[2026-04-10]: https://github.com/ByronWilliamsCPA/.github/compare/2026-04-05...2026-04-10
[2026-04-05]: https://github.com/ByronWilliamsCPA/.github/compare/2025-11-23...2026-04-05
[2025-11-23]: https://github.com/ByronWilliamsCPA/.github/releases/tag/2025-11-23
