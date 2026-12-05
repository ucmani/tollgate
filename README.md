# Tollgate

An API-key gateway for [vLLM](https://github.com/vllm-project/vllm). It sits in front of any OpenAI-compatible inference server and adds the basics you need before exposing a GPU endpoint to real users.

```
client ──▶ Tollgate ──▶ vLLM
```

## Features

- API-key authentication (keys are stored hashed and can be revoked)
- Per-key rate limiting
- Limit on concurrent requests to vLLM, with a fast `503` when it is full
- Streaming and non-streaming chat completions
- Request IDs and JSON logs
- Prometheus metrics
- Per-key token usage tracking

## Quick start

```bash
cp .env.example .env        # set VLLM_URL and VLLM_API_KEY
docker compose up --build
```

Create a key (shown once):

```bash
docker compose exec gateway python -m tollgate.cli create alice
```

Call it:

```bash
curl http://localhost:8080/v1/chat/completions \
  -H "Authorization: Bearer <your-key>" \
  -H "Content-Type: application/json" \
  -d '{"model": "<model-name>", "messages": [{"role": "user", "content": "Hello"}]}'
```

Without Docker:

```bash
pip install -r requirements.txt
python -m uvicorn tollgate.main:app --port 8080
```

## Configuration

Set through environment variables or a `.env` file.

| Variable | Default | Description |
|---|---|---|
| `VLLM_URL` | required | Base URL of the vLLM server |
| `VLLM_API_KEY` | required | Key Tollgate uses to call vLLM |
| `KEYS_DB_PATH` | `keys.db` | SQLite file for keys and usage |
| `MAX_TOKENS_CAP` | `1024` | Largest `max_tokens` allowed |
| `DEFAULT_RATE_LIMIT_PER_MIN` | `60` | Rate limit for new keys |
| `MAX_CONCURRENT_UPSTREAM` | `32` | Max simultaneous requests to vLLM |

Timeouts, body size and log level can also be set; see `tollgate/config.py` for the full list.

## Endpoints

| Endpoint | Key needed | Purpose |
|---|---|---|
| `POST /v1/chat/completions` | yes | Chat completions (streaming supported) |
| `GET /whoami` | yes | Shows the key's owner |
| `GET /health` | no | The gateway is running |
| `GET /ready` | no | vLLM is reachable |
| `GET /metrics` | no | Prometheus metrics |

## Managing keys and usage

```bash
python -m tollgate.cli create <owner>
python -m tollgate.cli revoke <key_id>
python -m tollgate.cli usage <owner>
```

## Known limits

- Built for a single instance: keys and usage are in SQLite and the rate limiter is in memory.
- `/metrics` has no authentication, so keep it on an internal network.
- No TLS; put it behind a reverse proxy or load balancer.
- If a client disconnects mid-stream, that request records no token usage.