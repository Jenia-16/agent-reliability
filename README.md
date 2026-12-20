# AgentReliability

AgentReliability is a portfolio project for exploring reliable enterprise AI agents. The planned application is an e-commerce customer support agent backed by simulated business operations, automated evaluation, observability, and safe tool execution.

## Current status

**Phase 2 is complete.** The [business services](docs/business-services.md) handle active-owner reads, trusted approvals, cancellation, grouped refunds, replacements, simulated outcomes and support tickets. Phase 3 planning can begin after approval. Local `shopsphere` contains all 388 approved v1 records. Keep it unchanged. Run service mutation tests only on the marked `shopsphere_test` database. Validate the dataset offline with the existing Python 3.12 environment.

```powershell
.\.venv\Scripts\python.exe -m agent_reliability.seed validate
```

See the [dataset and fingerprint](docs/synthetic-data.md), [22 scenario mappings](docs/seed-scenarios.md), [nine-table schema](docs/database-schema.md), [requirements](docs/requirements.md), [business policies](docs/business-policies.md), [support procedures](docs/sops.md) and [verification log](docs/development-log.md).

### Verify services with rollback only

Use the existing migrated, empty disposable database and healthy local Compose service. Run serially from the repository root. This selection excludes the migration round trip and both kinds of committed trials. The service fixtures insert test data inside an outer transaction and roll it back. Never run these tests against development.

```powershell
if ((Test-Path Env:SHOPSPHERE_TEST_DB) -or (Test-Path Env:SHOPSPHERE_DEV_SEED_DB)) {
    throw 'Start with both database selectors unset'
}
$env:SHOPSPHERE_TEST_DB = 'shopsphere_test'
try {
    .\.venv\Scripts\python.exe -m pytest -q --postgres -m integration --ignore=tests/integration/test_migrations.py -k "not test_committed_retry and not test_committed_service_races"
    if ($LASTEXITCODE) { throw 'Integration suite failed' }
    .\.venv\Scripts\python.exe -m agent_reliability.seed inspect --target shopsphere_test
} finally {
    Remove-Item Env:SHOPSPHERE_TEST_DB
}
```

Phase 2D verification passed 253 offline tests and 84 rollback-only PostgreSQL tests. One separately authorized [committed service trial](tests/integration/services/test_service_trials.py) passed five paired scenarios and recovered two O30 refund rows after a simulated lost acknowledgement. Independent inspection confirmed empty test tables and the original development dataset. The normal suite runs a sequential rehearsal and cleanup refusal checks. Any further committed run requires fresh authorization. See the [verification log](docs/development-log.md).

### Inspect or reproduce the development seed

Use the repository root, existing Python 3.12 environment and healthy local Compose service. The existing development database has already been seeded. For inspection alone, run just the first seed command inside the selector block. The complete sequence checks drift, inspects, applies the authorized v1 dataset and reconnects to verify it.

```powershell
if ((Test-Path Env:SHOPSPHERE_TEST_DB) -or (Test-Path Env:SHOPSPHERE_DEV_SEED_DB)) {
    throw 'Start with both database selectors unset'
}
$python = '.\.venv\Scripts\python.exe'
& $python -m alembic -x target=shopsphere check
if ($LASTEXITCODE -ne 0) { throw 'Development drift check failed' }
$env:SHOPSPHERE_DEV_SEED_DB = 'shopsphere'
try {
    & $python -m agent_reliability.seed inspect --target shopsphere --confirm shopsphere-demo-v1
    if ($LASTEXITCODE -ne 0) { throw 'Inspection refused' }
    & $python -m agent_reliability.seed apply --target shopsphere --confirm shopsphere-demo-v1
    if ($LASTEXITCODE -ne 0) { throw 'Stop and inspect the database before any retry' }
    & $python -m agent_reliability.seed inspect --target shopsphere --confirm shopsphere-demo-v1
    if ($LASTEXITCODE -ne 0) { throw 'Read-back inspection failed' }
} finally {
    Remove-Item Env:SHOPSPHERE_DEV_SEED_DB
}
```

Only an empty database receives inserts. An exact match skips all writes. Any partial or changed dataset stops the command. See [development safeguards and recovery](docs/synthetic-data.md#local-development-seed) before investigating a discrepancy. Development has no cleanup or repair command.

### Verify the fixture on the existing disposable database

With the local Compose database healthy and the marked disposable database already at revision `5e0847b01152`, run from the repository root in a fresh PowerShell session.

```powershell
$env:SHOPSPHERE_TEST_DB = 'shopsphere_test'
try {
    .\.venv\Scripts\python.exe -m agent_reliability.seed inspect --target shopsphere_test
    if ($LASTEXITCODE -ne 0) { throw 'Inspection refused' }
    .\.venv\Scripts\python.exe -m agent_reliability.seed verify --target shopsphere_test
    if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
    .\.venv\Scripts\python.exe -m agent_reliability.seed inspect --target shopsphere_test
} finally {
    Remove-Item Env:SHOPSPHERE_TEST_DB
}
```

Inspection is read-only. Verification rolls back on success and failure. An exact match produces no writes. Any conflict requires investigation. The observed sequence was empty, 388 verified rows, empty.

### Committed test trials

Only explicitly authorized disposable trials should use [persistent test apply](docs/synthetic-data.md#committed-trials-in-checkpoint-2c4c). A standalone test apply leaves data in place and blocks the integration suite. There is no cleanup or reset command. To repeat the controlled trials with approval, use the existing test selector and add `--committed-seed` to the serial `--postgres -m integration` run below. The trials start empty and remove only their own exact rows.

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
.\.venv\Scripts\python.exe -m pytest -q -m "not integration"
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

The [project manifest](pyproject.toml) pins direct dependencies and the isolated setuptools build backend. These pins do not lock transitive dependencies. Unit tests use temporary settings, synthetic credentials and mocked connections. They run without PostgreSQL. Future mutation tests must use an explicitly isolated test database, never the development database.

### ORM and migration verification

The [models](src/agent_reliability/models/) share one declarative base. Customer, catalogue, orders, remedies, support and approvals modules register through the package initializer. Relationships allow navigation between products and variants and between orders and items. Migrations own table creation. Importing models performs no database I/O.

Use the existing local configuration described below. Keep the normal database setting at its development default. Run from the repository root in PowerShell with a healthy Compose service.

#### Development verification

Leave both `SHOPSPHERE_TEST_DB` and `SHOPSPHERE_DEV_SEED_DB` unset. The Alembic development selector permits a read-only drift check on the migrated database.

```powershell
.\.venv\Scripts\python.exe -m agent_reliability.db_health
.\.venv\Scripts\python.exe -m alembic -x target=shopsphere check
```

Checkpoint B already ran `alembic -x target=shopsphere upgrade 5e0847b01152` once on empty development. The guard requires the reviewed PostgreSQL 16.16 environment, matching cluster and owner, UTC, public schema and inactive vector. A second upgrade on a populated schema is refused. Development downgrade, stamp and reset are prohibited. Use only the disposable target for mutation tests.

#### Disposable test database

The test selector is process-only and has no fallback. Before CI/CD, verify the provisioning helper on a fresh disposable cluster, including refusal to reuse an existing name.

```powershell
$env:SHOPSPHERE_TEST_DB = 'shopsphere_test'
```

**First setup on a fresh local cluster only.** Skip this step for the existing project database. The helper checks the Compose cluster through the maintenance database, creates a new database from template0 and marks it disposable. It refuses an existing name. If provisioning fails, investigate before continuing. Never adopt or mark an unidentified database.

```powershell
.\.venv\Scripts\python.exe tests/integration/provision.py
```

**Disposable database only.** The following suite drops and rebuilds the test business tables as part of its migration round trip. It refuses nonempty business tables at preflight and checks again under lock inside the downgrade transaction. Keep the test database exclusively for this suite and run it serially. Seed fixtures roll back by default. The final schema remains at head.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m pytest -q --postgres -m integration
Remove-Item Env:SHOPSPHERE_TEST_DB
```

The round trip runs `upgrade head`, `downgrade base`, then `upgrade head`. [Target validation](src/agent_reliability/migration_target.py) checks loopback port 5433, the healthy Compose service, cluster identifier, connected database, owner, disposable marker, PostgreSQL 16, UTC and public schema. Alembic uses the existing engine without storing a connection URL. Ordinary Pytest runs skip integration tests. See [decisions](docs/decisions.md) for service guarantees still required.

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
