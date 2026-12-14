# Sample issues for a first demo

Three issues to paste into the "Change" form (or into a blank issue: each block below is what
the form produces). Open them in this order. The first one matters most: the pinned
`markdown==3.8` has a published advisory, so `security-scan` fails on every pull request until
the bump is merged.

Apply the `kfactory` label yourself after opening each one.

---

## 1. CVE fix: bump markdown to 3.8.1 (CVE-2025-69534)

Title: `Bump markdown to 3.8.1 for CVE-2025-69534`

```
### Goal

Remove the known vulnerability CVE-2025-69534 from the service's dependencies. The service renders
item notes with Python-Markdown, and notes come from clients.

### Constraints

Change requirements.txt only. Keep the exact pin style (name==version). No other package changes.

### Done means

WHEN the dependency scan runs on the pull request THE SYSTEM SHALL report no advisory for markdown
requirements.txt pins markdown==3.8.1
The existing unit tests pass unchanged

### Kind

dependency or CVE fix
```

Advisory, checked on 14 December 2026:

- GitHub Advisory Database: https://github.com/advisories/GHSA-5wmx-573v-2qwq
  ("Python-Markdown has an Uncaught Exception"; CVE-2025-69534; package Markdown (pip);
  affected `< 3.8.1`; patched `3.8.1`; moderate).
- OSV: https://osv.dev/vulnerability/GHSA-5wmx-573v-2qwq (aliases CVE-2025-69534 and
  PYSEC-2026-89; range introduced 0, fixed 3.8.1). The OSV query API returns this advisory for
  markdown 3.8 and returns nothing for 3.8.1 or for the latest release, 3.11.4.
- `pip-audit 2.10.1 -s osv -r requirements.txt` reports PYSEC-2026-89 for markdown 3.8 with fix
  version 3.8.1.

Not verified: that the crash described in the advisory can be triggered through this service.
The service escapes raw HTML in notes (see `app/render.py`), which may keep the vulnerable
parser path from being reached; the few inputs tried did not crash markdown 3.8. The scanners
and the kfactory security-patch rule go by the advisory and the version, not by reachability.

Expected route: security-patch (one dependency manifest changed, nothing else).

---

## 2. Bug fix: `quantity: true` is accepted as 1

Title: `POST /items accepts a boolean quantity`

```
### Goal

POST /items must reject a quantity that is not a whole number. Today {"quantity": true} is stored
as 1 and {"quantity": false} as 0, because Python treats booleans as integers.

### Constraints

Keep the error format ({"error": "..."}) and status codes. Do not change other validation rules.

### Done means

WHEN a client posts an item with "quantity": true THE SYSTEM SHALL answer 400 and not store the item
WHEN a client posts an item with "quantity": false THE SYSTEM SHALL answer 400 and not store the item
WHEN a client posts an item with "quantity": 0 THE SYSTEM SHALL store it as before
A unit test covers the boolean case and fails without the fix

### Kind

bug fix
```

Expected route: low (a small fix in `app/store.py` with a test in `tests/`).

---

## 3. Feature: filter items that are low on stock

Title: `List only items below a stock level`

```
### Goal

Let a client list the items that need reordering: GET /items?below=<n> returns only the items
whose quantity is less than n.

### Constraints

Without the parameter, GET /items behaves exactly as today. No new dependency.

### Done means

WHEN a client requests GET /items?below=10 THE SYSTEM SHALL return only items with quantity less than 10, sorted by sku
WHEN a client requests GET /items without parameters THE SYSTEM SHALL return every item as before
WHEN below is not a whole number of 0 or more THE SYSTEM SHALL answer 400 with an error message
The README's endpoint table documents the parameter

### Kind

feature
```

Expected route: normal (a change to the application's interface), so a preview is deployed.
