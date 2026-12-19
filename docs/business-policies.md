# ShopSphere business policies

These fictional ShopSphere rules govern the [support workflows](sops.md). See the [schema](database-schema.md) for data contracts, lifecycle transitions and transaction boundaries. All verification, payments, returns and fulfilment are simulated.

## Purchase terms

| Category | Return days | Replacement days | Replacement types |
| --- | --- | --- | --- |
| Electronics | 7 | 7 | `same_product` |
| Clothing | 15 | 15 | `same_product`, `size_exchange`, `colour_exchange`, `size_colour_exchange` |
| Home and Kitchen | 10 | 10 | `same_product` |
| Books | Disabled | 7 | `same_product` |
| Personal Care | Disabled | Disabled | None |

- Enabled returns accept `damaged`, `defective`, `incorrect_product` and `change_of_mind`. Clothing also accepts `size_issue` and `colour_preference`.
- Enabled replacements accept `damaged`, `defective` and `incorrect_product` for otherwise permitted types. Clothing also accepts `size_issue` for size or combined exchanges and `colour_preference` for colour or combined exchanges. Neither preference authorizes the same SKU. `change_of_mind` alone never authorizes a replacement.
- A claim alone guarantees no remedy. Check the requested remedy against its own historical policy, reason, quantity and all execution conditions. Out-of-policy exceptions require manual review. Books are replacement-only by default.
- Resolve the two policies independently at purchase. Validate category defaults, partial product attributes and the full merged results. Explicit lists replace inherited lists. A window alone cannot enable a disabled policy. Explicit enabling requires all mandatory effective attributes. Preserve both complete versioned snapshots and purchase values.
- Missing, unsupported, contradictory or corrupt historical terms block the affected automated remedy. Offer PR06 review without substituting today's catalogue. A valid disabled policy is a known exclusion.
- Store UTC instants. Convert delivery and evaluation instants to Asia/Kolkata calendar dates. Delivery is day zero. Require delivery to have occurred and the date difference to be between zero and the applicable window inclusive.

## Payment and cancellation

Accept UPI, credit card, debit card, net banking and cash on delivery (COD). Collect once in full or collect nothing. No instalments, split payments or partial collection. Membership tiers are informational.

Only the authenticated owner may cancel a pending or confirmed order with explicit approval. Reject shipped and delivered orders. An existing cancellation must never be repeated. With no collection, cancel without a refund. With payment, initiate a refund of the full remaining collected balance including shipping and platform fees in the cancellation transaction. If initiation cannot be committed, roll back cancellation. Subsequent refund failure leaves the order cancelled and requires intervention.

Prepaid refunds go to the original source. COD refunds require a simulated verified destination. Store only verification state and destination type. Never request or store banking credentials.

## Accounting and shared entitlement

Use INR, Python `Decimal` and database `NUMERIC(12,2)`. Purchase price is tax-exclusive. Discount and product tax are allocated per unit. The resulting net amount and current payable catalogue price include product tax and exclude shipping and platform fees.

```text
unit_net_amount = unit_price_at_purchase - unit_discount + unit_tax
item_subtotal = sum(quantity × unit_net_amount)
total_amount = item_subtotal + shipping_charge + platform_fee
net_retained_payment = amount_paid - completed refunds
available_refundable_balance = net_retained_payment - initiated and processing refunds
```

Preserve original `amount_paid`. Standard returns require successful collection and delivery. Support all eligible units, individual lines or selected quantities. Compute each refund as quantity times historical unit net amount. Exclude shipping and platform fees even when every item is returned. Never accept arbitrary amounts or exceed available payment. Require positive monetary refund rows. Permit zero-value units in mixed paid orders and evaluate same-SKU replacement independently. Exclude entirely free orders from initial normal synthetic scenarios.

Split otherwise identical units into separate lines where exact allocations differ. For INR 100 discount over three units use two at 33.33 discount and one at 33.34. Retain exact allocated tax in the same manner.

Each interchangeable purchased unit can complete one automated refund OR replacement. Subtract initiated, processing and completed item quantities across both remedies from purchased quantity. Order-level cancellation refunds have no item quantities. Verify each selected unit's eligibility before initiation.

## Replacement selection

Require a delivered purchase, valid historical replacement policy, matching reason and type, remaining units, available active stock and explicit approval. Retain the same base product. Never offer a different product, price adjustment or further replacement chain.

| Type | Required variant relationship |
| --- | --- |
| `same_product` | Same SKU. Ignore subsequent price changes. |
| `size_exchange` | Only size changes. |
| `colour_exchange` | Only colour changes. |
| `size_colour_exchange` | Both size and colour change. |

For each exchange require exact equality between the purchased item's historical `unit_net_amount` and requested variant's current tax-inclusive per-unit `current_price`. The original variant's current price is irrelevant. Offer other eligible choices or manual support for a mismatch.

Decrement available replacement stock atomically with initiation. Never restock returned goods automatically. Simulate verification and fulfilment during processing. Keep uncertain outcomes in processing with review metadata and all reservations intact. Do not automatically retry them. Only confirmed non-fulfilment permits terminal failure and release. Restore decremented stock exactly once in that transaction. Completed remedies consume the units permanently.

## Authorization and outcomes

Use trusted backend identity and explicit approval bound to the exact logical action, target and parameters. A pending request expires 30 minutes after creation. Grant only before that deadline and reset expiry to 15 minutes from approval. Equality with either deadline is too late. Revalidate all conditions and consume once in the successful initiation transaction.

One approved selection can include multiple refund lines. A paid cancellation includes its refund under that cancellation approval. Distinct sensitive operations need separate authorization. Return the verified outcome of an identical authorized replay, including failed operations. A new attempt needs a new operation and fresh authorization. Continue independent authorized actions where appropriate, stop dependent steps on prerequisite failure and report partial results accurately.

## Support authorization and priority

A trusted explicit customer request for human help suffices. Otherwise obtain confirmation before creating an idempotent ticket. Recommending escalation does not create a ticket. The service derives priority from verified facts and codes. Use the highest applicable priority, with no LLM override.

| Code | Priority | Verified condition |
| --- | --- | --- |
| PR01 | urgent | Suspected unauthorized payment |
| PR02 | urgent | Account compromise |
| PR03 | high | Failed refund requiring intervention |
| PR04 | high | Failed replacement requiring intervention |
| PR05 | high | Damaged, defective or incorrect product requiring manual review |
| PR06 | high | Missing or invalid historical policy blocking a remedy |
| PR07 | high | Complaint about an already replaced product, always route to human support |
| PR08 | medium | Incomplete delivery on a non-cancelled order more than 48 hours beyond a known expected instant |
| PR09 | medium | Eligible replacement unavailable |
| PR10 | medium | Outside the applicable policy window and requiring review |
| PR11 | medium | Unresolved complaint |
| PR12 | low | Policy clarification requiring human assistance |
| PR13 | low | General request for human support |

## Synthetic walkthroughs

Assume other required checks pass unless specified. An eligibility result alone never authorizes a mutation.

| ID | Situation | Expected result |
| --- | --- | --- |
| SC01 | Electronics headphones inherit defaults. A watch overrides returns to disabled with null window and empty reasons. | Headphones have both 7-day policies. Watch retains only 7-day replacement. |
| SC02 | Shirt inherits Clothing terms. | Both windows are 15 days. All four replacement types are available subject to reason and stock. |
| SC03 | Blender overrides only return window to 21 days. | On day 18 returns remain possible. The independent 10-day replacement window has ended. |
| SC04 | `damaged` book on day two. | Same-SKU replacement may qualify. No standard refund. |
| SC05 | Personal Care damage claim or window-only enabling attempt. | Offer manual review for damage. Reject contradictory override. |
| SC06 | Day ten for SC02 shirt and SC01 electronics. | Shirt inside both windows. Headphones outside both. Watch return disabled and replacement expired. |
| SC07 | Jacket purchased under a historical 30-day return policy. | On day 18 use the preserved 30 days despite today's 15-day default. |
| SC08 | Pending unpaid versus confirmed paid cancellation. | No monetary row versus full remaining collected refund. Reject after shipment. |
| SC09 | Two units at 1,000 less 100 plus 100 tax each, shipping 100 and fee 20. | Paid 2,120. Cancellation refunds 2,120. Standard return refunds 2,000 and leaves 120 retained. |
| SC10 | Three units, one refunded and one replaced. | One remains. Reserving it blocks any competing remedy. |
| SC11 | Last target unit taken before approval consumption. | Recheck fails. No initiation, stock decrement or approval consumption. |
| SC12 | Historical net 800, original SKU now 1,200. | Same SKU may qualify. Different variant at 800 may qualify. Reject 1,200 and 600 even for combined exchange. |
| SC13 | Missing return snapshot or malformed replacement terms. | Block the affected remedy and offer PR06 review. |
| SC14 | Delivered December 1 at 20:00 UTC, 7-day window. | December 2 is day zero in Kolkata. December 9 inclusive, December 10 outside. |
| SC15 | Created 10:00, pending until 10:30, alternatively approved 10:20. | Grant at 10:30 denied. Earlier grant valid until strictly before 10:35. Changed quantity rejected. |
| SC16 | Two approved refund lines commit and response is lost. | Authorized identical replay returns both existing records despite consumption. Reject changed selection. |
| SC17 | Five in stock, two initiated, outcome unknown. | Keep three available while processing. Confirmed failure restores five once. Replay returns failure. |
| SC18 | Complaint about replacement goods. | PR07 human review, no repeated remedy. |
| SC19 | Delay and suspected unauthorized payment. | PR01 urgent wins. Exactly 48 hours or cancelled never triggers PR08. |
| SC20 | Cancellation fails, dependent refund and unrelated tracking requested. | Stop refund, continue authorized tracking, explain both results. |
| SC21 | Paid COD return without verified destination. | Block refund initiation. Never collect banking details. |
| SC22 | Cancellation committed, later refund fails. | Keep cancellation and collected amount, offer PR03 intervention. |
