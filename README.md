# Inventory service

A small HTTP API for stock items, used as the target repository of the kfactory proof of
concept. Standard library `http.server`, one third-party dependency (`markdown`, which renders
each item's notes to HTML).

| Method and path | What it does |
|---|---|
| `GET /healthz` | `{"status": "ok"}` |
| `GET /items` | every item, sorted by sku, each with `low_stock` |
| `GET /items/<sku>` | one item, with `notes_html` rendered from its Markdown `notes`, and `low_stock` |
| `POST /items` | create (201) or replace (200) an item; needs the `X-Api-Key` header |

Item: `{"sku": "BOLT-M6", "name": "Hex bolt M6x20", "quantity": 240, "notes": "Markdown"}`.
`GET /items` and `GET /items/<sku>` also return a read-only boolean `low_stock`, true when
`quantity` is below 50 (the same fixed threshold for every item). `POST /items` does not accept it.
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

A person adds the `kfactory` label to an issue, and the factory takes it from there:

1. The **spec gate** asks for missing details, or writes the acceptance criteria on the issue.
2. The **author** builds the change and opens a draft pull request.
3. The **router** rates how risky the change is, and the checks run.
4. The **acceptance tester** writes and runs its own tests of the change, and the **security**
   reviewer looks for security problems. When a check fails or a reviewer asks for changes, the
   author gets another round, up to three in total.
5. The factory posts its proof and decision on the pull request and asks a person to review it.

A person makes the merge. The stages, limits and required checks are in
[`.kfactory/factory.yaml`](.kfactory/factory.yaml), and each role's instructions are in
[`.kfactory/roles/`](.kfactory/roles/).

## Settings a person must configure on GitHub

In a copy of this repository, first replace `image.repository` in `deploy/values.yaml` with
`ghcr.io/<owner>/<repo>` in lowercase, and the owner in `CODEOWNERS`.

Branch protection (or a ruleset) on `main`:

- Require a pull request before merging, with **1 approval**.
- **Require review from Code Owners** (see `CODEOWNERS`).
- Require status checks to pass: **`tests`** and **`security-scan`**, which the factory also waits
  for, and **`ci`**, which covers the image build. They appear in the list after the workflow has
  run once.
- Allow GitHub Actions to create packages: the workflow pushes with its own `GITHUB_TOKEN`.

Also create the labels `kfactory`, `kfactory:needs-info`, `kfactory:ready` and
`kfactory:needs-human`.
