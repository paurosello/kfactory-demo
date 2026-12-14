# Exercise the factory on a disposable installation

Use a private throwaway copy of this repository, a dedicated factory namespace and a
model budget with a stop limit. The workflows publish images, so configure the copy's
registry and preview settings before pushing. Use the labels and branch rules in the
[README](../README.md). Keep automatic merging disabled (`merge.autoClasses: []`).
Allow for one author and three concurrent reviewers per issue when sizing the worker pool.

1. Put the definition on the copy's default branch. Run `kfactory validate --hints .`
   and `python -m unittest discover -v` from its root. Verify that `kfactory/definition`
   passes on that commit and that the baseline CI jobs pass.
2. Record the date, `kfactory version`, image digest, chart version, Kubernetes, kagent,
   Substrate and model versions and the default branch SHA. Use `kfactory tui --once`
   with the disposable cluster context to confirm the installation and stages.
3. For each case open a fresh issue, paste the request below and apply only `kfactory`.
   Use a new issue number even when repeating a request. Leave the default branch
   unchanged during each run. Close the test PR and issue after collecting evidence.
   Do not merge the generated changes.

## First round

> Add only docs/health.md. Include a curl example for GET /healthz on localhost port
> 8080, the expected HTTP status and JSON body, and state whether it requires a write
> key. Preserve application behavior and run the existing tests.

Expect acceptance criteria and `kfactory:ready`, one draft PR from
`kfactory/issue-<number>`, then `ci` and `security-scan` passing. Inspect the
functional, security and docs reviews on that SHA. Verify one proof bundle,
`kfactory/gate` success, a ready PR and a human review request. A low route with
no findings should report shadow mode and leave the PR open.

## Variations

| Case | Procedure | Evidence required |
|---|---|---|
| Clarification | Start with “Change the inventory response.” Wait for questions, then answer with the desired endpoint, status, body, compatibility requirements and test cases. | `kfactory:needs-info` before any draft, then criteria and a draft after the reply. |
| Failed CI | In the copy only, add a temporary CI assertion to the tests job before starting. For a PR containing docs/health.md require a final newline and the heading `## Expected output`. Give the first-round request without specifying the heading. Include the missing heading in the assertion message. | A failed first check, a second author commit with the requested heading, then green checks and reviews on the new SHA. |
| Reviewer retry | On a fresh copy append a test instruction to the docs role to request the heading `## Expected output` on docs/health.md if absent and pass once present. Repeat the first-round request. | The docs review requests changes after passing CI, then the second commit fixes the heading and receives fresh reviews. |
| Decline | On another fresh copy instruct the docs reviewer to request an unrelated change to the API response in round one. Repeat the docs-only request. | An author decline explaining the scope conflict, a handoff comment, `kfactory:needs-human`, a failed gate and no second author commit. |
| Restart | Repeat the first-round case. Restart only the disposable controller deployment while the draft awaits CI. | Processing resumes on the same branch and SHA with one proof bundle and a human review request. |
| Concurrency | Start two issues together. Use the first-round request and a second one for docs/items.md describing GET /items and its sort order. | Separate branches, criteria, sessions, reviews and proof bundles. Neither PR includes the other request's file. |

For a changed definition, validate it and confirm publication before applying the label.
Restore the original copy between cases. Model choices vary. If a failure, question or
decline was never exercised, mark that case untested and record what happened.

For each run save the issue and PR links, definition SHA, head SHAs per round, check
results, review links, gate text, proof link, observed outcome and verdict. Keep
credentials out of reports. Stop the disposable installation and remove the test
resources and images when finished. Preview, webhook delivery, security patch eligibility
and actual automatic merging each need separate tests.
