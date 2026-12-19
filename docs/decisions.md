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

## Architecture and phase boundaries

- **2B** uses nine business tables. A unique approval operation UUID groups records without a separate request table. Composite FKs enforce matching references. Transactional services must still check authority, cross-row totals and entitlement. Preserve cancellation if subsequent processing fails.
- **2C** selects and pins Python 3.12 compatible SQLAlchemy, Alembic and driver versions. Confirm Windows timezone data, deterministic allocation rounding, fixture versions and query plans. Exclude entirely free orders from normal initial fixtures. Their payment classification remains open.
- **2D** implements trusted context, transactions, simulations, concurrency and failure tests. Define intervention procedures before enabling recovery of failed cancellation refunds. No automatic recovery of uncertain outcomes.
- **3–5** defer provider/model selection and MCP transport to Phase 3, evaluation data and DeepEval choices to Phase 4 and LangGraph approval interaction to Phase 5. The approval storage contract is already defined.
- **6–9** defer retrieval corpus, vector activation and benchmarking to Phase 6, telemetry and optimization to Phase 7, UI/API, CI and deployment choices to Phase 8 and final evidence to Phase 9. No paid services or deployment approved.
