# ShopSense AI

Phase 1: scaffolding. Store features are not built yet.

Needs Python 3.11+, Node 22.12+, and MongoDB (Docker or Atlas).

## Setup (from the repo root)

    cp .env.example .env        # Windows: copy .env.example .env

Set in `.env`:

- `MONGODB_URI`: `mongodb://localhost:27017/?replicaSet=rs0` for Docker, or your Atlas URI
- `MONGODB_DB_NAME`: `shopsense`

Start local MongoDB (skip for Atlas):

    docker compose up -d

## Backend (terminal 1)

    cd backend
    python -m venv .venv
    source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements-dev.txt
    uvicorn app.main:create_app --factory --reload

API docs: http://localhost:8000/docs

## Frontend (terminal 2)

    cd frontend
    npm ci
    npm run dev

Open http://localhost:5173

## Checks

    cd backend && pytest && ruff check . && ruff format --check .
    cd frontend && npm run lint && npm run build
