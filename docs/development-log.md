# Development Log

## Phase 2D.8 · Committed concurrency and grouped-refund recovery

The first authorized trial passed the five paired scenarios but stopped before acknowledgement injection. The O11 subset omitted completed refunds of ₹999 and ₹199 while retaining a partially refunded payment status. The service correctly returned `INCONSISTENT_STATE`. Guarded cleanup succeeded and independent inspection found empty test tables. There was no automatic retry.

The [harness](../tests/integration/services/test_service_trials.py) now rejects orders with omitted history before insertion. Five rollback-only cases passed, including refusals for O11, O18 and O12 and a full sequential rehearsal using O30. No business rule or source fixture changed.

After fresh approval, one corrected committed test ran on shopsphere_test and passed in 27.17 seconds. The target guard verified the healthy loopback Compose cluster, disposable marker, owner, schema and reviewed revision. All nine business tables were empty before setup. The subset used O08, O09, O30 and O41.

- Two independent backends returned the same cancellation and associated refund. Competing remedies consumed one shared unit and one approval. Competing replacements took the last stock unit once. Two concurrent failure calls restored it once. Direct ticket creation and approval creation with the same operation UUID produced one success and one conflict.
- For C30's paid O30 order, one unit per line produced ₹933.34 and ₹933.32 in initiated refunds. The driver committed before the injected acknowledgement failure. After `COMMIT_OUTCOME_UNKNOWN`, a fresh backend verified the two independent row keys, original-source destination and consumed approval. Replay returned the same two refund IDs with no ORM flush. These amounts total ₹1,866.66. Settlement was outside this trial.
- Cleanup verified every stored row against the in-memory manifest and transaction origin under lock, deleted only proven trial keys and checked affected counts. Fresh inspection confirmed zero test rows and the exact original 388 development records. No forced cleanup or additional committed run occurred.

**Final Phase 2D regression** — 253 offline tests, 84 rollback-only PostgreSQL tests and the one corrected committed service trial passed, for 338 cases across three invocations. The rollback run excluded the migration round trip, both committed seed trials and the separately executed service trial. Ruff lint passed, formatting verified 90 files and pip check found no broken requirements. The v1 SHA-256 remained `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638`.

Both Alembic drift checks passed. Before the corrected trial, after cleanup and after regression, both databases retained PostgreSQL 16.16, UTC, inactive vector and revision `5e0847b01152`. The development dataset matched exactly with maximum xmin 1286 in every table. All nine disposable business tables were empty at each inspection. Phase 2D is complete. Phase 3 implementation has not started.

Git whitespace checks passed for five tracked changes and 35 untracked files. Git only warned about Windows line-ending conversion.

## Phase 2D.3–2D.8 · Service implementation and rollback verification

Preserved the uncommitted 2D.1 and 2D.2 work on main. Reused the existing access predicates, clocks, policy interpreter, decimal accounting, eligibility decisions and guarded fixture. Added [transactional service interfaces](business-services.md) without changing schema, migrations, dependencies, approved rules or fixture generation.

| Focused PostgreSQL run | Passed | Observations |
| --- | ---: | --- |
| 2D.3 approvals | 1 | Exclusive deadlines, repeated grant, denial, conflicting identity and stored payload edits |
| 2D.4 cancellation | 1 | Refund insert interruption rolled back cancellation and approval consumption. Verified paid, unpaid and shipped cases. |
| 2D.5 refunds | 2 | Group replay, changed selection refusal, uncertain settlement, COD blocking and PR03 after cancellation refund failure |
| 2D.6 replacements | 2 | Historical price comparison, depleted stock, shared last unit, uncertainty and single restoration |
| 2D.7 support | 2 | All thirteen priority codes, tie order, both authorization paths, owned lookup and replay |
| 2D.8 reliability | 5 | Stored v1 replay, inactive denial, valid-pair reassignment refusal, failed flushes, delayed replay and a competing backend timing out with SQLSTATE 55P03 |
| 2D.8 trial safeguards | 2 | Refused changed, extra, missing and wrong-origin data. Rehearsed the paired scenarios sequentially inside rollback. |

The focused cases are included in the final total. Python 3.12 passed 253 offline and 81 selected PostgreSQL cases. The rollback run excluded the migration round trip, two committed seed trials and the committed service race. Ruff lint and format passed for 90 files and pip check reported no broken requirements. Offline digest remained `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638`.

Before and after, guarded read-only inspection matched all 388 development rows. Maximum xmin stayed 1286 in each development table. The marked test database had zero business rows. Both retained PostgreSQL 16.16, UTC, inactive vector and revision `5e0847b01152`. Both Alembic drift checks detected no new operations.

**Initial review** — Reviewed the [opt-in service trial](../tests/integration/services/test_service_trials.py) and included the exchange target variant in the four-order subset. The test records expected row values and transaction origins, compares all nine tables under lock and deletes only matched primary keys in reverse dependency order. Unexpected state stops cleanup. Committed execution was deferred at this stage until separate approval.

Git whitespace checks passed on five tracked edits and 35 untracked files including earlier checkpoints. Git emitted Windows line-ending conversion warnings.

## Phase 2D.2 · Policy interpretation, eligibility calculations and accounting

- Preserved the uncommitted 2D.1 work on main. Added [policy, accounting and eligibility calculations](business-services.md) with three offline test modules and two PostgreSQL cases. The initial policy test collection failed before the module existed. Corrected Ruff findings in the new files.
- Verified independent overrides, invalid terms and PR06, exact Kolkata boundaries, historical windows, split paise, fee retention, COD verification, zero-value lines, exchange pricing and shared reservations. A ₹2,120 collection supports a ₹2,000 standard return and leaves ₹120 retained. Processing a full cancellation refund would reserve the entire ₹2,120 without changing paid status.
- The guarded rollback fixture checked 248 snapshots and 124 generated unit amounts. All 56 order subtotals, totals and payment statuses reconciled. Used the recorded initiation instant for 11 item refunds and 10 replacements. Checked historical refund amounts and exchange prices from persisted facts. No reconstruction of historical stock or COD verification.
- Python 3.12.5 passed 240 offline tests and 66 applicable PostgreSQL tests, including 86 new offline and two new integration cases. Excluded the migration round trip and both committed trials. Ruff lint passed, 75 files passed formatting and pip check found no broken requirements. The offline SHA-256 remained `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638`.
- Guarded read-only inspections before and after confirmed all 388 development records matched exactly and the marked disposable database had zero business rows. Maximum xmin stayed 1286 in each development table. Both retained PostgreSQL 16.16, UTC, inactive vector and revision `5e0847b01152` with no Alembic drift. No schema, dependency, fixture or approved policy changes. Stop before 2D.3.

- Git whitespace checks passed across four tracked edits and 20 untracked files, including the preserved 2D.1 work. Git reported Windows line-ending conversion warnings.

## Phase 2D.1 · Trusted customer and order reads

- Started on clean main at `f355222` with both database selectors absent. Before and after, guarded read-only inspections matched all 388 development records and found zero business rows on the marked disposable database. Both used the healthy local Compose cluster, PostgreSQL 16.16, UTC, owner shopsphere, inactive vector and revision `5e0847b01152`. The maximum xmin for each development table remained 1286. Both Alembic checks detected no new operations.
- Implemented [three reads](business-services.md), a backend customer context, UTC clocks, immutable results and stable errors. Successful lookup monitoring saw seven SELECTs and only savepoint control statements besides those reads. Unknown, inactive, newly deactivated and cross-owner cases shared one public failure. C32 returned an empty history.
- On shopsphere_test, a session commit released a savepoint after changing a synthetic tier. A second session's injected error reverted only its change. A different PostgreSQL backend saw all nine tables empty while the outer transaction remained active. The fixture rolled back, and final independent inspection confirmed emptiness.
- Initial offline collection failed before the service package existed. The first PostgreSQL run exposed an incomplete expected loader message. The next run caught missing zero padding in the expected tracking reference. Checked both against the existing loader and generator and corrected the new assertions. Ruff flagged clock construction in a default argument, now handled inside the constructor.
- Python 3.12.5 passed 154 offline tests and 64 applicable PostgreSQL tests, including 17 new offline cases and three new integration cases. Excluded the migration round trip and both committed seed trials. No committed service trials. Ruff lint and format checks passed for the Python tree, pip check found no broken requirements and the offline v1 digest was unchanged. No schema, migration, fixture or dependency changes. Stop before 2D.2.

- Git whitespace checks passed for four tracked edits and 13 new files, with Windows line-ending conversion warnings. Ruff format verified 68 files.

## Phase 2C · Authorized local development seeding verified

- Verified the healthy Compose cluster, loopback endpoint, authenticated identity and owner, PostgreSQL 16.16, UTC, public tables, named constraints, inactive vector and revision `5e0847b01152`. Both databases began with zero business rows. Confirmed no user triggers. The v1 digest remained `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638` at `2026-12-09T12:00:00+00:00`.
- Added an independent development selector and exact target and version checks. The first safety run exposed missing conflicting-selector handling. The first read-only development drift check caught a Psycopg placeholder conflict in the disposable-marker pattern. Replaced the wildcard with a prefix check. Repeated drift checks and empty-target inspections passed before insertion.
- Before loading, 137 offline tests passed, including 15 new safety cases. All 64 integration tests passed exclusively on shopsphere_test including the opt-in committed trials. Their cleanup restored emptiness. Ruff lint passed, format verified 55 files and pip check reported no broken requirements. Git whitespace checks passed with Windows line-ending warnings.
- The [development command](../README.md#inspect-or-reproduce-the-development-seed) verified and committed all 388 rows in nine tables. Three distinct fresh PostgreSQL backends performed inspection, repeat apply and inspection. All returned exact matches. A SQLAlchemy listener counted zero INSERT, UPDATE or DELETE statements during this sequence.
- Final SQL checks found zero mismatches for 124 generated amounts and 56 order subtotals, ₹193,234.00 in extended line values, 248 policy snapshots, 12 overrides and 30 consumed approval documents. Both Alembic checks reported no new upgrade operations. Development retained exactly 388 rows and the test database remained empty. Both retained the reviewed revision, owner, UTC and inactive vector. No schema, dependency, fixture or scenario changes. Phase 2D remains deferred.

## Phase 2C.4C · Committed disposable trials verified

- Before testing, authenticated read-only checks found zero rows in every business table of shopsphere and shopsphere_test. Both used PostgreSQL 16.16, UTC, owner shopsphere, revision `5e0847b01152` and inactive vector. Confirmed the test marker and Compose cluster. Development access stayed read-only.
- Added version-confirmed apply and opt-in committed trials. Preserved the 388 v1 records, UUIDs, scenario map and reference instant `2026-12-09T12:00:00+00:00`. Offline SHA-256 remained `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638`.
- Both normal and simulated lost-acknowledgement trials committed real rows. The simulation raised an I/O error immediately after driver commit. No network failure was induced. Each trial checked three distinct PostgreSQL backend IDs, a complete independent read-back and an exact-match retry issuing no inserts, updates or deletes.
- Test-only cleanup revalidated identity, full contents and inserting transaction under lock. Each trial removed its 388 rows in reverse dependency order, committed and verified emptiness independently. Separate rollback tests refused extra records, modified records and a mismatched transaction of origin.
- Pytest passed 122 offline tests and 64 PostgreSQL integration tests including the opt-in trials and guarded migration round trip. Ruff lint passed, format verified 54 files and pip check found no broken requirements. Git whitespace checks passed with Windows line-ending warnings.
- Both Alembic checks reported no new upgrade operations. Final read-only inspection and counts showed nine empty business tables in each database with unchanged revision, owner, timezone and inactive vector. No development load, schema changes or Phase 2D work.

## Phase 2C.4B · Guarded PostgreSQL verification complete

- Before testing, read-only checks matched both databases to the local Compose cluster. Both used PostgreSQL 16.16, UTC, owner shopsphere, public schema, Alembic revision `5e0847b01152`, nine empty business tables and inactive vector. Verified the disposable marker for shopsphere_test. Development was read-only throughout.
- Initial offline safety tests identified the missing loader. Added [guarded commands](synthetic-data.md#postgresql-verification-in-checkpoint-2c4b), exact Core read-back comparison, integration preflight and a locked emptiness check inside the downgrade transaction. No migration revision, model, fixture, dependency or scenario changes.
- The v1 offline digest remained `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638`. The live CLI sequence reported empty, 388 rows verified across nine tables with rollback, then empty. All 124 generated amounts matched. The persisted projection matched including UUIDs and JSONB. SQL item totals agreed with the offline purchase subtotals.
- Exact repetition within one transaction issued no DML. Partial, unrelated, modified, extra and JSON type-conflicting data were refused and preserved. The migration emptiness guard rejected the populated transaction. Interruption after 56 orders and an injected one-paise generated-value discrepancy each rolled back. A second backend received lock timeout SQLSTATE `55P03`.
- Pytest passed 112 offline tests with 59 deselected and 59 PostgreSQL integration tests with 112 deselected. The latter included the guarded migration round trip. Ruff lint passed, format verified 53 files and pip check found no broken requirements. Git whitespace checks passed with Windows line-ending warnings.
- Both Alembic checks reported no new upgrade operations. Final authenticated checks found the same revision, owner, server version, timezone, inactive vector and zero rows in each business table on both databases. No persistent seed load. Further testing across committed connections requires separate approval.

## Phase 2C.4A · Offline ShopSphere v1 verified

- Generated [388 synthetic rows](synthetic-data.md) across the nine table shapes at 2026-12-09T12:00:00+00:00. Mapped [SC01–SC22](seed-scenarios.md) to all seven use cases. Historical facts include opening inventory, initiation offers and cancellation and collection evidence. All 30 approvals are consumed.
- Initial test collection identified the missing package. Validation caught ambiguous approval aliases and a delivery that was only 40 hours overdue at ticket creation. Prefixed approval aliases and corrected the synthetic expected instant to give T08 a 50-hour delay when opened. Added an exact 48-hour rejection case. Completed settlements yield 40 paid and 3 partially refunded orders rather than the initial estimates of 38 and 5.
- Python 3.12.5 loaded Asia/Kolkata. The offline command and fresh-process test reproduced SHA-256 `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638`. Pytest passed 96 offline cases with 49 integration cases deselected. Ruff lint passed and format verified 50 files. Pip check found no broken requirements. Git whitespace check passed with Windows line-ending warnings.
- Offline metadata checks covered required columns, key references and omission of the generated column. No database access, loader, schema or dependency changes. Service execution, replay and concurrent behavior remain untested. Stop here pending separate 2C.4B approval.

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
