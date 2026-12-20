# ShopSphere fixtures and transactional verification

Checkpoint 2C.4A produces an in-memory snapshot for [the scenario map](seed-scenarios.md). Run from the repository root with the existing Python 3.12 environment.

```powershell
.\.venv\Scripts\python.exe -m agent_reliability.seed validate
```

The offline command builds a fresh dataset, audits it, prints distributions and a SHA-256 fingerprint, and exits with a nonzero status on failure. It needs no settings, credentials, Docker service or database. Generation uses the standard library and the existing timezone database.

## Fixture identity

- Version `shopsphere-demo-v1`, evaluated at `2026-12-09T12:00:00+00:00` (17:30 in Kolkata).
- Expected SHA-256 `37dc8ff32c3e7121056ac10fb0486d32941d2e0e35e02912a4b0d6b142f87638`.
- UUIDv5 names include the version and stable alias. Approval IDs, logical operation IDs and per-refund retry keys have separate prefixes. An alias is an offline lookup key. Possession of a UUID conveys no authority.
- [Generation](../src/agent_reliability/seed/dataset.py) hashes compact UTF-8 JSON with sorted keys, UUIDs, datetimes and two-decimal amounts converted with Python `str`. The envelope includes the version, ISO reference instant, aliased rows, opening inventory and historical evidence. Scenario prose and the derived database column are excluded. The fingerprint identifies this offline representation only.
- A fresh-process regression pins the result. Investigate any change before intentionally revising the dataset version and fingerprint. Never use the machine clock to reproduce eligibility.

## Actual composition

| Table | Rows | Distribution |
| --- | ---: | --- |
| customers | 35 | 22 standard, 9 silver, 4 gold. 32 active. 21 verified COD destinations. 5 without orders, 16 one-time buyers, 14 repeat buyers |
| products | 35 | 8 Electronics, 9 Clothing, 7 Home and Kitchen, 6 Books, 5 Personal Care. 3 inactive. 25 defaults, 5 return-only overrides, 3 replacement-only overrides, 2 both |
| product_variants | 72 | 13, 32, 11, 6 and 10 respectively. 6 inactive. Closing stock of 0, 1, 2–5, 6–20 and 21+ units occurs on 7, 6, 14, 25 and 20 SKUs |
| orders | 56 | 5 pending, 7 confirmed, 8 shipped, 31 delivered, 5 cancelled |
| order_items | 124 | 16 single-line, 19 two-line, 14 three-line and 7 four-line baskets |
| refunds | 14 | 11 item rows, 3 cancellations. 2 initiated, 3 processing, 7 completed, 2 failed |
| replacements | 10 | 5 same SKU, 2 size, 2 colour, 1 combined. 2 initiated, 2 processing, 5 completed, 1 failed |
| support_tickets | 12 | 2 urgent, 4 high, 4 medium, 2 low. 4 open, 3 in progress, 3 resolved, 2 closed. 7 direct, 5 confirmed |
| action_approvals | 30 | All consumed. 5 cancellations, 10 item-refund selections, 10 replacements and 5 referrals |

Payment methods comprise 20 UPI, 12 credit cards, 8 debit cards, 5 net banking and 11 COD. The 40 paid, 8 unpaid, 2 failed, 3 partially refunded and 3 refunded states reflect actual collections and completed refunds. One two-line selection and fee retention affect this distribution. No order is entirely free.

## Historical evidence and assumptions

The nine tables capture final state. Additional fixture facts support the checks below. They are fictional inputs, outside the ORM rows.

- All names and incidents are invented. Email uses example.com and tracking uses DEMO references. The verified flag describes a simulated refund destination only. No bank details or credentials exist.
- Order history records collection time, COD verification and the pre-cancellation status. Prepaid collection occurs at purchase when successful. COD collection occurs on delivery. Destination verification is assumed constant throughout each recorded history. O55 and O56 were pending, O52–O54 confirmed. No collection follows cancellation.
- The catalogue changed six days before the reference time. The jacket previously allowed 30-day returns. Shirt1 previously cost ₹800 and now costs ₹1,200. Other applicable terms and offers remain stable unless a purchase has explicit line allocations. Inactive catalogue entries were available at their earlier purchases. O31 preserves discontinued goods. Purchase snapshots use versioned complete terms and independent overrides. The Guide explicitly enables restricted returns. Novel inherits the Books exclusion.
- Replacement history records the observed target SKU, active availability and payable price at initiation. X16 uses the original SKU despite the price change. X22 compares the matched target offer of ₹800 with the preserved net. Opening stock is a synthetic baseline for replacement activity with ordinary sales already accounted for. There is no warehouse ledger.
- Initiation reserves units and funds or decrements stock. Completed rows retain consumption. Processing with REVIEW_UNKNOWN retains reservations. A failed row's update time represents confirmed non-fulfilment and one release. Settlement time is the completion timestamp. Intermediate processing transitions are assumed for completed histories. The fixture audit accounts for intermediate reservations even for failed rows.
- Trusted owner context and direct requests are stipulated synthetic facts. Ticket descriptions supply incident reports. T01 combines a disputed payment with a delay. T08 was 50 hours overdue when opened. Historical confirmations were requested ten minutes before initiation, granted five minutes before it and consumed at initiation. Failure afterwards leaves authorization spent.
- Order item prices exclude tax. Net equals price minus discount plus tax. O30 splits a ₹100 discount into two ₹33.33 allocations and one ₹33.34 allocation, with ₹66.67, ₹66.67 and ₹66.66 tax. These are curated exact allocations. PostgreSQL owns the stored net column. The offline package calculates expected amounts without supplying that column.
- Service windows use Kolkata calendar dates with day zero and the final day included. Deadlines and overdue checks use elapsed time. Historical eligibility uses initiation time. Expected delivery may lie in the future.

## Verification boundary

[Validation](../src/agent_reliability/seed/validation.py) checks the fixed history, including chronological balances, stock, shared units, authorization payloads and lifecycle evidence. It also compares rows to a fresh v1 build to reject unrecognized changes. Independently specified examples and the pinned fingerprint guard against generator changes. Offline tests inspect ORM metadata without creating an engine. Invalid variants of the data exist only inside tests.

## PostgreSQL verification in Checkpoint 2C.4B

Follow the [PowerShell sequence](../README.md#verify-the-fixture-on-the-existing-disposable-database). Both database commands require the process selector `SHOPSPHERE_TEST_DB=shopsphere_test` and the exact CLI option `--target shopsphere_test`. Keep ordinary local settings unchanged. The commands do not provision, migrate or repair a database.

- `inspect` uses one repeatable-read, read-only snapshot. It reports empty or exact match. Conflicts and target failures return a nonzero exit status.
- `verify` rechecks the live test identity and acquires a share lock on the revision table and SHARE ROW EXCLUSIVE locks on the business tables in sorted order. Readers can continue. Competing writers must wait. The local lock timeout is 1.5 seconds and the statement timeout is 10 seconds. These limits apply per lock wait and per statement. Transaction end releases locks.
- [Target guards](../src/agent_reliability/migration_target.py) require the approved loopback endpoint, a healthy matching Compose cluster, disposable marker, owner and session identity, PostgreSQL 16, UTC, public schema, inactive vector, reviewed revision and expected tables. The [loader](../src/agent_reliability/seed/loader.py) checks column shapes and the stored expression. A separate Alembic drift check and integration catalogue tests cover the wider schema.
- The empty path inserts SQLAlchemy Core rows in metadata dependency order, omitting the computed column. On a nonempty target, every table must have exactly the expected primary keys and each value must match. A match skips all writes. Missing, extra, modified, unrelated or conflicting rows cause refusal. Investigate the existing state before retrying. No automatic cleanup occurs.
- The offline SHA-256 covers aliases, historical evidence and opening stock. PostgreSQL comparison uses only stored columns, including the generated net calculated independently for each expected item. UUIDs, Decimal amounts, instants and nulls are compared as typed values. JSONB comparisons ignore object key ordering while retaining array order and distinctions such as true versus 1. After equality checks, the audit joins the read-back rows to the original offline evidence to recheck cross-table consistency. PostgreSQL does not independently attest those extra historical facts.

The marked test database started empty. All 388 rows across nine tables matched, including 124 generated net amounts. A second pass inside the transaction issued no writes. Interruption after orders and an injected read-back discrepancy both left zero rows. A competing connection timed out with SQLSTATE `55P03`. Final inspection was empty. The regular integration suite checks emptiness twice to protect its destructive migration round trip.

## Committed trials in Checkpoint 2C.4C

The persistent CLI form is `python -m agent_reliability.seed apply --target shopsphere_test --confirm shopsphere-demo-v1` with the approved interpreter and process selector `SHOPSPHERE_TEST_DB=shopsphere_test`. Use only with explicit authorization. The confirmation identifies the version being committed. The command shares the verification path, including target checks, fingerprint check, locks, exact comparison and read-back audit. Only apply commits. A standalone apply leaves the dataset present. It has no cleanup option and the integration suite will refuse to start on it.

When commit acknowledgement is uncertain, the CLI reports uncertainty and exits with code 2. It never retries automatically. Reconnect using `inspect --target shopsphere_test` with the same process selector. An exact match establishes the expected persisted state. An empty result permits a fresh authorized attempt after checking the target. A conflict or failed inspection requires investigation. Every apply rechecks current records under lock.

The [opt-in integration trials](../tests/integration/test_committed_seed.py) use `--postgres --committed-seed -m integration` with the same selector. Each starts with empty business tables and uses three distinct PostgreSQL backends for apply, read-only inspection and repeat apply. In both trials the initial load committed 388 rows. Independent inspection matched all stored fields, including the 124 generated net amounts. The second apply found an exact match with zero INSERT, UPDATE or DELETE statements.

In the second trial the test called the real driver commit and immediately raised a synthetic I/O error before returning to the loader. PostgreSQL had committed successfully. This exercised reconciliation after a missing acknowledgement. It did not interrupt the network or test a server crash, failover or a commit that never reached PostgreSQL.

Cleanup exists only in the test module. It uses a fresh verified connection, the original cluster and database identity, the pinned v1 digest and the same transaction-scoped locks. It requires a complete row match and checks every row's PostgreSQL `xmin` against the inserting transaction ID recorded during this short trial. That system field identifies the transaction that created the current row version. It is used only during the trial, never as a durable application identifier. Extra rows, modified values and a different origin each caused refusal in isolated tests.

After all checks pass, deletion is restricted to the known primary keys in reverse foreign-key order. Each affected count and final emptiness are checked before committing. A separate connection confirms emptiness afterwards. Any unexpected state aborts cleanup. An interrupted test process may leave committed rows behind. Stop and investigate in that case. No general reset or repair path exists.

No operational services or agent behavior were exercised. See the [approved policies](business-policies.md) and [schema](database-schema.md).

## Local development seed

The existing `shopsphere` database now contains the approved 388 rows. Follow the [PowerShell sequence](../README.md#inspect-or-reproduce-the-development-seed). Set only the process variable `SHOPSPHERE_DEV_SEED_DB=shopsphere`. The exact arguments for both `inspect` and `apply` are `--target shopsphere --confirm shopsphere-demo-v1`. Keep `SHOPSPHERE_TEST_DB` absent. Neither selector belongs in the project configuration file. Unset the development seed selector before tests or Alembic.

Only read-only inspection and confirmed apply are available on development. The loader checks the fixed local endpoint, healthy Compose cluster, database name, owner and session user, absence of a disposable marker, PostgreSQL 16.16, UTC, public schema, inactive vector and revision `5e0847b01152`. The shared guard verifies the tables and column definitions. Apply holds the existing locks while comparing and inserting. It commits an empty-target load only after full read-back and historical reconciliation. No development operation removes or overwrites rows.

A conflict stops the operation. Investigate changed data without altering it. If commit acknowledgement is uncertain, reconnect using the development inspection command only. An exact match confirms the dataset. Any other outcome requires investigation before another authorized attempt. No fault injection or cleanup is permitted on development.

The initial inspection returned empty. The load committed 388 records. Three fresh backends performed inspection, repeat apply and inspection again. All matched and the SQLAlchemy listener saw zero data writes. Independent SQL checked 124 generated amounts and 56 order subtotals with zero mismatches. The combined item subtotal was ₹193,234.00 across all orders, including cancellations and unpaid orders. The persisted JSONB included 248 policy snapshots, 12 non-null overrides and 30 consumed approval documents. The test database retained zero business rows.
