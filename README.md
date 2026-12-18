# ShopSense AI

A full-stack electronics store with an AI shopping assistant. All products, prices and reviews are
**fictional demo data**. React + TypeScript + Vite + Tailwind, FastAPI, MongoDB, Gemini.

## Architecture

    React SPA ──/api/v1──> FastAPI routers ─> services ─> repositories ─> MongoDB
                                   └─> ai/ (plan, tools, ranking) ─> LLMProvider ─> Gemini

- The model never touches the database. It returns JSON (a plan of up to 3 tool calls). The backend
  validates it with Pydantic, runs the tools, and writes every product fact from stored data.
- Ranking and recommendations are plain code with listed point rules, so they are explainable.
- Semantic search: embeddings stored in MongoDB, exact cosine similarity in the backend, keyword fallback.
- Auth: Argon2 passwords, server-side sessions in an httpOnly cookie, CSRF origin check.
- Checkout: MongoDB transaction, server-side prices and stock, idempotency key. Needs a replica set or Atlas.

## Setup

Needs Python 3.11+, Node 22.12+, MongoDB replica set (`docker compose up -d`) or Atlas.

    cp .env.example .env     # set MONGODB_URI, MONGODB_DB_NAME, optionally GEMINI_API_KEY
    cd backend && python -m venv .venv && source .venv/bin/activate
    pip install -r requirements-dev.txt
    python -m scripts.seed_products
    python -m scripts.reindex_embeddings     # needs GEMINI_API_KEY
    uvicorn app.main:create_app --factory --reload
    # second terminal
    cd frontend && npm ci && npm run dev     # http://localhost:5173

Make an admin: register, then `python -m scripts.make_admin you@example.com`.

## Environment variables (names only in `.env.example`)

| Variable | Purpose |
|---|---|
| `MONGODB_URI`, `MONGODB_DB_NAME` | Required |
| `APP_ENV` | `development` or `production` (HTTPS origins only, secure cookies, API docs off) |
| `CORS_ORIGINS` | Comma-separated browser origins |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIM` | AI, server only |
| `LLM_TIMEOUT_SECONDS`, `AI_RATE_LIMIT_PER_MINUTE` | AI limits |
| `VITE_API_BASE_URL` | Frontend API path (default `/api/v1`) |

## API examples

    curl -c jar -X POST localhost:8000/api/v1/auth/register -H 'Content-Type: application/json' \
      -d '{"email":"a@example.com","password":"correct-horse"}'
    curl 'localhost:8000/api/v1/products?category=laptops&max_price=60000&sort=price_asc'
    curl -b jar -X PATCH localhost:8000/api/v1/cart/demo-kestrel-keys -H 'Content-Type: application/json' -d '{"quantity":1}'
    curl -b jar -X POST localhost:8000/api/v1/orders -H 'Idempotency-Key: any-unique-string'
    curl -b jar -X POST localhost:8000/api/v1/ai/chat -H 'Content-Type: application/json' \
      -d '{"message":"laptop under 60000 with 16 GB RAM"}'

Full docs at http://localhost:8000/docs (development only).

## Tests

    cd backend && pytest        # 40 tests; needs a MongoDB replica set; the LLM is mocked
    cd frontend && npm run lint && npm run build
    docs/gemini-manual-test.md  # manual plan for the real Gemini API

## Deployment (not verified)

- `docker compose -f docker-compose.prod.yml up --build` runs MongoDB, API and an nginx frontend on :8080.
  I could not run Docker in the build environment, so treat this as untested.
- Separate hosting: deploy `backend/` as a container, use Atlas, set `APP_ENV=production`
  and `CORS_ORIGINS=https://your-site`. Serve the frontend as static files and **proxy `/api` to the
  backend** so the session cookie stays same-site. Run one backend process (rate limits are in memory).

## Demo script (5 minutes)

1. Browse, filter laptops under ₹60,000, open a product (note "not specified" specs).
2. Register, add two products to the cart, place the mock order, see it under Orders.
3. Assistant: "laptop under 60000 with 16 GB RAM", then "compare the first two", then "what do reviews say about the first?".
4. Smart search "quiet for my commute": compare meaning-based and keyword columns.
5. Show a wishlist item changing "Recommended for you" and its point reasons.

## Final checklist

- [x] Auth, roles, ownership checks, server-side totals, idempotent checkout (tested)
- [x] AI grounding: validated plans, product ids checked, missing data stated (tested with mocks)
- [x] Rate limits (auth, AI), timeouts, generic 500s, security headers, production config checks
- [ ] Real Gemini run (`docs/gemini-manual-test.md`)
- [ ] Docker and cloud deployment verified
- [ ] Frontend tests, admin screens, product images, review writing, payment gateway

## Known limitations

Admin pages are at /admin (products, stock, orders, metrics). Rate limits reset on restart. Chat cards are snapshots.
Demo data only: no images, no real ratings.
