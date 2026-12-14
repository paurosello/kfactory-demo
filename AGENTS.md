# Working in this repository

## Run the tests

```
python -m pip install -r requirements.txt
python -m unittest discover -v
```

Tests use `unittest` only and need no network beyond 127.0.0.1.

## Layout

- `app/store.py`: the inventory and its input validation (no I/O)
- `app/render.py`: Markdown notes to HTML, with raw HTML escaped
- `app/auth/`: the write key check
- `app/server.py`: HTTP routes on `http.server`; `app/__main__.py` starts it
- `tests/`: one `test_<module>.py` per module
- `deploy/`: the Helm chart; `Dockerfile`: the image
- `.kfactory/policy.json`: which paths are protected or sensitive

## Rules

- Never weaken, skip or delete a test to make it pass. Fix the code, or explain why the test is wrong.
- A bug fix comes with a test that fails before the fix.
- Keep `requirements.txt` to exact pins (`name==version`). Do not add a dependency unless the issue asks for it.
- Do not change files under `.github/`, the `Dockerfile`, `.dockerignore`, `.kfactory/` or `CODEOWNERS` unless the issue asks for it; a person reviews every such change.
- Keep the standard library server; do not add a web framework.
