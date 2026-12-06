# Centralized Community Health Files

[![CI Status](https://github.com/ByronWilliamsCPA/.github/actions/workflows/shell-tests.yml/badge.svg?branch=main)](https://github.com/ByronWilliamsCPA/.github/actions/workflows/shell-tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](https://www.contributor-covenant.org/version/2/1/code_of_conduct/)
[![GitHub last commit](https://img.shields.io/github/last-commit/ByronWilliamsCPA/.github/main)](https://github.com/ByronWilliamsCPA/.github/commits/main)

This repository serves two purposes for the `ByronWilliamsCPA` GitHub organization: it provides shared community-health files that automatically apply to all public repositories, and it hosts centralized reusable GitHub Actions workflows for Python projects. Both live here to keep org-level governance in one place.

## Included Files

- [`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md)
  Defines expected contributor behavior and enforcement procedures.

- [`SECURITY.md`](./SECURITY.md)
  Describes our vulnerability-reporting process, supported versions, and
- response timelines.

- [`CONTRIBUTING.md`](./CONTRIBUTING.md)
  Guides contributors through issue filing, pull-request workflow, DCO sign-off,
   and local setup.

- [`SUPPORT.md`](./SUPPORT.md)
  Outlines support channels, prerequisites, SLAs, and community contributions.

- [`GOVERNANCE.md`](./GOVERNANCE.md)
  Describes project roles, decision-making processes, and how governance can evolve.

- [`CODEOWNERS`](./CODEOWNERS)
  Assigns default and path-specific code owners organization-wide.

- [`FUNDING.yml`](./FUNDING.yml)
  Indicates our solo-practitioner stance and points to non-financial
  contribution paths.

- `.github/ISSUE_TEMPLATE/bug.yml`
  Structured template for filing bug reports.

- `.github/ISSUE_TEMPLATE/feature.yml`
  Structured template for proposing new features.

- `.github/ISSUE_TEMPLATE/config.yml`
  Configuration for issue template chooser and external links.

- [`pull_request_template.md`](./pull_request_template.md)
  Standard template for pull request descriptions.

- [`dependabot.yml`](./dependabot.yml)
  Automated dependency update configuration for multiple ecosystems.

- [`LICENSE`](./LICENSE)
  MIT License for organization projects.

## Reusable Workflows

The `.github/workflows/` directory contains centralized, reusable GitHub Actions workflows that can be called from any Python repository. Most workflows are zero-config or lightly configured via inputs. A few -- SonarCloud, Qlty Coverage, and Fuzzing -- require an account and project setup on the respective platform before use.

### Prerequisites

Calling repos must provide:

- `pyproject.toml` at the repo root -- used by Ruff, BasedPyright, pytest, and coverage tools to read project configuration
- A `[tool.pytest.ini_options]` section (or equivalent `pytest.ini`) with `testpaths` configured
- Any workflow-specific secrets set at the org or repo level:

| Workflow | Required secret(s) |
| --- | --- |
| Python CI | `CODECOV_TOKEN` (optional, for coverage upload) |
| SonarCloud | `SONAR_TOKEN` + external SonarCloud project setup |
| OpenSSF Scorecard | `SCORECARD_TOKEN` (for scheduled publish runs) |
| PyPI Publishing | None -- uses OIDC trusted publishing |
| Qlty Coverage | `QLTY_COVERAGE_TOKEN` + `qlty.toml` in calling repo |

### Available Workflows

- **[Python CI](USAGE_EXAMPLES.md#python-ci)** (`python-ci.yml`) - Comprehensive CI with testing, linting, type checking across multiple Python versions
- **[PyPI Publishing](USAGE_EXAMPLES.md#pypi-publishing)** (`python-publish-pypi.yml`) - OIDC-authenticated publishing (no secrets!)
- **[Security Analysis](USAGE_EXAMPLES.md#security-analysis)** (`python-security-analysis.yml`) - Bandit, OSV Scanner
- **[Fuzzing](docs/workflows/python-fuzzing.md)** (`python-fuzzing.yml`) - ClusterFuzzLite continuous fuzzing for security vulnerabilities
- **[Performance Regression](docs/workflows/python-performance-regression.md)** (`python-performance-regression.yml`) - Automated performance testing with baseline comparison
- **[SonarCloud](docs/workflows/python-sonarcloud.md)** (`python-sonarcloud.yml`) - Code quality and security analysis with SonarCloud
- **[Qlty Coverage](docs/workflows/python-qlty-coverage.md)** (`python-qlty-coverage.yml`) - Coverage tracking with Qlty Cloud
- **[Documentation](USAGE_EXAMPLES.md#documentation)** (`python-docs.yml`) - MkDocs build and GitHub Pages deployment; callers grant `contents: read`, `pages: write`, `id-token: write`
- **[Documentation Build](docs/workflows/python-docs.md)** (`python-docs-build.yml`) - Build-only MkDocs validation for callers that grant only `contents: read`
- **[Releases](USAGE_EXAMPLES.md#releases)** (`python-release.yml`) - Signed releases with SLSA provenance and SBOM
- **[Codecov Coverage Upload](.github/workflows/python-codecov.yml)** (`python-codecov.yml`) - Securely uploads coverage reports to Codecov without re-running tests
- **[Compatibility Testing](.github/workflows/python-compatibility.yml)** (`python-compatibility.yml`) - Matrix testing across Python versions and operating systems
- **[Container Security](docs/workflows/python-container-security.md)** (`python-container-security.yml`) - Trivy container image scanning and Hadolint Dockerfile linting
- **[Container CVE Revisit Tracker](docs/workflows/python-container-revisit.md)** (`python-container-revisit.yml`) - Weekly tracker holding unfixed container CVEs to a revisit deadline
- **[Docker Build](.github/workflows/python-docker.yml)** (`python-docker.yml`) - Multi-platform Docker image builds with GHCR publishing
- **[FIPS Compatibility](docs/workflows/python-fips-compatibility.md)** (`python-fips-compatibility.yml`) - FIPS 140-2/140-3 compliance checks for code and dependencies
- **[Mutation Testing](.github/workflows/python-mutation.yml)** (`python-mutation.yml`) - Validates test suite effectiveness using mutmut mutation testing
- **[REUSE Compliance](.github/workflows/python-reuse.yml)** (`python-reuse.yml`) - FSFE REUSE 3.0 license and copyright compliance
- **[SBOM](.github/workflows/python-sbom.yml)** (`python-sbom.yml`) - Software Bill of Materials generation and dependency vulnerability scanning
- **[Snyk](docs/workflows/python-snyk.md)** (`python-snyk.yml`) - Snyk AI-code-security layer: Code/SAST, advisory OSS cross-check, AI-BOM
- **[Snyk IaC](docs/workflows/python-snyk-iac.md)** (`python-snyk-iac.yml`) - Snyk IaC scanning: Terraform, Kubernetes, and Docker Compose
- **[OpenSSF Scorecard](.github/workflows/python-scorecard.yml)** (`python-scorecard.yml`) - Repository security health scoring via OpenSSF Scorecard
- **[Supplemental Checks](.github/workflows/python-supplemental-checks.yml)** (`python-supplemental-checks.yml`) - Optional PR checks including link validation and Conventional Commit PR-title linting (the changelog is generated at release by python-semantic-release, not enforced per-PR; `enable-changelog-check` is a deprecated no-op)
- **[Standard Stack](.github/workflows/python-standard-stack.yml)** (`python-standard-stack.yml`) - Bundled standard checks for typical Python repositories
- **[Pre-commit](.github/workflows/python-precommit.yml)** (`python-precommit.yml`) - Runs pre-commit hooks as a reusable workflow
- **[SLSA Provenance](.github/workflows/python-slsa.yml)** (`python-slsa.yml`) - SLSA build provenance attestation for release artifacts
- **[PR Validation](.github/workflows/python-pr-validation.yml)** (`python-pr-validation.yml`) - Deprecated; migrate to `python-ci.yml`

### Other Reusable Workflows

Not part of the `python-*` naming convention above, but also `workflow_call` reusable
workflows any repo can call directly:

- **[Claude Baseline Review](docs/workflows/claude-baseline-review.md)** (`claude-baseline-review.yml`) - Tier 0 automated PR triage: classifies, spot-checks, and posts an advisory `BASELINE-OK`/`ESCALATE` verdict
- **[Supply Chain: Mirror Verify](docs/workflows/supply-chain-mirror-verify.md)** (`supply-chain-mirror-verify.yml`) - Resolves and signature-verifies an upstream image digest before promotion
- **[Supply Chain: Build Verify](docs/workflows/supply-chain-build-verify.md)** (`supply-chain-build-verify.yml`) - Validates digest-pinned bases and builds a no-push local image before promotion
- **[Supply Chain: Promote Core](docs/workflows/supply-chain-promote-core.md)** (`supply-chain-promote-core.yml`) - Shared scan, publish, sign, and lock-update chokepoint for both promotion paths
- **[Supply Chain: Consume Verify](docs/workflows/supply-chain-consume-verify.md)** (`supply-chain-consume-verify.yml`) - Deploy-time gate verifying an image's approved-lock entry and signer identity

### Key Features

✅ **Security Hardened** - All actions pinned to commit SHAs
✅ **Minimal Permissions** - Principle of least privilege
✅ **Network Monitoring** - harden-runner on all jobs
✅ **OIDC Authentication** - No stored secrets for PyPI
✅ **Customizable** - Extensive input parameters
✅ **Qlty Integration** - Automated code quality checks (see below)

### Quick Start

```yaml
# .github/workflows/ci.yml in your Python repo
name: CI
on: [push, pull_request]

jobs:
  ci:
    uses: ByronWilliamsCPA/.github/.github/workflows/python-ci.yml@d5cf99101d4150ae5832d154cb42993705a09e31 # v7.0.1
    with:
      python-versions: '["3.11", "3.12"]'
    secrets:
      CODECOV_TOKEN: ${{ secrets.CODECOV_TOKEN }}
```

### Documentation

- **[USAGE_EXAMPLES.md](USAGE_EXAMPLES.md)** - Detailed usage examples
- **[docs/python-versions.md](docs/python-versions.md)** - Python version policy (single source of truth, enforced in CI)
- **[docs/integrations/qlty-cloud.md](docs/integrations/qlty-cloud.md)** - Qlty Cloud integration guide
- **[docs/architecture/adr-000-index.md](docs/architecture/adr-000-index.md)** - Architecture Decision Records index
- **[docs/workflows/](docs/workflows/)** - Workflow-specific documentation
- **[docs/migration/](docs/migration/)** - Step-by-step migration guides
- **[examples/](examples/)** - Ready-to-use workflow examples

---

## Qlty Cloud Integration

Qlty Cloud provides centralized code quality management across all repositories. See [docs/integrations/qlty-cloud.md](docs/integrations/qlty-cloud.md) for setup guide.

## How It Works

All of these files live in the `.github/` directory at the **organization**
level, so they automatically apply to every public repository (unless
overridden by a repo-specific copy).

## Getting Started

**To use the reusable workflows in your Python project**, reference them directly by name -- no fork or clone needed:

```yaml
uses: ByronWilliamsCPA/.github/.github/workflows/python-ci.yml@d5cf99101d4150ae5832d154cb42993705a09e31 # v7.0.1
```

See [USAGE_EXAMPLES.md](USAGE_EXAMPLES.md) for full examples and all available input parameters. See the [Prerequisites](#prerequisites) section above for what your repo must provide.

**To override a community health file** for a specific repo, copy the relevant file into that repo’s root or `.github/` folder. GitHub uses the repo-level copy when one exists.

**To improve or extend the workflow templates or community health files**, open a pull request against this repository. Merged changes apply org-wide automatically.

_Last updated: April 30, 2026_
