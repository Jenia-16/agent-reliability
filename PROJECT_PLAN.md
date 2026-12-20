# Project Plan

## Goal

Build an e-commerce customer support agent with simulated business operations and a reviewable path toward reliable tool use, automated evaluation, observability, and production-oriented engineering. The phases below are planned work, not a claim that those features already exist.

## Development principles

- Target Python 3.12 and keep business rules separate from LLM orchestration.
- Use only original, synthetic, or public project data. Keep secrets in environment variables.
- Validate tool inputs and enforce authorization and business rules outside the LLM. Require approval for sensitive operations.
- Pin compatible dependencies when they are introduced; explain meaningful choices and observed results.
- Complete only the approved phase. Do not commit, push, deploy, or enable paid services without explicit approval.

## Phases

### 1. Repository foundation — complete

**Scope:** Project overview, roadmap, ignore rules, example environment file, and lightweight project logs.

**Learning checkpoint:** Understand how repository documentation, environment templates, and Git ignore rules support safe incremental development.

**Acceptance criteria:** The README distinguishes planned work from implemented work; the plan contains all phases, checkpoints, and acceptance criteria; `.gitignore` excludes local environments, secrets, caches, IDE settings, and generated evaluation outputs while allowing `.env.example`; the two logs are ready for concise updates. No application logic or dependencies are added.

### 2. Database and business service layer — complete

**Scope:** Design the initial data model and implement business services for simulated commerce operations.

**Learning checkpoint:** See how persistence models differ from business rules, and how deterministic services keep policy independent of an LLM.

**Acceptance criteria:** The approved schema and migrations are documented; service functions validate inputs and enforce business rules; tests cover normal cases, edge cases, and failures using synthetic data.

#### 2A. Business requirements and policies — documentation complete

Document ShopSphere's [requirements](docs/requirements.md), [business policies](docs/business-policies.md) and [standard operating procedures](docs/sops.md). See the [development log](docs/development-log.md) for the original Phase 2A scope.

**Learning checkpoint** — Trace a customer request from intent through authorization, item eligibility and approval. Explain policy inheritance, purchase-time preservation and how safe retries prevent duplicate effects.

**Acceptance criteria** — Each original use case maps to a procedure, with illustrative scenarios, safeguards and recorded policy questions.

#### 2B. Database design and local foundation — complete

Finalize the [decisions](docs/decisions.md) and [schema](docs/database-schema.md). Verify local PostgreSQL without creating business tables.

**Learning checkpoint** — Explain how keys protect relationships and why shared entitlements, approval replay and inventory require transactions.

**Acceptance criteria** — Seven use cases and SOPs, thirteen proposed tools, nine tables and a consistent ERD. Verify policy walkthroughs, local configuration, links and whitespace. Record observed results.

#### 2C. Database connectivity, SQLAlchemy models, Alembic migrations and synthetic data — development seed verified

**Learning checkpoint** — Map the schema to versioned migrations and distinguish database constraints from fixture validation.

**Acceptance criteria** — Pin compatible dependencies, verify migrations and reconcile synthetic purchases, policies and failure fixtures.

##### 2C.1. Python database connectivity and project setup — complete

**Learning checkpoint** — Explain how the driver, engine, pool and independent sessions interact. Distinguish an authenticated Python query from TCP reachability.

**Acceptance criteria** — Install the pinned Python 3.12 package, validate settings safely, pass isolated tests and Ruff, verify identity and UTC through a read-only host connection and preserve the local database and volume. Models, migrations and synthetic data remain deferred.

##### 2C.2–2C.3. ORM and initial Alembic migration — Checkpoints A and B complete

**Learning checkpoint** — Compare ORM metadata, reviewed migration operations and actual PostgreSQL enforcement. Explain how nullable composite keys, stored expressions and partial uniqueness behave.

**Acceptance criteria** — Map all nine tables and 111 fields. Verify the migration round trip and representative mutations exclusively on the identified test database. After separate approval, apply the reviewed revision forward only to empty development and compare both catalogs. Revision `5e0847b01152` passed verification with zero business rows and no detected drift. Synthetic datasets remain deferred.

**Outstanding before CI/CD** — Run the test provisioning helper on a fresh disposable PostgreSQL cluster. Verify creation, marking, target validation and refusal to reuse the existing name while preserving the original database.

##### 2C.4A. Deterministic offline fixtures — complete

Generate and audit [ShopSphere v1](docs/synthetic-data.md) in memory. The [scenario map](docs/seed-scenarios.md) connects all seven use cases with SC01–SC22.

**Learning checkpoint** — Reconcile historical eligibility at initiation, distinguish reservations from settlement and explain which facts require evidence beyond the current rows.

**Acceptance criteria** — Reproduce the versioned fingerprint, reconcile all nine record sets, isolate invalid examples and pass offline regressions.

##### 2C.4B. Guarded PostgreSQL verification — complete

**Learning checkpoint** — Distinguish the complete offline fixture digest from a comparison of stored columns. Explain how transaction-scoped locks protect the empty check, why rollback restores the test database and which retry guarantees still require a commit.

**Observed acceptance results** — 388 rows passed read-back on the marked disposable database. Verified exact retry, conflicting data refusal, lock timeout and rollback after success, interruption and read-back failure. Both databases remained at the reviewed revision with zero business rows after testing. See the [verification log](docs/development-log.md).

##### 2C.4C. Committed repeatability on shopsphere_test — complete

**Learning checkpoint** — Distinguish a committed write from receipt of its acknowledgement. Reconnect and inspect before retrying. Explain why test cleanup must establish the origin of rows as well as their contents.

**Observed acceptance results** — Both the normal and simulated missing-acknowledgement trials committed 388 rows, reconciled them independently and repeated apply without writes. Guarded cleanup restored emptiness. All 122 offline and 64 integration cases passed. Both databases remained at the reviewed revision with inactive vector and no business rows. See the [trial details](docs/synthetic-data.md#committed-trials-in-checkpoint-2c4c).

##### 2C. Authorized development seed — complete

**Learning checkpoint** — Distinguish test mutation authorization from an explicit development load. Verify committed data independently before relying on the result.

**Observed acceptance results** — The [development seed](docs/synthetic-data.md#local-development-seed) committed 388 v1 rows to empty shopsphere. Fresh inspection, repeat apply and final inspection matched exactly with zero data writes. The disposable database finished empty. Both databases retained revision `5e0847b01152` and inactive vector. Passed 137 offline and 64 integration cases. Stop before Phase 2D.

#### 2D. Business services, transactions and testing — complete

**Learning checkpoint** — Explain atomicity and how concurrent operations share locks and entitlements.

**Acceptance criteria** — Test authorization, accounting, eligibility, idempotency, rollback, concurrency and simulated failures independently of the LLM. Require tests rejecting changes to operation identity and established approval bindings, including reassignment to another valid approval and altered replay parameters.

##### 2D.1. Service contracts, trusted access, clock and test isolation — complete

**Learning checkpoint** — Explain why an authenticated subject still needs active ownership checks, how aware timestamps preserve instants and how a session commit can release a savepoint without committing the outer transaction. See [business services](docs/business-services.md).

**Observed acceptance results** — Three ownership-scoped reads passed active, inactive, missing and cross-customer cases. A second PostgreSQL backend saw no test rows after a session commit. Passed 154 offline and 64 applicable integration tests. Both drift checks were clean. Development retained 388 matching rows and the disposable database finished empty. See the [verification log](docs/development-log.md).

##### 2D.2. Policy interpretation, eligibility calculations and accounting — complete

**Learning checkpoint** — Explain inclusive Kolkata windows, evaluation at initiation, exact purchase allocations, reserved versus settled funds and shared quantities. See [business calculations](docs/business-services.md).

**Observed acceptance results** — Passed 240 offline and 66 rollback-only PostgreSQL tests. Checked 248 snapshots, 124 unit amounts, 56 orders and initiation terms for 21 item remedies. Both drift checks passed. Development retained the exact 388 rows and the disposable database finished empty.

##### 2D.3–2D.7. Authorized commerce services — complete

| Checkpoint | Implemented and tested |
| --- | --- |
| 2D.3 | Action-specific approvals, trusted decisions, exclusive deadlines and immutable operation binding |
| 2D.4 | Paid and unpaid cancellation, atomic refund creation, rollback and replay |
| 2D.5 | Shared quantities, grouped selection, refund status and simulated settlement |
| 2D.6 | Variant options, exchange checks, inventory reservation and single restoration |
| 2D.7 | Direct and confirmed support tickets, PR01–PR13 priority and owned lookup |

**Learning checkpoint** — Explain why a consumed approval can return an existing outcome, why a failed settlement leaves cancellation intact and how the same purchased unit can be reserved only once. See [service interfaces](docs/business-services.md).

##### 2D.8. Concurrency, recovery and regression — complete

**Learning checkpoint** — Explain why a missing acknowledgement can follow a successful commit, how replay identifies the original refund rows and why cleanup must verify transaction origins.

**Observed acceptance results** — Passed 253 offline tests, 84 rollback-only PostgreSQL tests and one separately authorized [committed O30 trial](tests/integration/services/test_service_trials.py). Five paired scenarios passed. A fresh connection recovered both committed refunds and replay returned the same IDs without an ORM flush. Guarded cleanup and independent inspections confirmed empty test tables and 388 unchanged development rows. Both drift checks passed. See the [verification log](docs/development-log.md).

The service layer is ready for Phase 3 planning. Stop here pending separate approval.

### 3. MCP tools and baseline agent

**Scope:** Expose narrowly scoped business services as MCP tools and connect a configurable baseline agent.

**Learning checkpoint:** Understand tool schemas, input validation, and the boundary between model decisions and application authorization.

**Acceptance criteria:** Tools expose only approved service operations; invalid inputs are rejected; model/provider settings are configurable; tests demonstrate safe tool execution and failure handling.

### 4. Automated evaluation framework

**Scope:** Add deterministic evaluation first, then integrate DeepEval where useful.

**Learning checkpoint:** Distinguish reproducible business checks from model-based quality judgments, and interpret evaluation results without overstating them.

**Acceptance criteria:** A versioned synthetic evaluation set and documented metrics exist; deterministic checks are repeatable; external/model calls are mockable; reports identify failures and limitations.

### 5. LangGraph orchestration and approval workflows

**Scope:** Introduce graph-based workflows, state transitions, and human approval for sensitive operations.

**Learning checkpoint:** Understand explicit agent state, branching, and approval gates.

**Acceptance criteria:** Sensitive actions cannot execute without the configured approval path; authorization is enforced by business services; tests cover approval, rejection, and interrupted workflows.

### 6. Advanced RAG and retrieval benchmarking

**Scope:** Add hybrid retrieval over approved synthetic or public knowledge content and benchmark retrieval quality.

**Learning checkpoint:** Compare lexical and semantic retrieval, and learn how retrieval evaluation differs from answer evaluation.

**Acceptance criteria:** Ingestion and retrieval behavior are documented; benchmark data is reproducible; retrieval changes are evaluated against stated metrics and known limitations.

### 7. Observability and optimization

**Scope:** Add tracing and useful operational measurements, then make measured optimizations.

**Learning checkpoint:** Follow a request through tool, retrieval, and model steps; use measurements to justify optimization.

**Acceptance criteria:** Traces and metrics capture the agreed signals without exposing secrets; configuration is documented; any optimization includes before-and-after evidence from a repeatable method.

### 8. Application integration, CI/CD, and deployment

**Scope:** Integrate the user interface and API, add CI checks, container configuration, and prepare a deployment path.

**Learning checkpoint:** Understand how local application components, automated checks, and deployment configuration fit together.

**Acceptance criteria:** The local workflow is documented; CI runs the agreed checks; container configuration is reproducible; deployment steps and costs/risks are documented. Any external deployment or paid service requires separate explicit approval.

### 9. Documentation and portfolio preparation

**Scope:** Consolidate architecture, setup, evaluation evidence, limitations, and demonstration material.

**Learning checkpoint:** Explain system boundaries, trade-offs, and evidence clearly to another engineer.

**Acceptance criteria:** Documentation matches the implemented system; setup and evaluation can be followed from a clean checkout; claims are supported by observed results; limitations and pending work are explicit.

## Cross-phase completion

At each phase boundary, record meaningful decisions and actual verification results in `docs/decisions.md` and `docs/development-log.md`. Never report checks or metrics that were not run and observed.
