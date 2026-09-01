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

## WhatsApp Commerce (Native Cart)

GrocerOS integrates with Meta Commerce Manager to provide a native WhatsApp shopping cart experience for customers.

- **Customers** browse the product catalog directly in WhatsApp
- **Customers** add multiple products to a native cart with +/- quantity controls
- **Orders** flow back to GrocerOS via webhook and are validated + created in Supabase
- **Inventory** is maintained in GrocerOS and synchronized to Meta automatically

### Documentation

| Document | Purpose |
|----------|---------|
| `docs/META_INTEGRATION_RESEARCH.md` | Research findings on Meta's current capabilities |
| `docs/META_WHATSAPP_SETUP.md` | **Manual Meta-side setup** (Commerce Manager, WABA, webhooks) |
| `docs/META_GROCEROS_INTEGRATION.md` | GrocerOS technical integration, data flow, order handling |

### Configuration

Add to your `.env`:

```env
META_APP_ID=your_meta_app_id
META_APP_SECRET=your_meta_app_secret
```

Catalog ID and access tokens are stored per-store in the `store_whatsapp_configs` database table.

## Architecture Rule

Every business entity belongs to a store. Inventory must only change through service-layer operations that also create inventory transaction history.
