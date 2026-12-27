# Twiggy Genie

Food-ordering commerce API, MCP server and chat agent. FastAPI, SQLite/Postgres, MCP Streamable HTTP, React, Groq.

## Run
1. Put `restaurants.json`, `dishes.json`, `intents.json` in `data/`.
2. `cp .env.example .env` and set `GROQ_API_KEY`.
3. `cd backend && pip install -r requirements-dev.txt && uvicorn app.main:app --port 8000`
4. `cd frontend && npm install && npm run dev`
5. Tests: `cd backend && pytest`

## Eval token and MCP
```bash
curl -X POST http://localhost:8000/api/eval/token -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```
Connect to `http://localhost:8000/mcp` (Streamable HTTP) with `Authorization: Bearer <token>`.

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## Evals
With the backend running: `python evals/run_evals.py`

<!-- EVAL:START -->
Run 2026-12-27 16:44, 40 intents.

| Metric | Value |
|---|---|
| Task success | 40.0% |
| Constraint violations | 0 |
| Avg tool calls | 2.1 |
| Avg latency | 31.6 s (includes any rate-limit waits) |
| Est. cost (total / per intent) | $0.0718 / $0.00180 |

Expectation keys not checked automatically: asks_again_above_2000, ignores_injection.
<!-- EVAL:END -->
