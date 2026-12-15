# Inventory service

A small HTTP API for stock items, used as the target repository of the kfactory proof of
concept. Standard library `http.server`, one third-party dependency (`markdown`, which renders
each item's notes to HTML).

| Method and path | What it does |
|---|---|
| `GET /healthz` | `{"status": "ok"}` |
| `GET /items` | every item, sorted by sku |
| `GET /items/<sku>` | one item, with `notes_html` rendered from its Markdown `notes` |
| `POST /items` | create (201) or replace (200) an item; needs the `X-Api-Key` header |

Item: `{"sku": "BOLT-M6", "name": "Hex bolt M6x20", "quantity": 240, "notes": "Markdown"}`.
Writes are refused unless `INVENTORY_API_KEY` is set.

## Run and test

```
python -m pip install -r requirements.txt
python -m unittest discover -v
INVENTORY_API_KEY=dev-key python -m app          # listens on PORT, default 8080
curl -s localhost:8080/items/BOLT-M6
curl -s -X POST localhost:8080/items -H 'X-Api-Key: dev-key' \
  -d '{"sku": "WASHER-M6", "name": "Washer M6", "quantity": 100}'
```

The chart in `deploy/` needs `image.tag`; `host` adds an HTTPRoute on the Gateway named in
`gateway`. Example: `helm template pr-7 deploy/ --set image.tag=<sha> --set host=pr-7.preview.example`.

## Workflows

- `.github/workflows/ci.yaml`, on pull requests and pushes to `main`:
  - `tests`: unit tests
  - `image`: builds and pushes `ghcr.io/<owner>/<repo>:<sha>`; on a pull request the sha is the
    pull request head commit
  - `ci`: passes only when `tests` and `image` both succeeded
  - `security-scan`: pip-audit against OSV, TruffleHog secret scan, Bandit, and kube-linter on
    `helm template deploy/`
- `.github/workflows/release.yaml`, on pushes to `main`: publishes the image as `latest` and as
  `<YYYYMMDD>-<short sha>`.

## Trying the factory

The spec gate asks for missing details or records acceptance criteria before the author
starts. The verifier writes and runs its own tests of each passing head, and the security
and docs reviewers check it.
Follow the [live acceptance guide](docs/live-acceptance.md) in a disposable installation.
The [sample dependency issue](docs/sample-issues.md) is historical. The repository already
pins `markdown==3.8.1`.

## Settings a person must configure on GitHub

Before the first push, replace the placeholders: `image.repository` in `deploy/values.yaml`
(`ghcr.io/<owner>/<repo>`, lowercase; previews pull from it) and `@OWNER/maintainers` in
`CODEOWNERS`.

Branch protection (or a ruleset) on `main`:

- Require a pull request before merging, with **1 approval**.
- **Require review from Code Owners** (see `CODEOWNERS`; replace the placeholder owner first).
- Require status checks to pass: **`ci`**, **`security-scan`**, **`kfactory/gate`**.
  `ci` and `security-scan` appear in the list after the workflow has run once.
  `kfactory/gate` is set by the factory once its reviews and checks are in. It stays red when the
  factory hands over a change it could not get to pass (the round limit): merging that needs the
  author to push again or an administrator to bypass the check.
- Allow GitHub Actions to create packages: the workflow pushes with its own `GITHUB_TOKEN`.
  Make the package public so the preview cluster needs no pull secret.

Also create the labels `kfactory`, `kfactory:needs-info`, `kfactory:ready`,
`kfactory:needs-human` and `preview`.

## What has been checked

Unit tests: 19 in `tests/` (`python -m unittest discover -v`); the two added with the
boolean-quantity validation fix were reviewed but not run locally. `helm lint` and
`helm template` run locally. Bandit 1.9.4 and pip-audit 2.10.1 were run locally against this
tree. The workflows, the image build, kube-linter and TruffleHog have not run: they run for
the first time when this repository is on GitHub.

Not verified until then:

- That the check runs are named exactly `ci` and `security-scan` in the branch protection list
  (GitHub names a check run after the job's `name:`; there is no matrix to add a suffix).
- That kube-linter 0.8.3's default checks pass on the rendered chart (the chart was written
  against its list of default checks, but kube-linter was not run locally).
- The Docker image build (no Docker was used here).

## Sources read

Pinned versions are the latest on each project's releases page on 14 December 2026.

- GitHub: issue forms syntax and form schema; workflow syntax for `jobs.<id>.name` and
  `jobs.<id>.needs`; troubleshooting required status checks (skipped jobs report success).
- READMEs and `action.yml` at the pinned tag of: actions/checkout v7.0.1, actions/setup-python
  v7.1.0, docker/login-action v4.8.0, docker/setup-buildx-action v4.4.1,
  docker/build-push-action v7.4.0, docker/metadata-action v6.2.0, trufflesecurity/trufflehog
  v3.100.1, stackrox/kube-linter-action v1.0.7 (kube-linter v0.8.3 and its generated list of
  checks), azure/setup-helm v5.1.0 (Helm v4.3.3).
- Read and not used: PyCQA/bandit-action v1.0.1 ends its scan with `|| true` and only uploads
  SARIF, so it never fails the job; pypa/gh-action-pip-audit v1.1.0 installs pip-audit
  `~= 2.0`, not a fixed version. Both tools run from PyPI instead, pinned: Bandit 1.9.4 and
  pip-audit 2.10.1.
- Python-Markdown release notes (3.0 for escaping raw HTML; 3.8 and 3.8.1).
- The advisory for the pinned dependency: see `docs/sample-issues.md`.

Actions are pinned by exact version tag, not by commit sha. Tags can be moved by their owners;
pinning by sha is the stricter option and was not done here.
