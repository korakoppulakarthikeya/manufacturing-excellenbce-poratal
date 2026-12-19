# Enterprise Lifecycle Management & Collaboration Portal (ELCP)

A full-stack, multi-tenant enterprise portal connecting customers and internal operations across **R&D, NPI, Production Planning, Manufacturing Operations, Quality & Compliance, Supply Chain & Procurement, Logistics, and After-Sales Service**.

## Architecture

- **Backend**: Python Flask, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS, Flask-SocketIO (threading mode), Flask-Migrate
- **Database**: SQLite for development (PostgreSQL-ready normalized SQLAlchemy schema with indexes, FKs, and constraints)
- **Frontend**: React 18, Vite, React Router v6, Axios, Tailwind CSS, Recharts, Socket.IO Client, Lucide Icons
- **Security & Isolation**:
  - Centralized backend RBAC (`backend/app/authz.py`) checking module × action permissions on every API route.
  - Strict multi-tenant customer segregation (`get_authorized_customer_ids`, `apply_customer_scope`, `assert_customer_access`).
  - Document and comment visibility separation (`customer_visible` vs `internal_only`), enforced on reads, downloads, Socket.IO rooms, notifications, and bulk ZIP exports.
  - Immutable `audit_logs` capturing logins, edits, approvals, downloads, exports, and permission changes.

## Directory Structure

```
/Users/nexgile2/
├── backend/
│   ├── app/
│   │   ├── routes/         # Modular Flask blueprints (auth, admin, dashboard, customers, projects, supply_chain, production, quality, service, collab)
│   │   ├── services/       # audit.py, realtime.py (Socket.IO), storage.py, exports.py (async ZIP builder)
│   │   ├── authz.py        # Centralized RBAC & multi-tenant customer isolation
│   │   ├── extensions.py   # db, jwt, cors, socketio, migrate
│   │   └── models.py       # Normalized SQLAlchemy models (30+ tables)
│   ├── tests/
│   │   └── test_acceptance.py
│   ├── storage/            # Attachments & generated ZIP packages
│   ├── config.py
│   ├── run.py
│   ├── seed.py
│   └── requirements.txt
└── frontend/
    └── src/
        ├── api/client.js
        ├── context/AuthContext.jsx
        ├── components/     # Layout, DataTable, Collaboration, UI primitives
        └── pages/          # Dashboard, Login, Lifecycle, Quality, Supply Chain, Service, Collaboration, Admin
```

## Local Setup & Execution

### 1. Backend (Port 5001)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python seed.py
python run.py
```

### 2. Frontend (Port 5173)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser. Vite proxies `/api` and `/socket.io` automatically to `http://127.0.0.1:5001`.

### 3. Automated Acceptance Tests

```bash
cd backend
.venv/bin/pytest -v
```

## Demo Accounts (Password: `Password@123`)

| Portal | Role | Email | Data Scope |
|---|---|---|---|
| Admin | System Administrator | `admin@elcp.com` | All 3 customers + full RBAC |
| Customer A | Program Manager | `apex.pm@apexaero.com` | Apex Aerospace ONLY (`customer_visible`) |
| Customer A | Engineering | `apex.eng@apexaero.com` | Apex Aerospace ONLY |
| Customer A | Supply Chain | `apex.supply@apexaero.com` | Apex Aerospace ONLY |
| Customer A | Quality / Compliance | `apex.quality@apexaero.com` | Apex Aerospace ONLY |
| Customer A | After-Sales / Service | `apex.service@apexaero.com` | Apex Aerospace ONLY |
| Customer B | Program Manager | `nova.pm@novaauto.com` | Nova Automotive ONLY |
| Internal Ops | Customer Success / Account Team | `csm@elcp.com` | Apex & Nova (NOT Orbit MedTech) |
| Internal Ops | Production Planning | `planning@elcp.com` | Apex & Nova |
| Internal Ops | Manufacturing Operations | `mfg@elcp.com` | Apex & Nova |
| Internal Ops | Quality Engineering | `quality@elcp.com` | Apex & Nova |
| Internal Ops | Logistics / Supply Chain | `logistics@elcp.com` | Apex & Nova |
| Internal Ops | Service / Repair Technician | `tech@elcp.com` | Apex & Nova |

## Migration to PostgreSQL

Update `DATABASE_URL` in `backend/.env` to a PostgreSQL connection string (e.g., `postgresql://user:pass@host:5432/elcp`) and install `psycopg2-binary`. All SQLAlchemy models avoid SQLite-specific column types.
# manufacturing-excellenbce-poratal
