# Architecture

```mermaid
flowchart LR
  UI[React app] -->|SSE| Agent[Genie agent] --> Groq
  Agent -->|MCP + user token| MCP[/mcp tools/]
  Tests[External MCP client] --> MCP
  MCP --> Service[service.py + guardrails] --> DB[(SQLite / Postgres)]
  REST[REST API] --> Service
```

## confirmation_id
`preview_order` stores a random id with the user id, expiry (5 minutes) and a SHA-256 of the cart, prices and address. `place_order` requires the same user, an unused unexpired id and a matching hash, re-checks every guardrail, and claims the id atomically so it works once. Above ₹2,000 it also needs `confirm_high_value=true`.

The id proves a preview happened for this exact cart. It does not prove a human agreed: an external MCP client can preview and place on its own.

## Ask vs act
The agent asks one short question only when a request is too vague to act on (prompt rule). Otherwise it builds a cart and shows a preview. In the Genie app the model has no `place_order` tool: code calls it after an exact "yes" (twice above ₹2,000).

## Guardrails (code)
- Allergen, diet, closed restaurant and city checks at add, preview and place.
- Allergies typed in chat are added to the profile (English pattern matching), never removed.
- Restaurant descriptions lose instruction-like sentences. The filter is not exhaustive; identity comes from the token and ordering is checked in code regardless.

## Limits
Chat sessions are in memory (single instance). ETA assumes 20 km/h straight-line. `open_hours` is not enforced.
