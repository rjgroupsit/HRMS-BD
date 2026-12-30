# RJ Groups HRMS Backend

Backend API service for **RJ Groups HRMS**, built with Python and FastAPI using a **Modular Monolithic Architecture**.

## Technology Stack

- **Framework:** FastAPI
- **Language:** Python 3.11+
- **Database:** PostgreSQL
- **ORM:** SQLAlchemy 2.x (`psycopg` 3 driver)
- **Migrations:** Alembic
- **Validation & Settings:** Pydantic & Pydantic Settings
- **Authentication:** JWT (`python-jose`) & Password Hashing (`passlib[bcrypt]`)

## Architecture Overview

The backend follows a **Modular Monolithic Architecture** organized into 17 independent domain modules under `app/modules/`. Each module isolates its own `models/`, `schemas/`, `services/`, `repositories/`, and `router.py`, while sharing cross-cutting infrastructure from `app/core/` and common types from `shared/`.

### Modules

1. `auth`
2. `users`
3. `employees`
4. `departments`
5. `teams`
6. `projects`
7. `attendance`
8. `leaves`
9. `payroll`
10. `documents`
11. `internships`
12. `notifications`
13. `announcements`
14. `dashboard`
15. `audit_logs`
16. `settings`
17. `reports`

## Folder Structure Overview

```text
HRMS_backend/
├── .env                  # Local environment configuration (excluded from Git)
├── .env.example          # Example environment configuration
├── .gitignore            # Git ignore rules
├── README.md             # Project documentation
├── requirements.txt      # Python dependencies
├── alembic.ini           # Alembic migration configuration
├── main.py               # Root application entry point
├── alembic/              # Alembic migration environment and versions
├── app/
│   ├── main.py           # FastAPI app initialization, CORS, middleware, handlers
│   ├── core/             # Config, database, security, auth, permissions, logging, exceptions
│   └── modules/          # 17 modular domain packages
├── shared/               # Shared enums, constants, utilities, validators, pagination
├── workers/              # Background worker tasks structure
├── scripts/              # Utility scripts
├── tests/                # API, integration, security, and unit tests
├── uploads/              # Local file storage directories
└── docs/                 # Additional project documentation
```

## Prerequisites

- Python 3.11+
- PostgreSQL 14+ installed and running locally (or accessible over the network)

## Installation

Install the required Python dependencies (including `psycopg[binary]` for PostgreSQL):

```bash
pip install -r requirements.txt
```

## Environment Configuration

1. Review `.env.example` for all required environment variables.
2. Update `.env` with your local configuration values, especially `JWT_SECRET_KEY` and PostgreSQL credentials.

## PostgreSQL Database Setup & Configuration

1. Ensure the PostgreSQL server is installed and running.
2. Create the PostgreSQL database (for example, using `psql`):

```sql
CREATE DATABASE rj_groups_hrms;
```

3. Update the database variables in `.env`:

```env
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=your_postgresql_password
DB_NAME=rj_groups_hrms
```

Database URL construction in `app/core/database.py` uses `sqlalchemy.engine.URL.create()` with `postgresql+psycopg`, safely handling special characters in database credentials.

## Alembic Setup

Alembic is preconfigured in `alembic.ini` and `alembic/env.py` to read database settings from `app.core.config.settings` and metadata from `app.core.database.Base`.

Once database models and credentials are configured, migrations can be managed using standard Alembic commands:

```bash
alembic revision --autogenerate -m "initial_migration"
alembic upgrade head
```

## Running the Backend

Start the FastAPI development server:

```bash
uvicorn app.main:app --reload
```

## API Documentation

Once the server is running:

- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc
