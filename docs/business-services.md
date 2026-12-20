# ShopSphere business services

## Checkpoints 2D.3–2D.8 — Authorized operations

### Calling the services

The [package](../src/agent_reliability/services/) exports synchronous services. Construct them in trusted application code with the existing session factory and optional clock. Only the backend allocates a stable UUID per request, supplies the authenticated subject, observes consent and records simulated outcomes. The immutable approval contains private binding information for the backend. Show the customer the relevant proposal details. Never forward the entire approval, session, raw exceptions or trusted methods to a model.

| Interface | Purpose |
| --- | --- |
| `OrderService.get_customer`, `list_customer_orders`, `get_order` | Active-owner reads, tracking and replacement history |
| `search_policy(category, remedy)` | General return or replacement terms for one category |
| `ApprovalService.get_approval`, `grant_approval`, `reject_approval`, `expire_approval` | Trusted backend decisions and recovery, inherited by the action services |
| `CancellationService.request_cancellation`, `cancel_order` | Propose, then cancel with any associated refund |
| `RefundService.check_refund_eligibility`, `request_refund`, `initiate_refund`, `get_refund_status` | Evaluate lines, bind a selection and retrieve each outcome |
| `ReplacementService.check_replacement_eligibility`, `list_replacement_options`, `request_replacement`, `initiate_replacement` | Check a target, list available variants and reserve one approved choice |
| `TicketService.recommend`, `explicit_help`, `request_ticket`, `create_support_ticket`, `get_support_ticket` | Classify a referral, authorize it through either permitted path and retrieve its outcome |
| `ProcessingService.advance_refund`, `advance_replacement` | Trusted simulated processing only |

For a refund inquiry, supply a reason string to assess all remaining units or a tuple of `Selection(item_id, quantity, reason)` for individual lines. Explicitly select the desired positive lines after reviewing exclusions. The caller stores one operation UUID and the original proposal across requests.

```python
# Trusted application, with an authenticated context and owned order line.
service = RefundService(session_factory)
lines = (Selection(item_id, 1, "damaged"),)
decisions = service.check_refund_eligibility(context, order_reference, lines)
if all(line.decision.eligible for line in decisions):
    pending = service.request_refund(context, operation_id, order_reference, lines)
    # End this step. Display exact quantities, INR amounts and destination.

# Separate backend call, only after verified confirmation of this exact proposal.
approved = service.grant_approval(context, pending)
if approved.status == "approved":
    results = service.initiate_refund(context, approved)
```

### Authorization and replay

Action-specific request methods construct pending approvals from the current owned purchase or verified referral. They reject repeated item IDs, sort selections by UUID and bind precise quantities, reasons, decimal strings, currency, destinations and target prices as applicable. Canonical JSON preserves array order and distinguishes numbers from booleans. The approval ID, operation, subject, action and document must match persisted values. A caller-supplied status grants no rights.

Pending approval lasts 30 minutes. Grant replaces the deadline with 15 minutes from grant. Equality is too late. Grant and reject handle elapsed deadlines explicitly. Execution checks the deadline after locking, even when stored status has not been refreshed. Failed execution rolls back the transaction. Use the explicit expiry method to persist elapsed status separately. There is no background expiration job.

Each mutation owns a session transaction. Identical authorized replay returns existing rows, including individual processing or failure outcomes. Never recompute a consumed request from today's price, window or stock. A new attempt after confirmed failure requires a new operation and fresh approval. Cancellation reimbursement failures need manual handling. A service-session flush guard rejects edits outside permitted lifecycle fields, including changed row keys, reassigned approval pairs and clearing a cancellation binding. This guard covers the service ORM path. Privileged direct SQL or bulk updates can bypass it.

### Money, inventory and simulated outcomes

- Pending and confirmed orders can cancel once. An unpaid cancellation has no refund. Paid cancellation reserves the remaining collected balance including fees in the same transaction. Completion updates payment status and preserves original collection. Subsequent refund failure leaves cancellation in force.
- Refund initiation rechecks every selected line and the combined total. Each row has its own refund ID and retry key. One approval covers the group. Refund and replacement checks subtract the same item reservations.
- A replacement uses one purchased item and target variant. Only matching exchange prices enter the proposal. Same SKU omits the target price. An approved initiation decrements available stock. Later catalogue changes cannot rewrite a persisted outcome.
- Simulated events are `start`, `uncertain`, `complete` and `confirmed_failure`. Completion requires processing. Uncertainty keeps a review marker and all reservations until a trusted resolution arrives. Never automatically retry it. Confirmed failure releases the reservation and restores replacement stock once. Terminal repeats have no additional effect. Completion never restocks returned goods.

### Support and multi-step requests

Trusted application code supplies a `Referral`. Structured `Report` values represent what the customer reported, including suspected unauthorized payment and account compromise. The service does not parse free text to establish incidents. It checks related failed or completed remedies, delivery state and delay, historical policy and unavailable replacement options against stored facts. Lowest PR number selects the highest tier and breaks ties. A recommendation creates no ticket. An explicit human-help request requires a backend-issued `ExplicitHelp` bound to the canonical request. Otherwise use a confirmed referral approval. A complaint about replacement goods goes to human review using the original purchased item and the completed replacement evidence.

For independent goals call services separately. A failed or unresolved prerequisite stops its dependent step. A tracking read for another owned order remains available. A coordinator must retain individual results and approvals. No agent workflow is implemented here.

### Transactions and recovery

Use the default PostgreSQL READ COMMITTED isolation. Acquire a transaction-scoped advisory lock on the signed first 64 bits of the operation UUID before checking the active customer, matching approval and ticket. This protects a key that has no row yet. A prefix collision only serializes unrelated operations. Identity comparisons always use the full UUID. All participating writers must follow this convention.

Lock the order, purchased lines, refund rows, replacement rows, then applicable product and variant rows. Sort UUIDs within each group. The order protects the aggregate payment. Locking all purchased lines and product variants trades some throughput for simple consistent rechecks. The customer and product use shared locks during verification. Locks end with each call, before customer interaction. Lock waits are bounded to three seconds. Queries for eligibility can briefly block concurrent writers.

An error during commit returns `COMMIT_OUTCOME_UNKNOWN`. Reconnect with the original identity, inspect the approval and persisted outcomes, and reconcile the exact request. Direct tickets retain their original authority. Never invent a new key to resolve an unknown outcome. The application must keep the original parameters and identity across transport failures.

The [rollback tests](../tests/integration/services/test_reliability.py) include fault injection and a second backend contending for the same advisory lock. The [separate trial harness](../tests/integration/services/test_service_trials.py) uses four orders with no prior remedies. Its serial rehearsal and cleanup refusal tests run inside an outer rollback. Each committed run requires separate approval.

### Verified committed behavior

The corrected trial used two PostgreSQL backends on the marked disposable database. Each pair started at a barrier. The checks assert outcomes without assuming which worker wins.

| Competing operations | Observed invariant |
| --- | --- |
| Same O41 cancellation twice | Both callers received the same cancellation and positive refund with the same refund ID. |
| O09 refund and replacement for one unit | One request was ineligible. One approval was consumed and one remained approved. |
| Two O08 lines targeting one unit of stock | One replacement took the last unit. The other was ineligible and stock reached zero. |
| Two confirmed failures for the winning replacement | Both callers received the same failed result and stock returned to one. |
| Direct ticket and approval using the same request key | One operation succeeded and the other reported an identity conflict. |

For O30 the driver committed two item refunds before the harness raised a simulated I/O error. The service reported `COMMIT_OUTCOME_UNKNOWN`. A fresh connection found exactly two initiated rows for one unit each, ₹933.34 and ₹933.32, with separate retry keys and one consumed approval. Both targeted the original payment source. Replaying the original approval returned the same refund IDs without flushing ORM changes. This exercises a lost acknowledgement after a real commit. It does not simulate a server crash or prove payment settlement.

Cleanup checked the database identity, complete stored values and transaction origins against the trial manifest under writer locks. It removed only verified primary keys in reverse dependency order. Independent inspection found all nine business tables empty. See the [verification log](development-log.md).

## Checkpoint 2D.2 — Policy interpretation and accounting

The [approved rules](business-policies.md) drive three calculation modules. They accept trusted facts already scoped to one purchase or line. They do no database I/O. An eligible decision grants no authority and reserves nothing.

### Purchase terms and historical checks

Use [policies.py](../src/agent_reliability/services/policies.py) to resolve one remedy at a time. For example, a Home and Kitchen product can extend returns while keeping its independent replacement window.

```python
from agent_reliability.services.policies import resolve_policy

returns = resolve_policy("Home and Kitchen", "return", {"window_days": 21})
replacements = resolve_policy("Home and Kitchen", "replacement")
assert (returns.window_days, replacements.window_days) == (21, 10)
```

Defaults, partial override fields and complete merged terms are validated separately. Omitted fields inherit. Explicit lists replace inherited lists. Clearing a window requires consistent disabled terms. Version metadata belongs to trusted purchase logic.

For a purchased line, `read_snapshot` accepts only complete schema 1 documents with a recognized policy revision. The revision registry supplies the applicable vocabulary. Windows, enabled flags and selections come directly from that snapshot. No live catalogue lookup fills gaps. A new revision needs review before use. The strict parser raises ValueError on invalid documents. The decision interface returns `POLICY_UNAVAILABLE` with PR06. A valid exclusion returns `POLICY_DISABLED`. A defect in one snapshot leaves the other remedy independent.

`check_terms` samples the injected clock once. For a historical remedy, pass its recorded `created_at` to `check_terms_at`. A later settlement or review date cannot move the original claim outside the window. Reject evaluation before delivery, then compare Asia/Kolkata calendar dates. Delivery at 20:00 UTC on December 1 falls on December 2 locally. A seven-day window remains open through December 9 local time and expires at 18:30 UTC on December 9.

### Money and shared quantities

[accounting.py](../src/agent_reliability/services/accounting.py) validates finite nonnegative Decimal inputs at exact paise precision. It rejects fractional paise and values beyond NUMERIC(12,2). `unit_net_amount` applies tax and discount allocations once. `order_total` sums quantity times net before adding fees. Two units at ₹933.34 and one at ₹933.32 total ₹2,800.00 before fees.

Pass all refunds on one order to `payment_balance`. Original collection must be full or zero. With zero collection, supply the failed-collection flag to distinguish failed from unpaid. Entirely free orders remain deferred.

| Example | Retained | Available | Payment status |
| --- | ---: | ---: | --- |
| ₹2,120 collected including ₹120 fees | ₹2,120 | ₹2,120 | paid |
| Full ₹2,120 cancellation refund processing | ₹2,120 | ₹0 | paid |
| ₹2,000 standard return completed | ₹120 | ₹120 | partially_refunded |
| Full ₹2,120 cancellation refund completed | ₹0 | ₹0 | refunded |

Available funds are an order-level ceiling. The ₹120 left after returning both units cannot be claimed as an item refund. Cancellation accounting includes remaining collected fees. A failed cancellation refund requires manual intervention even when the arithmetic shows an available balance.

`remaining_quantity` takes item refunds and replacements scoped to the same purchased line. Exclude order-level cancellation refunds. Initiated and processing records reserve units, including processing with uncertain outcomes. Completion consumes them permanently. Only confirmed failure releases them. Unknown states and negative aggregate balances or quantities raise ValueError. Three bought less one refund and one replacement leave one. A processing reservation consumes that last available unit.

### Per-line decisions

[eligibility.py](../src/agent_reliability/services/eligibility.py) returns frozen decisions with a code, optional review suggestion and applicable monetary details. Supply the relevant snapshot, delivery instant, requested quantity and reason, reconciled remainder and historical unit net. These are internal calculations. The caller must establish ownership and derive trusted inputs.

- `refund_decision` checks collection, shared quantity, item amount and available payment. Prepaid uses the original source. COD requires verified destination state. Zero-value units produce no monetary refund.
- `replacement_decision` derives the type from SKU, base product, size and colour. Pass combined product and variant availability and target stock. Unavailability can suggest PR09. For exchanges, `price_matches` compares the target tax-inclusive offer with historical unit net exactly. An ₹800 purchase admits an ₹800 exchange and rejects ₹799.99 or ₹800.01. The same SKU skips price comparison, including zero-value units.
- For historical price checks use the preserved target offer from the action parameters. No later catalogue price or current inventory can establish past availability. The [integration checks](../tests/integration/services/test_calculations.py) use persisted amounts, terms, creation instants and offers. They do not reconstruct historical stock, verification or collection timing.

**Learning checkpoint** — Explain how a payment can be fully reserved while still paid, why a current ₹1,200 SKU can replace an ₹800 purchase, and why a completed return can leave a positive balance without any refundable items.

## Checkpoint 2D.1 — Customer and order reads

The initial [service package](../src/agent_reliability/services/) implemented the first three reads in the [requirements](requirements.md). It applies the access rules in [SOP-01](sops.md). Authentication infrastructure and tool transport remain deferred.

### Trusted application wiring

The backend resolves an authenticated subject from its trusted session. Only application code constructs `CustomerContext` with that UUID and injects the session factory and clock. Never deserialize a context from a request, merge tool arguments into it or expose the factory, clock or service object to the model. Python callers with access to the constructor can create a context, so the application must control that boundary. Type checking alone cannot authenticate a caller.

```python
from agent_reliability.services import CustomerContext, OrderService

# Both dependencies come from the trusted application.
service = OrderService(session_factory)
customer = CustomerContext(verified_session.customer_id)
profile = service.get_customer(customer)
history = service.list_customer_orders(customer)
if history:
    latest = service.get_order(customer, history[0].order_reference)
```

Each call opens a fresh session transaction. A single SELECT checks the current active owner and returns the data together. No lookup grants authority for the next call. A left join preserves the active customer row when their history is empty. Detail queries join through the owned order to its purchased items and replacement records. Discontinued catalogue entries remain visible in history.

| Method | Immutable result |
| --- | --- |
| `get_customer(context)` | `CustomerSummary` with membership tier and observation time. Tier confers no benefits. |
| `list_customer_orders(context)` | Tuple of `OrderSummary` with reference, status, order time, INR total and observation time. Newest first, ties by reference. |
| `get_order(context, order_reference)` | `OrderDetails` with summary, payment status, optional tracking and dates, and a tuple of purchased lines with replacement quantities and statuses. |

Results contain no ORM relationships, contact information, approval keys or credentials. Amounts use Decimal. Missing tracking and dates remain None. The purchased line UUID identifies a line within its order and never establishes ownership.

### Failure handling

- `INVALID_REQUEST` covers malformed references before database access. References must be printable, trimmed strings of 1–40 characters. Matching is exact and does not depend on the demo prefix.
- `NOT_FOUND_OR_UNAUTHORIZED` covers missing and inactive customers, another customer's order and unknown well-formed references. Return only the public code. Do not serialize exceptions or tracebacks.
- `SERVICE_UNAVAILABLE` hides SQLAlchemy failure details. There is no automatic retry.

### Deterministic time

`SystemClock` reads UTC. Inject `FixedClock(aware_instant)` into the service for repeatable tests. Aware values are converted to UTC while preserving the instant. Naive values are rejected. Each call samples its clock once at entry. The observation time describes the application read request, not a historical database query. Order timestamps come from stored records. No customer input controls time.

### Isolation and learning checkpoint

The [fixture](../tests/integration/services/conftest.py) joins the existing guarded test connection. The outer transaction owns all 388 synthetic rows. SQLAlchemy's `join_transaction_mode="create_savepoint"` gives each session a nested rollback point. A session commit releases its savepoint. A session failure rolls back to that point. The enclosing test still controls visibility and rolls everything back.

The [containment test](../tests/integration/services/test_isolation.py) changes a synthetic tier, commits the session, then raises an error during a second change. The first change remains visible inside the outer transaction. An independent verified backend sees empty tables. The suite checks emptiness after rollback. This covers sessions bound to that connection. Code that opens a new engine or commits the outer connection directly would bypass this arrangement and must stay out of service tests.

The full fixture loader holds table locks until rollback. This setup cannot demonstrate committed races or lost commit acknowledgement. Those trials require separate review and authorization. See the [verification log](development-log.md) and [test instructions](../README.md).

### Observed examples

At the fixed v1 reference instant, C02 returned silver membership and orders SS-26-10046, SS-26-10002 and SS-26-10032 in that order. The last was shipped with tracking DEMO-TRACK-0032. C32 returned an empty tuple. C02 requesting C01's SS-26-10001 received the same failure as an unknown reference. These aliases are only test labels.

Seven successful calls issued seven SELECTs and savepoint control statements. The [lookup tests](../tests/integration/services/test_lookups.py) also verified missing tracking, discontinued catalogue history, immutable lines and a completed replacement.

**Learning questions**

1. Why must every order lookup verify the current active owner even after a successful customer lookup?
2. How does the left join distinguish an empty history from a denied request?
3. Why can a session see a changed tier after commit while another connection still sees no rows?
4. Why does a fixed clock preserve the instant when converting a local timestamp to UTC?
