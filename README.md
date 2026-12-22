# AI Engineering — Lavender & Pearl
Independent FastAPI backend + responsive portfolio frontend. The visitor experience is profile, focus areas, research/work library, and contact — not a collection of toy demos. Content is served from the API; private owner editing supports draft, publish, update and delete. Nothing is seeded as experience or projects.

Local preview:
    python -m pip install -r requirements.txt
    uvicorn app:app --reload
Open http://localhost:8000/. For local owner editing set ADMIN_PASSWORD and visit /admin (username defaults to deepika; local SQLite database). Never commit credentials.

Render deployment: create a new repository containing this folder's files, then a Python web service on the Free instance. Build: pip install -r requirements.txt. Start: uvicorn app:app --host 0.0.0.0 --port $PORT --proxy-headers. Health check: /health.
Configure MONGODB_URI, MONGODB_DB, ADMIN_PASSWORD via Render environment secrets. Use a dedicated Atlas database and least-privilege user; do not expose the URI in browser code. Without MongoDB on Render, the public site still loads placeholders but administrative publishing remains disabled, avoiding false persistence on an ephemeral filesystem. Free Render instances can cold-start; an external MongoDB setup is not included.
