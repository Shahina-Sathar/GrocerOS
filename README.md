# GrocerOS

Modern multi-tenant grocery store management system built as a React PWA with a FastAPI backend.

## What Is Included

- FastAPI application scaffold
- Async SQLAlchemy 2.0 setup
- Alembic migrations
- JWT authentication helpers
- Sprint 1 models: Store, User, Category, Unit
- React + TypeScript + Vite frontend shell
- Tailwind CSS and PWA manifest
- Docker Compose for PostgreSQL, backend, and frontend

## Local Development

Copy environment variables:

```bash
cp .env.example .env
```

Start PostgreSQL:

```bash
docker compose up db
```

Run backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

When adding backend Python packages, add them to `backend/requirements.txt` and reinstall with:

```bash
pip install -r requirements.txt
```

Run frontend:

```bash
cd frontend
npm install
npm run dev
```

## Architecture Rule

Every business entity belongs to a store. Inventory must only change through service-layer operations that also create inventory transaction history.
