# ShopSphere database design

Phase 2B specifies nine PostgreSQL 16 business tables. No DDL has been applied. Read with the [policies](business-policies.md) and [SOPs](sops.md). The future service owns trusted session checks, policy decisions and transactions. No direct database access for the agent.

## ERD and column dictionary

The diagram lists every column. `money_inr` is diagram shorthand for `NUMERIC(12,2)`, never PostgreSQL MONEY. Every field is NOT NULL unless marked nullable. PK means UUID primary key with `gen_random_uuid()`. UK denotes single-column uniqueness. FK includes participation in composite references described below. All references use ON DELETE RESTRICT. Optional references permit absence only under the stated rules. Minimum child counts for products and orders are service invariants.

```mermaid
erDiagram
    customers ||--o{ orders : places
    customers ||--o{ support_tickets : owns
    customers ||--o{ action_approvals : grants
    products ||--|{ product_variants : contains
    product_variants ||--o{ order_items : purchased_as
    orders ||--|{ order_items : contains
    orders ||--o{ refunds : receives
    order_items o|--o{ refunds : returned_as
    order_items ||--o{ replacements : remedied_by
    product_variants ||--o{ replacements : supplied_as
    orders o|--o{ support_tickets : concerns
    order_items o|--o{ support_tickets : concerns
    action_approvals o|--o| orders : cancels
    action_approvals ||--o{ refunds : authorizes
    action_approvals ||--o| replacements : authorizes
    action_approvals o|--o| support_tickets : confirms
    customers {
        uuid customer_id PK
        varchar(150) name
        varchar(255) email UK
        varchar(20) membership_tier
        boolean refund_destination_verified
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    products {
        uuid product_id PK
        varchar(200) name
        varchar(50) category
        text description "nullable"
        jsonb return_policy_override "nullable"
        jsonb replacement_policy_override "nullable"
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    product_variants {
        uuid variant_id PK
        uuid product_id FK
        varchar(100) sku UK
        varchar(30) size "nullable"
        varchar(50) colour "nullable"
        money_inr current_price
        integer stock_quantity
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    orders {
        uuid order_id PK
        varchar(40) order_reference UK
        uuid customer_id FK
        varchar(20) order_status
        varchar(20) payment_method
        varchar(25) payment_status
        money_inr item_subtotal
        money_inr shipping_charge
        money_inr platform_fee
        money_inr total_amount
        money_inr amount_paid
        timestamptz ordered_at
        timestamptz expected_delivery_at "nullable"
        timestamptz shipped_at "nullable"
        timestamptz delivered_at "nullable"
        timestamptz cancelled_at "nullable"
        varchar(100) tracking_reference "nullable"
        uuid cancellation_approval_id FK, UK "nullable"
        uuid cancellation_idempotency_key FK, UK "nullable"
        timestamptz updated_at
    }
    order_items {
        uuid order_item_id PK
        uuid order_id FK
        uuid variant_id FK
        integer quantity
        money_inr unit_price_at_purchase
        money_inr unit_discount
        money_inr unit_tax
        money_inr unit_net_amount "stored generated"
        jsonb return_policy_snapshot "nullable"
        jsonb replacement_policy_snapshot "nullable"
        timestamptz created_at
    }
    refunds {
        uuid refund_id PK
        uuid order_id FK
        uuid order_item_id FK "nullable"
        uuid approval_id FK
        uuid operation_id FK
        varchar(30) refund_type
        integer quantity "nullable"
        money_inr refund_amount
        varchar(30) refund_destination_type
        varchar(50) reason_code
        varchar(20) status
        uuid idempotency_key UK
        varchar(50) failure_code "nullable"
        timestamptz created_at
        timestamptz updated_at
        timestamptz completed_at "nullable"
    }
    replacements {
        uuid replacement_id PK
        uuid order_item_id FK
        uuid replacement_variant_id FK
        uuid approval_id FK, UK
        integer quantity
        varchar(30) replacement_type
        varchar(50) reason_code
        varchar(20) status
        uuid idempotency_key FK, UK
        varchar(50) failure_code "nullable"
        timestamptz created_at
        timestamptz updated_at
        timestamptz completed_at "nullable"
    }
    support_tickets {
        uuid ticket_id PK
        uuid customer_id FK
        uuid order_id FK "nullable"
        uuid order_item_id FK "nullable"
        uuid approval_id FK, UK "nullable"
        varchar(30) authorization_source
        varchar(50) reason_code
        text description
        varchar(10) priority
        varchar(20) status
        uuid idempotency_key UK
        timestamptz created_at
        timestamptz updated_at
        timestamptz resolved_at "nullable"
    }
    action_approvals {
        uuid approval_id PK
        uuid operation_id UK
        uuid customer_id FK
        varchar(30) action_type
        jsonb action_parameters
        varchar(20) status
        timestamptz created_at
        timestamptz approved_at "nullable"
        timestamptz expires_at
        timestamptz consumed_at "nullable"
    }
```

## Relational constraints

Use named CHECK constraints for controlled VARCHAR values, finite non-negative monetary values, nonblank text when present, JSONB object shape and row-local consistency. Require canonical identifiers, trimmed labels and exact codes. Store all instants as TIMESTAMPTZ with UTC sessions. Default created_at and initial updated_at to the current instant. Services maintain updated_at on change, never before creation or ordering and never before recorded lifecycle events. Require explicit business values unless a default or generated value is specified.

### customers

Unique normalized email. Require valid nonblank name and email. Membership is `standard`, `silver` or `gold` and conveys no benefits. Default refund_destination_verified to false and is_active to true. Store no destination credentials.

### products

Use the five canonical category labels in the [policy table](business-policies.md). Optional overrides are separate partial JSONB objects. Default is_active to true. Require at least one variant in the same creation transaction. Deactivate catalogue records rather than deleting history.

### product_variants

product_id references products. SKU is unique. Enforce `UNIQUE NULLS NOT DISTINCT (product_id, size, colour)` including the default variant with both attributes absent. Normalize attributes before insertion. Preserve product association, SKU, size and colour once purchased. New identities require new variants. Default is_active to true. Require stock_quantity >= 0. current_price is the tax-inclusive payable catalogue price per unit excluding shipping and platform fees.

### orders

customer_id references customers. Keep unique customer-facing order_reference separate from internal order_id. Add UNIQUE (order_id, customer_id) for ticket ownership. Reference action_approvals (approval_id, operation_id, customer_id) with (cancellation_approval_id, cancellation_idempotency_key, customer_id). Both nullable cancellation identifiers and cancelled_at must all be present exactly for cancelled orders and absent otherwise.

- order_status follows pending → confirmed → shipped → delivered. Only pending or confirmed may also transition to cancelled. Delivered and cancelled are terminal.
- Require shipped_at exactly for shipped or delivered, delivered_at exactly for delivered. Require ordered_at <= shipped_at <= delivered_at where present. Require cancellation and expected delivery at or after ordering when present. Tracking is optional.
- payment_method is `upi`, `credit_card`, `debit_card`, `net_banking` or `cod`.
- payment_status follows unpaid → paid or failed, failed → paid on successful collection retry, paid → partially_refunded or refunded, partially_refunded → partially_refunded or refunded. Refunded is terminal. Block new collection on cancelled orders.
- Require `total_amount = item_subtotal + shipping_charge + platform_fee` and `0 <= amount_paid <= total_amount`. Unpaid and failed have zero collection. Paid, partially_refunded and refunded require full positive original collection. Preserve amount_paid after collection. No partial collection.
- Services require one or more items, reconcile subtotal and change payment status using completed refunds only. Positive retained balance after some refund means partially_refunded, zero retained after full reimbursement means refunded. Reservations do not change payment status.

### order_items

order_id references orders and variant_id references product_variants. Add UNIQUE (order_id, order_item_id). Require quantity > 0 and unit_discount <= unit_price_at_purchase. Define unit_net_amount as `NUMERIC(12,2) GENERATED ALWAYS AS (unit_price_at_purchase - unit_discount + unit_tax) STORED`. Purchase price excludes tax. Net includes product tax. Preserve all purchase values, quantities, variant identity and snapshots. Reconcile `item_subtotal = sum(quantity × unit_net_amount)` with split rows for residual paise. Nullable snapshots represent legacy or failure fixtures only.

### refunds

order_id references orders even when no item exists. Reference order_items (order_id, order_item_id) using the matching pair. Reference action_approvals (approval_id, operation_id) with both fields together.

- `item_return` requires a non-null order_item_id and explicitly non-null quantity > 0. Use the historical return reason and exact quantity × unit_net_amount. Require a positive refund_amount within the unreserved balance.
- `order_cancellation` requires null item and quantity. Use `order_cancellation` as the cancellation reason. Refund the remaining collected balance including fees under the order's cancellation approval.
- refund_destination_type is `original_source` or `verified_cod`. Services check method and simulated verification.
- Unique idempotency_key identifies one persisted row. Enforce UNIQUE (operation_id, order_item_id) and a partial unique index on (operation_id) WHERE order_item_id IS NULL. The latter closes the null-item gap. Services forbid mixing refund types or orders within an operation and prevent repeated cancellation reimbursement across operations.

### replacements

order_item_id references order_items. replacement_variant_id references product_variants. Reference action_approvals (approval_id, operation_id) with (approval_id, idempotency_key). Require quantity > 0 and one item and target per operation. replacement_type is `same_product`, `size_exchange`, `colour_exchange` or `size_colour_exchange`. Services validate historical reason/type compatibility, same base product, changed attributes, active target, stock and remaining units. Only exchanges compare target current_price to historical unit_net_amount. Same SKU skips price comparison.

### support_tickets

customer_id references customers. Reference orders (order_id, customer_id) and order_items (order_id, order_item_id) with matching columns. Require order_item_id IS NULL OR order_id IS NOT NULL. General tickets can omit both. Composite references use ordinary MATCH SIMPLE semantics, so the explicit item guard matters.

Reference action_approvals (approval_id, operation_id, customer_id) with (approval_id, idempotency_key, customer_id). Require `authorization_source = explicit_request` exactly when approval_id is null, otherwise require `confirmed_approval`. Both paths require a unique trusted request key. An explicit request must be verified independently of model input.

Require a nonblank description, primary reason_code PR01–PR13 and priority `urgent`, `high`, `medium` or `low` per the highest applicable [priority rule](business-policies.md). Status values are `open`, `in_progress`, `resolved` and `closed`. Require resolved_at for resolved, absent for open and in_progress. Closed may retain a resolution timestamp. Require created_at <= resolved_at <= updated_at when present.

### action_approvals

customer_id references customers. operation_id is unique, immutable and supplied by the trusted application. Add UNIQUE (approval_id, operation_id) and UNIQUE (approval_id, operation_id, customer_id) solely as composite FK targets. This prevents inconsistent approval/operation pairs and additionally binds customer where present. Services check the owner through the purchase for refunds and replacements and validate the authorized action in every path.

| State | Required timestamp rules and transitions |
| --- | --- |
| pending | approved_at and consumed_at absent. expires_at equals created_at + 30 minutes. Allow approval or rejection strictly before expiry, otherwise expire. |
| approved | created_at <= approved_at < created_at + 30 minutes. Replace expires_at with approved_at + 15 minutes. No consumption yet. May become consumed or expired. |
| consumed | Require approved_at and approved_at <= consumed_at < expires_at. Terminal. |
| rejected | No approval or consumption. Keep pending deadline. Terminal. |
| expired | No consumption. Preserve applicable deadline and any prior approved_at. Terminal. |

Always require expires_at. Apply the corresponding deadline equation and approval-grant bounds across states. Enforce row shape in PostgreSQL and transitions against locked prior state in services. Check the trusted current instant after lock acquisition even if persisted status is stale. Equality is expired.

## JSONB contracts

Version-controlled category defaults and effective policies use flat objects. Validate defaults first. Validate partial overrides separately for known attributes, exact types, canonical codes and duplicate-free lists. Omitted attributes inherit, explicit null clears a window and lists replace entirely. Merge in Python and validate the complete result again. Version metadata is assigned by trusted purchase logic, never by overrides.

Example Books purchase snapshots, with illustrative version labels, in return then replacement order.

```json
{"schema_version":1,"policy_version":"books-v1","allowed":false,"window_days":null,"allowed_reasons":[]}
```

```json
{"schema_version":1,"policy_version":"books-v1","allowed":true,"window_days":7,"allowed_reasons":["damaged","defective","incorrect_product"],"allowed_types":["same_product"]}
```

Require boolean allowed, window_days and allowed_reasons for both. Require allowed_types only for replacements. Enabled policies need positive integer days and nonempty compatible lists per the [canonical reasons and types](business-policies.md). Reject unusable reason/type combinations. Disabled policies require false, null days and empty lists. An explicit enable must supply all missing valid terms. Preserve schema_version for structure and policy_version for the effective rule revision. Validate supported complete snapshots on read. Missing or corrupt terms block automation and prompt PR06 review.

### Approval parameters

Require an object with schema_version and exactly the validated fields for the relational action_type below. Bind immutable customer, operation and action columns to the canonical payload. Use UUID strings, positive integer quantities, INR decimal strings with two fractional digits, canonical reason codes and deterministic item ordering. Reject unknown keys, duplicate items and changed parameters. Bind relevant monetary values and verified destination type, never credentials.

| action_type | Bound parameters |
| --- | --- |
| `cancel_order` | Order ID, cancellation refund amount including fees, currency and destination type if payable |
| `initiate_refund` | Order ID, sorted items with order item ID, quantity, reason and amount each, total, currency and destination type |
| `initiate_replacement` | Order item ID, target variant ID, quantity, type, reason and historical net price, plus matched target price for exchanges |
| `create_support_ticket` | Optional order and item IDs, reason and exact description |

A trusted explicit ticket request uses the same canonical ticket fields stored on the ticket, plus customer, authorization source and request identity. Preserve original request fields for replay. Service-derived status and priority are outcomes.

## Request identity and safe replay

Use a stable backend UUID per logical request. approval_id identifies the authorization. operation_id identifies the request. For cancellation use cancellation_idempotency_key, for replacements and tickets use idempotency_key as that same operation UUID. A direct ticket needs no approval row. Keep its key unique in tickets and check for conflicting authorized operations before use. The trusted backend allocates keys, never the model. There is no global cross-table unique constraint for direct tickets.

1. Authenticate and verify current access. Look up the original operation and compare customer, action, targets and canonical parameters before deciding whether fresh authorization is needed. Possession of a UUID grants nothing.
2. An identical committed replay returns the existing authorized results, even after approval consumption or terminal failure. No new effects. Reject changed payloads, mismatched approval pairs and new operations using consumed approvals.
3. For one grouped refund bind one approval to one order and selection. Atomically create one row per selected line with independent refund_id and row idempotency_key. Validate all lines before committing. Replay returns the whole group, including individual processing outcomes. Never partially initiate a changed selection.
4. For a paid cancellation the cancellation operation also owns its order-level refund. For an unpaid cancellation there is no refund row. Replaying either returns the existing cancellation and any associated refund. A subsequent processing failure never reverses cancellation.
5. A genuinely new attempt after confirmed failure requires fresh authorization and all eligibility checks. Failed cancellation refunds require intervention. Do not cancel again. Reconcile unknown commit outcomes by request identity before considering any further action.

## Reservations and transactions

Refunds and replacements share the following row rules. Require completed_at exactly for completed records and within created_at through updated_at. Require nonblank failure_code for failed rows, permit a review code for uncertain processing and clear it in other states. No sensitive details in codes.

| Status | Effect | Permitted next states |
| --- | --- | --- |
| initiated | Reserve quantity and applicable funds or decrement available stock | processing, failed |
| processing | Retain reservations including uncertain outcomes | completed, failed |
| completed | Permanently consume remedy units and settle any refund | Terminal |
| failed | Release only on confirmed non-fulfilment | Terminal |

For each interchangeable purchase line subtract initiated, processing and completed quantities across both remedies. Never exceed purchased quantity. For the locked order subtract completed and reserved refunds from original amount_paid. Cancellation refunds have no line quantity. Keep uncertain records processing with review metadata. Never release or automatically retry uncertain transfers or fulfilment.

All future mutations, including completion and failure paths, use the same applicable locking order within a database transaction.

1. Resolve trusted context and request identity. Lock the approval if present, then the order, affected order items, existing remedy rows and target variants, sorting UUIDs within each group. Use the order as the shared balance lock and purchased lines as shared entitlement locks.
2. Recheck replay under lock. For competing direct ticket inserts use the unique key and reconcile the winner after a conflict. Revalidate ownership independently of FKs, then current state, historical eligibility, amount, quantity, stock and exact matching unexpired authorization for new work.
3. Initiate the complete operation, decrement replacement stock if applicable and conditionally consume approval once before commit. Roll back the whole transaction on any failed guard. Never hold locks during customer interaction or simulated external processing.
4. In later processing transactions guard transitions by the locked prior status. On confirmed replacement failure restore the decremented quantity exactly once with terminal failure. Never add returned goods to available inventory. On completed refunds reconcile payment status. Report only committed outcomes.

## Indexes and limits

PK and unique constraints already supply indexes. Composite ownership keys support their FK targets. Reuse the leading order_id in order_items uniqueness, product_id in variant uniqueness and operation_id in refund uniqueness. Add the following query-driven candidates in Phase 2C subject to actual query plans.

| Table | Columns | Query |
| --- | --- | --- |
| orders | customer_id, ordered_at DESC | Customer history |
| refunds | order_id, status | Payment reconciliation |
| refunds | order_item_id, status | Item reservations |
| replacements | order_item_id, status | Shared eligibility |
| support_tickets | customer_id, created_at DESC | Customer history |
| action_approvals | customer_id, status | Customer approval lookup |

Defer a ticket order index and approval expiry index until needed. No speculative JSONB, vector or standalone status indexes. This model tracks available stock and interchangeable quantities without serial numbers, a warehouse ledger, real payment infrastructure or workflow persistence.
