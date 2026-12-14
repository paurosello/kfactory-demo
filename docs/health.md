# Health Check Endpoint

## `GET /healthz`

Returns the liveness and readiness status of the service.

### Example

```shell
curl http://localhost:8080/healthz
```

### Response

- **Status:** `200 OK`
- **Body:** `{"status": "ok"}`

### Authentication

This endpoint does **not** require a write key or API key. No `X-Api-Key` header is needed.

