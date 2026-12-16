# ShopSphere standard operating procedures

Apply the [shared safeguards and proposed tools](requirements.md) and [business policies](business-policies.md) throughout. Each **Pending** reference points to the [decision log](decisions.md). If the answer affects an action, explain the uncertainty and leave that action unresolved. Never infer permission, disclose another customer's data or repeat an unverified side effect.

## SOP-01 — UC01 Order tracking

- **Preconditions** — Trusted customer identity and enough information to locate the order.
- **Workflow** — Use `list_customer_orders` if needed. Verify ownership and retrieve the selected order with `get_order`.
- **Decision points** — Clarify ambiguous matches. Refer significant delays or requests for human help to SOP-05.
- **Expected outcomes** — Report verified status and any available delivery information.
- **Failure handling** — Withhold unauthorized details. Explain unavailable tracking data without estimating a delivery date.
- **Pending** — P07 leaves the significant-delay threshold undefined.

## SOP-02 — UC02 Order cancellation

- **Preconditions** — Trusted identity and an identified order owned by the customer.
- **Workflow** — Check `get_order`, explain the proposed cancellation and obtain explicit approval. Recheck ownership, authorization, approval and current status before `cancel_order`.
- **Decision points** — Proceed only for pending or confirmed orders. Reject shipped or delivered orders. Report an existing cancellation without repeating it.
- **Expected outcomes** — Confirm cancellation only on verified success, otherwise explain the current state or missing approval.
- **Failure handling** — Stop on changed eligibility or invalid approval. If execution is uncertain, check order status before any retry.
- **Pending** — P02 covers unpaid cancellation handling. P05 covers approval expiry.

## SOP-03 — UC03 Returns and refund processing

- **Preconditions** — Trusted identity, an owned order and an identified purchased item and quantity.
- **Workflow** — Verify delivery with `get_order`. Use `check_refund_eligibility` for the preserved policy, delivery window and remaining paid balance per item. Explain the result. For a requested eligible refund, obtain explicit approval for that item, quantity and amount. Revalidate eligibility, balance, authorization, ownership and approval immediately before `initiate_refund`.
- **Decision points** — Stop after an eligibility inquiry. Exclude replacement-only and non-returnable items from standard refunds. For a replacement request or manual review, follow SOP-05 without promising approval. See SC01–SC07 for examples.
- **Expected outcomes** — Give each item's eligibility and reason, verified simulated initiation, or referral status as applicable.
- **Failure handling** — Stop if terms, balance or approval cannot be verified. Reject duplicates and excess amounts. Use `get_refund_status` to resolve uncertain outcomes before retrying.
- **Pending** — P01–P06 cover partial refunds, payment state, amount allocation, window boundaries, approval expiry and physical verification. P08, P11 and P12 cover exception evidence, replacement conditions and missing terms.

## SOP-04 — UC04 Policy Q&A

- **Preconditions** — A clear policy question. Verify identity and ownership before using purchase details.
- **Workflow** — Use `search_policy` for approved general or product guidance. For an existing purchase, consult the item's preserved terms via the authorized order lookup.
- **Decision points** — Clarify whether the question concerns a category, a product or a purchase. Follow SOP-03 for individual eligibility.
- **Expected outcomes** — Explain the applicable rule and its limits without initiating an operation.
- **Failure handling** — Flag missing or conflicting information. Never substitute an illustration or current catalog rule for a missing historical term.
- **Pending** — Identify any relevant open policy question, including P04 on boundaries, P08 on exceptions and P11–P12 on replacement or missing terms.

## SOP-05 — UC05 Support escalation

- **Preconditions** — A policy escalation trigger or request for human assistance. Verify access to customer-specific context.
- **Workflow** — Record the reason and relevant authorized order or item details. Apply established priority and approval requirements when available. Use `create_support_ticket` and verify the result.
- **Decision points** — Distinguish a support referral from a decision on the requested remedy. Include known conditions for replacement review.
- **Expected outcomes** — Report confirmed ticket details or explain what prevents submission. Support determines the remedy.
- **Failure handling** — Report creation failures. Check `get_support_ticket` when a reference is available. Avoid duplicate submission if the result is unknown.
- **Pending** — P07–P11 cover delay thresholds, review evidence, priority assignment, ticket approval and replacement conditions.

## SOP-06 — UC06 Multi-step customer requests

- **Preconditions** — Multiple identifiable goals with enough context to distinguish their targets.
- **Workflow** — Separate the actions, clarify dependencies and apply SOP-01 through SOP-05 as relevant. Check each target and approval independently. Track each result.
- **Decision points** — A lookup cannot authorize a change. Execute dependent steps only when prerequisites succeed.
- **Expected outcomes** — Summarize completed, declined, failed and unresolved steps separately, including any outstanding approvals.
- **Failure handling** — Stop blocked steps, retain confirmed results and avoid repeating successful actions on retry.
- **Pending** — P13 governs independent steps after failure. Each component retains its own pending decisions.
