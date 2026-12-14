# Health Check

`GET /healthz` returns the server's liveness and readiness status.

## Example

```shell
curl http://localhost:8080/healthz
```

## Response

- **Status:** 200
- **Body:** `{"status": "ok"}`

## Authentication

No write key is required.
