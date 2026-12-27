# Deploy (keep live until 31 Jan)

1. Commit `data/*.json` and push to GitHub. Never commit `.env`.
2. Database: create a free Neon Postgres project and copy its connection string.
   Do not use Render's free Postgres: it expires 30 days after creation.
3. Backend: Render → New → Blueprint → this repo. Set `DATABASE_URL`, `GROQ_API_KEY`, `CORS_ORIGINS`.
   First start seeds the database, so give it a minute.
4. Frontend: Vercel → import repo → Root Directory `frontend`, preset Vite,
   env `VITE_API_URL=https://<your-api>.onrender.com` (no trailing slash). Deploy.
5. Put the Vercel URL in Render's `CORS_ORIGINS`.
6. Free Render services sleep after 15 idle minutes (about a minute to wake).
   Point an uptime monitor at `/health` every 10 minutes, or use a paid instance.

## Check the live site
- `GET /health` returns `{"ok": true}`
- `POST /api/eval/token` returns a token
- MCP Inspector connects to `https://<your-api>.onrender.com/mcp` with that token
- One chat order works end to end from the Vercel URL
- `python evals/run_evals.py --base https://<your-api>.onrender.com`
