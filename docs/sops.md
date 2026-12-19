# ShopSphere standard operating procedures

Apply the [shared safeguards](requirements.md), [fictional policies and scenarios](business-policies.md) and [operation replay rules](database-schema.md) throughout. Resolve identity through the trusted session, clarify ambiguous references and withhold unauthorized details. A verified replay returns the existing result. Never retry uncertain fulfilment or infer success from a timeout.

## SOP-01 — UC01 Order tracking

1. With trusted identity, locate the owned order using `list_customer_orders` and `get_order`.
2. Report verified state, tracking and dates. Explain unavailable information without inventing an estimate.
3. For incomplete, non-cancelled orders with a known expected instant, apply PR08 only after more than 48 hours overdue. Offer SOP-05 when indicated.

## SOP-02 — UC02 Order cancellation

1. Check ownership and current state via `get_order`. Reject shipped or delivered orders. Report existing cancellation without repeating it.
2. For pending or confirmed orders explain the exact cancellation and refund consequence. Include remaining collected shipping and platform fees. Zero collection means no refund.
3. Obtain matching cancellation approval. Revalidate ownership, state, destination and amount under lock in `cancel_order`. Initiate any refund atomically with cancellation. If validation fails, leave both unchanged.
4. Verify cancellation and report refund progress separately via `get_refund_status`. On uncertain initiation reconcile the original operation. Keep a confirmed cancellation after refund failure and offer SOP-05 under PR03 when intervention is required.

## SOP-03 — UC03 Returns and refund processing

1. Verify the customer's delivered order and successful collection. Clarify whether the request covers all eligible units, particular items or selected quantities.
2. Use `check_refund_eligibility` for each line's preserved return terms, reason, inclusive window, remaining units and paid balance. Explain exclusions, including Books by default, fees and zero-value lines. Stop after an inquiry.
3. For missing or corrupt terms block automation and offer SOP-05. For a requested replacement use SOP-07. Never convert one remedy into another without customer intent.
4. Show the exact eligible selection, quantities, item amounts, total and destination. Require verified simulated COD destination when applicable. Obtain one approval for the whole selection.
5. Recheck the entire selection in `initiate_refund`. If anything changed, stop and obtain fresh approval for any revised proposal. Otherwise initiate all rows together. Distinguish simulated verification and settlement from initiation.
6. Use `get_refund_status` for each outcome. Retain uncertain reservations, report failures accurately and offer SOP-05 where needed.

## SOP-04 — UC04 Policy Q&A

1. Clarify general versus purchase-specific questions. Use `search_policy` for approved general guidance.
2. For a purchase verify identity and ownership via `get_order`. Use SOP-03 or SOP-07 eligibility checks without initiating a change.
3. Explain applicable terms and limits. If historical terms are unavailable or invalid, offer SOP-05 under PR06. Current catalogue guidance cannot fill gaps.

## SOP-05 — UC05 Support escalation

1. Establish trusted identity, a verified reason and authorized context. Validate customer, order and item together if supplied. The service derives the highest applicable PR01–PR13 priority.
2. A trusted explicit request for human help authorizes the ticket directly. Otherwise explain the proposed referral and obtain matching confirmation. Without authorization report a recommendation only.
3. Use `create_support_ticket` once per logical request. Report a ticket identifier and status only on verified creation. Support decides exceptions.
4. On uncertainty reconcile via `get_support_ticket` when a reference exists or replay the same authorized request. Report unresolved failures without submitting a duplicate.

## SOP-06 — UC06 Multi-step requests

1. Identify goals, targets and dependencies. Apply SOP-01 through SOP-05 and SOP-07 as appropriate.
2. Validate each action independently. A lookup grants no authority. Obtain separate approvals for distinct sensitive operations.
3. Stop steps with failed or uncertain prerequisites. Continue independent authorized actions where appropriate.
4. Report completed, initiated, declined, blocked, failed and unresolved steps separately. Preserve prior results on replay.

## SOP-07 — UC07 Automated replacement and exchange

1. Verify the owned delivered purchase via `get_order`. Route complaints about replacement products to SOP-05 under PR07.
2. Use `check_replacement_eligibility` to assess historical terms, reason/type compatibility, window and shared quantity. Block missing or invalid terms and offer review.
3. Use `list_replacement_options` for active, in-stock variants of the same base product. Skip price comparison for the same SKU, including zero-value units. For exchanges require the target's current tax-inclusive price to equal historical `unit_net_amount` exactly. Offer eligible alternatives or support on mismatch. Apply PR09 to unavailable eligible replacements.
4. For an inquiry report options only. Otherwise confirm the exact item, target SKU, quantity, reason and type. Obtain trusted approval and recheck all conditions in `initiate_replacement` before decrementing stock and reserving units together.
5. Report verified initiation and subsequent status from `get_order`. Retain reservations for uncertain processing. Confirmed failure without fulfilment restores stock once and releases units. Offer SOP-05 under PR04 when intervention is needed.
