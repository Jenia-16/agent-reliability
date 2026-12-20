# AgentReliability

AgentReliability is a portfolio project for exploring reliable enterprise AI agents. The planned application is an e-commerce customer support agent backed by simulated business operations, automated evaluation, observability, and safe tool execution.

## Current status

**Phase 2C.1 is ready for review.** The Python package connects to local PostgreSQL and verifies the connection with read-only queries. ShopSphere has [requirements](docs/requirements.md), [fictional business policies](docs/business-policies.md), [seven support procedures](docs/sops.md) and a [nine-table database design](docs/database-schema.md). Models, migrations, business tables, services, MCP tools, evaluations and deployment remain future work.

## Planned technology

The intended stack includes Python 3.12, Google Gen AI SDK with Gemini, LangChain Core and LangGraph, FastMCP, PostgreSQL with pgvector, SQLAlchemy and Alembic, FastAPI and Pydantic, hybrid retrieval-augmented generation (RAG), custom deterministic evaluation and DeepEval, Langfuse, Streamlit, Pytest, Ruff, Docker Compose, GitHub Actions, and Render. See [decisions](docs/decisions.md) for deferred choices.

## Planned implementation sequence

See [PROJECT_PLAN.md](PROJECT_PLAN.md) for learning checkpoints and acceptance criteria for each phase.

1. Repository foundation
2. Database and business service layer
3. MCP tools and baseline agent
4. Automated evaluation framework
5. LangGraph orchestration and approval workflows
6. Advanced RAG and retrieval benchmarking
7. Observability and optimization
8. Application integration, CI/CD, and deployment
9. Documentation and portfolio preparation

## Development

Follow [AGENTS.md](AGENTS.md). Use synthetic customer data. In Windows PowerShell from the repository root, verify the existing environment with `.\.venv\Scripts\python.exe --version`. The inspected interpreter is 3.12.5. Bare Python may select a different version. A fresh checkout needs Python 3.12 for future development. Docker setup does not depend on a virtual environment.

### Install and verify the Python package

Run from the repository root with the existing Python 3.12 virtual environment. The editable install uses the package under `src` directly. The dev extra adds Pytest and Ruff.

```powershell
.\.venv\Scripts\python.exe -m pip --disable-pip-version-check install --only-binary=:all: -e ".[dev]"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

The [project manifest](pyproject.toml) pins direct dependencies and the isolated setuptools build backend. These pins do not lock transitive dependencies. Unit tests use temporary settings, synthetic credentials and mocked connections. They run without PostgreSQL. Future mutation tests must use an explicitly isolated test database, never the development database.

### Local PostgreSQL

Start Docker Desktop with Linux containers. On a fresh checkout only, create the ignored local configuration if absent.

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Set a private nonempty POSTGRES_PASSWORD in the local file before first startup. Keep credentials out of Git, logs and chat. Use quiet validation to avoid displaying expanded secrets.

```powershell
docker compose config --quiet
docker compose up -d db
docker compose ps
Test-NetConnection 127.0.0.1 -Port 5433
docker compose exec -T db psql -X -U shopsphere -d shopsphere -c "SHOW server_version" -c "SHOW TimeZone" -c "SELECT name, installed_version FROM pg_available_extensions WHERE name = 'vector'"
```

Wait for healthy status before querying. Use database and role `shopsphere`, host `127.0.0.1:5433` or Compose service address `db:5432`. The named volume `postgres_data` preserves data across `docker compose stop db` and `docker compose start db`. Changing the initialization password in the file does not rotate an existing database password. Preserve the volume.

### Authenticated Python health check

Run from the repository root. The Python client reads the local `.env` without variable expansion. Process environment values take precedence. Keep the original password characters and use dotenv quoting for spaces or special characters. Do not URL-encode the password. Never print settings, connection URLs or raw driver exceptions.

| Variable | Local default |
| --- | --- |
| POSTGRES_HOST | 127.0.0.1 |
| POSTGRES_PORT | 5433 (valid range 1–65535) |
| POSTGRES_DB | shopsphere |
| POSTGRES_USER | shopsphere |
| POSTGRES_PASSWORD | Required, no default |

Only the password is required in an existing local file. The other values configure the Python client. Changing them does not reconfigure the Compose service.

```powershell
.\.venv\Scripts\python.exe -m agent_reliability.db_health
```

This separate live check connects through the host port, starts a read-only transaction and verifies SELECT 1, the configured database and user, numeric server version and UTC. Exit code 0 means success. On exit code 1, check container health, client settings and the initialized database password privately. The command closes its connection and disposes its pool.

SQLAlchemy manages connections through an Engine. Psycopg 3 is the PostgreSQL driver. Reuse one engine and session factory per application configuration. The engine opens connections on demand and checks pooled connections before reuse. Each call to the factory creates a separate Session for one unit of work. Use a context manager to close it, and explicitly own any transaction and commit. The factory never commits for the caller.

The mutable image tag `pgvector/pgvector:pg16` selects PostgreSQL 16. On 2026-12-19 the observed server was 16.16 in UTC with vector available but inactive. Leave it inactive until Phase 6. Docker Engine 27.1.1 ran under WSL2 with Compose 2.29.1. [Docker documents](https://docs.docker.com/engine/network/port-publishing/) that before Engine 28.0.0 peers on the same local network segment may reach localhost-published ports. Keep the loopback binding and use a trusted development network.
