# Development Log

## 2026-12-20 — Phase 2C.2–2C.3 · Checkpoint B verified

- Before applying the approved revision, authenticated through the host port and matched the SQL cluster identifier to the healthy Compose service. Verified database ownership, PostgreSQL 16.16, UTC, public schema, no development user relations and vector available but inactive. Verified the marked test database at the reviewed revision with empty business tables.
- Added explicit development command selection and 17 offline guard cases. Checked the revision file hash against the inspected copy before running `alembic -x target=shopsphere upgrade 5e0847b01152`. The migration file was unchanged. Rechecked identity and emptiness inside the upgrade transaction.
- Read-only verification found the expected revision, nine empty business tables plus alembic_version and 111 business columns. Compared column types, defaults, nullability, stored net expression, named constraints, RESTRICT behavior and index definitions. Both catalogs matched, including 9 business primary keys, 16 foreign keys, 17 unique constraints, 54 checks, six query indexes and the partial cancellation index. Alembic check reported no new operations.
- Authenticated health check passed after migration. Both databases retained their original identities, pgvector remained inactive and the same healthy container and agent-reliability_postgres_data volume remained in place. No mutation suite ran during Checkpoint B.
- Post-upgrade verification passed 58 offline tests with 49 integration cases deselected. Pip check and Ruff lint passed. Ruff format verified 35 files. No seed data, dependencies or services added.
- Outstanding before CI/CD — verify the provisioning helper on a fresh disposable cluster, including its existing-name refusal. Preserve the local development and test databases.

## 2026-12-20 — Phase 2C.2–2C.3 · Checkpoint A verified

- Installed Alembic 1.18.4 in the existing Python 3.12.5 environment. Added typed models, a guarded Alembic environment, initial revision `5e0847b01152`, disposable database setup and isolated tests. Updated the README, plan and decisions. Left the approved specification and policies unchanged.
- Before provisioning, confirmed healthy Compose, authenticated PostgreSQL 16.16 in UTC, zero development tables, vector available but inactive and no existing test database. Matched the SQL cluster identifier to the container. Created and marked only `shopsphere_test` from template0 via the maintenance database. The reusable setup helper was added afterward. No second database was created to exercise it.
- Initial offline collection identified the missing modules. The ERD test caught inferred VARCHAR for descriptions. Mapped both to TEXT before generation. Reviewed the revision against the schema, including nullable guards, composite references, stored arithmetic, partial uniqueness, index ordering and reverse dependencies.
- The first full integration run passed 47 cases and failed one assertion. An excessive discount also made net negative, so the amount constraint rejected the row first. Adjusted the fixture to isolate the discount check and added an ORM session test. Final separate runs passed 41 offline cases (including all 26 existing tests) and 49 PostgreSQL cases. Ruff lint and format checks and pip check passed.
- Verified upgrade, downgrade to base and re-upgrade on the disposable database. Alembic check reported no new operations. Verified nine business tables with 111 fields plus alembic_version, 9 primary keys, 16 RESTRICT foreign keys, 17 unique constraints, 54 checks, six query indexes and one partial unique index. The suite confirmed empty business tables after rollback. Vector remained inactive.
- The final read-only development check again found zero user tables and inactive vector. Same healthy container and volume. No development migration, triggers, seeds or service implementation. Phase 2D must enforce and test immutable operation identities and approval bindings as recorded in [decisions](decisions.md). Await separate Checkpoint B approval.

## 2026-12-20 — Phase 2C.1 · Python setup and authenticated connectivity

- Added the editable agent-reliability 0.1.0 package, validated settings, synchronous engine and session factory, read-only health command and offline tests. Updated the template, README, plan and decisions. Preserved the real local environment file and business specifications.
- Checked official PyPI release metadata against 64-bit Windows CPython 3.12.5. Compatible non-yanked wheels were available for all selected versions with no advisories listed in those release responses. No pin changes. Setuptools 84.2.1 was confined to the isolated build.
- Used `.\.venv\Scripts\python.exe -m` for each Python command. Sandbox DNS blocked the initial install. With host access, `pip --disable-pip-version-check install --only-binary=:all: -e ".[dev]"` installed SQLAlchemy 2.0.53, psycopg and psycopg-binary 3.3.10, python-dotenv 1.2.4, pytest 9.2.0 and Ruff 0.17.8. Psycopg pulled tzdata 2026.6 on Windows. Direct pins do not lock the full dependency graph. `pip check` found no broken requirements.
- The initial test collection identified the missing modules before implementation. After implementation Ruff flagged a broad exception handler. Narrowed the caught errors and added a configuration redaction check. Final `pytest -q` passed 26 offline cases covering isolated settings, password preservation, URL construction, session independence, read-only health checks, mismatches, sanitized failures and cleanup. `ruff check .` and `ruff format --check .` passed.
- The separate `agent_reliability.db_health` command exited 0 via 127.0.0.1:5433. SELECT 1 returned 1, database and user matched the configured shopsphere defaults, PostgreSQL was 16.16 and the session timezone was UTC. Before and after, Docker reported the same healthy container and agent-reliability_postgres_data mount. Read-only psql checks found zero user tables and vector 1.0.0 available but inactive.
- Verified ignore coverage for .env, egg-info, Python bytecode, Pytest and Ruff caches. Git whitespace checks passed with LF-to-CRLF warnings. No business schema changes, migrations, seed data or mutation tests. Await review before further Phase 2C work.

## 2026-12-19 — Phase 2B · Business rules and database foundation

- Revised requirements, policies, SOPs, decisions, roadmap and README. Added the database design. Updated only the Python baseline in AGENTS.md and made the example PostgreSQL password assignment empty and active. Retained the existing Compose and ignore configuration.
- Recorded historical net pricing for exchanges, same-SKU exemption, independent snapshots, shared units, trusted ticket authority and one immutable operation per approval. Composite references bind grouped refund rows to the approved operation. Uncertain processing retains reservations.
- PowerShell verification with `.\.venv\Scripts\python.exe --version` returned 3.12.5. Compose 2.29.1-desktop.1 passed `docker compose config --quiet`. Docker Engine 27.1.1 on Linux/WSL2 reported a healthy db using pgvector/pgvector:pg16 at 127.0.0.1:5433 → 5432. Host IPv4 TCP connection succeeded. Read-only psql checks returned shopsphere database and role, PostgreSQL 16.16, UTC, vector 1.0.0 available but inactive and zero user tables.
- In-memory Python documentation checks verified nine phases, 2A–2D, seven UC/SOP pairs, nine read and four mutation tools, 13 decisions, 13 priority codes, 22 scenarios and 35 relative links. Structural inspection matched nine ERD entities, 111 fields and 16 relationships. No Mermaid renderer was available. Checked five category defaults, reason vocabulary, both Books JSON samples, generated arithmetic and exact Decimal allocation.
- Specification walkthroughs SC01–SC22 matched the documented outcomes. Checked independent overrides, replacement-only Books, missing terms, the Kolkata final day, both exclusive approval deadlines, direct versus confirmed help, cancellation and COD, price matches and mismatches, zero-value units, consumed approval replay, conflicting operations, retained uncertain reservations, single restoration, overdue exclusions, priority and partial results. These are documentation reviews. No application or database constraint tests ran.
- `git check-ignore` confirmed local .env and all three virtual environments ignored and .env.example visible. `git diff --check` passed with line-ending conversion warnings. Direct whitespace checks included tracked and untracked files. Compose and the new schema were untracked at review time. No staging, commit, migrations, extension activation or container changes.
- Await Phase 2B review. Dependency pins, migrations, synthetic fixtures and allocation rounding remain for 2C. Transaction and concurrency tests belong to 2D.

## 2026-12-16 — Phase 2A · Business requirements and policies

- Added ShopSphere [requirements](requirements.md), [policies](business-policies.md) and [SOPs](sops.md). Updated the [roadmap](../PROJECT_PLAN.md) and [decision log](decisions.md).
- Confirmed attribute inheritance, preservation of purchase terms, item-level refund limits, conditional replacement review and trusted approvals. Open policy questions are marked Pending.
- Deferred schema design, services and tool implementation.
- Verified six use case and SOP pairs, seven scenarios, ten proposed tools, seven preliminary entities and 13 pending policy questions. All 25 relative links checked across the roadmap, README and docs resolved. Git and direct whitespace checks found no whitespace errors across the six changed files. Git warned about LF to CRLF conversion.

## Repository foundation

- Added the project overview, planned implementation sequence, and development guidance.
- Recorded learning checkpoints and acceptance criteria for all nine planned phases.
- Added ignore rules for local environments, secrets, caches, IDE settings, and generated evaluation outputs.
- No application logic or dependencies were added in this phase.
- Verification: all six intended files exist; `git check-ignore` confirmed `.venv/`, `.env`, and `.env.local` are ignored while `.env.example` is not; `git diff --check` passed.
