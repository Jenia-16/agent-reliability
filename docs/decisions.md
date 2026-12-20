# Decisions and deferred work

ShopSphere is a fictional support environment for reliable agent workflows. Use Python 3.12, synthetic customer data and configurable models. Keep services independent of orchestration. The [requirements](requirements.md), [policies](business-policies.md), [SOPs](sops.md) and [schema](database-schema.md) specify future behavior.

## Phase 2B business decisions

These approved decisions supersede Phase 2A's pending questions and manual-only replacement scope.

| ID | Decision | Rationale |
| --- | --- | --- |
| P01 | All eligible units, individual lines or selected quantities. No arbitrary refund amounts. | Preserve each unit's entitlement. |
| P02 | Only pending or confirmed orders can be cancelled. Full collection or none. Require collection for standard refunds and verified simulated COD destination where applicable. | Separate cancellation from money movement. |
| P03 | INR Decimal, historical net price including tax, exact split allocations. Standard returns exclude fees. Paid cancellations refund remaining collection including fees. | Reconcile exact balances without rewriting original payment. |
| P04 | UTC instants, Asia/Kolkata dates, delivery day zero and final day inclusive. | Consistent calendar boundaries. |
| P05 | Trusted single-use approval, 30 minutes pending then 15 minutes from grant, exclusive deadlines. | Bind exact parameters and consume atomically. |
| P06 | Simulate verification and processing. Hold uncertain reservations, release only on confirmed non-fulfilment. | Prevent duplicate fulfilment. |
| P07 | Incomplete delivery more than 48 hours after expected time, excluding cancelled orders. | Avoid premature escalation. |
| P08 | Apply preserved reason and remedy rules to damage, defect or incorrect goods. Review exceptions manually. | A claim alone cannot grant a remedy. |
| P09 | Service selects the highest verified PR01–PR13 priority. | Deterministic triage. |
| P10 | Trusted direct human-help request or explicit confirmation. Persist ticket authorization source and request identity. | Distinguish referral from creation. |
| P11 | Same SKU without price comparison. Size, colour and combined exchanges within one product require target price equal to historical tax-inclusive net. | No price adjustments or remedy chains. |
| P12 | Independent versioned return and replacement snapshots with validated attribute overrides. Block missing or invalid terms. | Preserve purchase rights. |
| P13 | Continue independent authorized steps. Stop blocked dependencies. Report each verified result separately. | Prevent false success and duplicated effects. |

## Phase 2C.1 connectivity

- Keep one editable Python 3.12 package under `src`. Pin direct runtime and development dependencies in [pyproject.toml](../pyproject.toml). Setuptools is build-only. Transitive versions may change without a full lockfile.
- Use synchronous SQLAlchemy 2.0 with the Psycopg 3 binary driver to avoid a local compiler. Pass a structured URL directly to the engine so password delimiters remain literal. Read the working directory's local file without interpolation and let explicit environment values override it.
- Create engines on demand with a five-second connection timeout and pooled connection checks. Share the factory, keep sessions independent and leave transaction ownership to callers. The live check uses a read-only transaction and reports identity matches without echoing credentials.
- Keep offline tests separate from live verification. Require an isolated database before any mutation tests. Defer Alembic until migrations. Psycopg installs tzdata transitively on Windows. Revisit a direct pin when implementing calendar rules.

## Phase 2C.2–2C.3, Checkpoint A

- Pin Alembic 1.18.4 with the existing SQLAlchemy and Psycopg versions. Keep the initial revision independent of live model definitions. Import the nine models into one metadata registry for comparison. Only Alembic creates tables.
- Use a dedicated disposable database on the local Compose cluster. Require explicit selection, verified server identity and an ownership marker. The marker protects against accidental targeting in this trusted local environment. It cannot protect against an administrator deliberately changing it. The test database shares the existing volume. Never delete the volume for test cleanup.
- PostgreSQL checks normalized lowercase email with basic address shape, trimmed labels, JSONB object shape, finite monetary values, row consistency, status codes, lifecycle dates and matching keys. The stored net amount is calculated in PostgreSQL. Six query indexes follow the specification. Assess actual query plans later with representative data.
- **Mandatory for Phase 2D** — Preserve each established logical operation, original request, approval association, customer, action and canonical parameters. Test attempted key changes, clearing or replacing an established binding even with another valid pair, changed payloads and identical retries. Allow the first valid cancellation binding and prevent subsequent reassignment. Unique constraints reject duplicate keys and foreign keys verify references. Neither guarantees immutability. No triggers were added.
- Services must also enforce trusted access, exact payload and snapshot semantics, historical eligibility, shared quantities, aggregate balances, prior-state transitions, single approval consumption, replay and locking. Structural test rows exercise individual constraints and do not represent authorized workflows.

## Phase 2C.2–2C.3, Checkpoint B

- Require the explicit Alembic CLI selector `-x target=shopsphere` and an unset test selector for development. Allow only the exact initial upgrade on an empty database and a read-only drift check at the expected revision. Check server identity in the same transaction as the operation. The guard checks the reviewed server version 16.16, so review it when changing the local PostgreSQL version.
- Keep programmatic integration migrations on the explicitly marked disposable database. Reject missing or conflicting selectors. Development and test catalog definitions matched after the upgrade. Development never participates in destructive tests.
- Before CI/CD, exercise the provisioning helper on a fresh disposable cluster and verify that a second call refuses the existing database. The current cluster already had the marked test database.

## Phase 2C.4A offline fixtures

- Keep [v1](synthetic-data.md) in Python with deterministic UUIDv5 identities, a fixed aware reference time and exact INR allocations. The existing environment provides Asia/Kolkata through zoneinfo. No dependency changes were necessary.
- Keep historical offer, collection, cancellation and opening stock evidence outside the nine table shapes. Audit reservations chronologically and bind consumed authorizations to exact groups. Record malformed histories only in isolated tests.
- Pin the offline fingerprint in a fresh-process test. Map scenario prerequisites separately from future service expectations. No loader or target access in this checkpoint.

## Phase 2C.4B rollback-only database verification

- Reuse the disposable target guard and explicit test selector. Recheck server identity in the loader transaction. Require matching owner, public tables and revision, inactive vector and the reviewed column definitions. Keep inspection read-only at repeatable read.
- Serialize writers before testing emptiness with ordered SHARE ROW EXCLUSIVE locks. Bound lock waits to 1.5 seconds and statements to 10 seconds. This simple table-level strategy suits a small, exclusive test dataset. It is separate from the future per-operation locking design.
- Use SQLAlchemy Core metadata ordering and exact comparison of all persisted fields, including the computed net. Historical evidence is available only in the offline fixture. The [loader](../src/agent_reliability/seed/loader.py) checks the approved digest before loading and uses offline facts again during reconciliation. Conflicting data is preserved.
- Refuse nonempty test tables at integration startup and repeat the check under lock in the migration test's Alembic downgrade transaction. The second check closes the gap after preflight. No migration revision changed.
- Observed all 388 rows reconcile and an identical retry issue no writes inside the transaction. Always roll back. A persistent load, retry on a new connection and ambiguous commit recovery remain separately gated.

## Phase 2C.4C committed test verification

- Require the explicit apply command, disposable target, process selector and a confirmation matching the pinned dataset version. Keep verify rollback-only. All commands retain the existing identity checks and comparison rules.
- On uncertain commit acknowledgement, stop and require fresh inspection before retrying. A simulated I/O error after the real commit exercised this path. Both trials returned exact matches on independent connections with zero retry writes.
- Keep committed tests opt-in. Limit cleanup to [the test module](../tests/integration/test_committed_seed.py), using a locked full comparison plus the trial's database identity and PostgreSQL row versions. Remove matching primary keys in reverse dependency order in a single transaction. Never adopt or clean a pre-existing dataset.

## Phase 2C authorized development seed

- Separate the process-only development seed selector from test and Alembic selectors. Require the exact database and pinned version for development inspection and apply. Reject conflicting selectors before I/O. Development seed selection also blocks test provisioning, integration connections and Alembic operations.
- Reuse the local settings, live development identity check, shared transaction, locks and stored-column comparison. Keep rollback trials and the test-only cleanup on the marked disposable database. Reconcile uncertain commits by inspection. No development deletion or repair path exists.
- The approved load committed 388 rows to shopsphere. Independent comparison and a monitored retry verified an exact match with zero data writes. See [reproduction instructions](../README.md#inspect-or-reproduce-the-development-seed).

## Architecture and phase boundaries

- **2B** uses nine business tables. A unique approval operation UUID groups records without a separate request table. Composite FKs enforce matching references. Transactional services must still check authority, cross-row totals and entitlement. Preserve cancellation if subsequent processing fails.
- **Follow-up** — Representative query-plan analysis remains open. Exclude entirely free orders from normal initial fixtures. Their payment classification remains open.
- **2D** implements trusted context, transactions, simulations, concurrency and failure tests. Define intervention procedures before enabling recovery of failed cancellation refunds. No automatic recovery of uncertain outcomes.
- **3–5** defer provider/model selection and MCP transport to Phase 3, evaluation data and DeepEval choices to Phase 4 and LangGraph approval interaction to Phase 5. The approval storage contract is already defined.
- **6–9** defer retrieval corpus, vector activation and benchmarking to Phase 6, telemetry and optimization to Phase 7, UI/API, CI and deployment choices to Phase 8 and final evidence to Phase 9. No paid services or deployment approved.
