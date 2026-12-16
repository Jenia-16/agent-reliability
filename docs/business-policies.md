# ShopSphere business policies

The confirmed rules below apply with the [shared safeguards](requirements.md). Consult the [pending decisions](decisions.md) when a rule is incomplete. The scenarios at the end are illustrative only.

## Confirmed cancellation rules

Only the owning customer may cancel, with explicit approval for that order. Check the current status again before execution.

| Current status | Decision |
| --- | --- |
| Pending or confirmed | Cancellation permitted with authorization and approval. |
| Shipped or delivered | Reject cancellation. |
| Already cancelled | Report existing status without another cancellation. |

## Confirmed return and refund rules

### Category defaults

| Category | Default policy | Return window from delivery |
| --- | --- | --- |
| Electronics | Returnable | 7 days |
| Clothing | Returnable | 30 days |
| Home and kitchen | Returnable | 15 days |
| Books | Returnable | 7 days |
| Personal care | Normally non-returnable | No standard window |

### Resolve each attribute at purchase

Start with the category defaults. Replace only attributes explicitly overridden by the product, such as policy type or a custom window. Each omitted attribute inherits its category value. A window alone does not grant a right to return.

Preserve the complete effective purchase-time policy for each purchased order item, including inherited defaults, product overrides and applicable conditions. Later changes to either source cannot alter that purchase. If a required term is missing, do not substitute current catalog terms or invent a window.

### Evaluate each purchased item

Require a delivered order before evaluating standard returns or refunds. Use the delivery date to measure the applicable window. Evaluate the specific item and requested quantity under its preserved terms.

| Effective type | Standard outcome |
| --- | --- |
| Returnable | Eligible for return and refund within the applicable window, subject to the checks below. |
| Replacement-only | No standard refund. Consider applicable conditions and route requests to support for assessment. Replacement is never automatic or promised. |
| Non-returnable | No standard return or refund. |

Damage, defects or incorrect goods may warrant an exception. Refer cases requiring manual review to support without guaranteeing a remedy.

### Limit and execute refunds

- Cap cumulative refunds at the eligible amount actually paid for the relevant item or quantity. Deduct amounts already refunded against that entitlement. Never refund more than the remaining balance or repeat a refund on retry.
- Obtain explicit approval for the specific refund before initiation. Immediately before execution, revalidate eligibility, remaining balance, ownership, authorization and matching approval. Stop if any required check fails or cannot be established.
- All transactions are simulated. Report initiation and subsequent status separately.

## Confirmed support rules

Escalate significant delivery delays, unresolved complaints, manual-review cases, replacement requests and requests for human assistance. Include a clear reason and relevant authorized order or item context. Priorities are low, medium, high and urgent. Assignment criteria remain **Pending**.

## Illustrative scenarios

These synthetic examples illustrate the [SOPs](sops.md). A favorable window check alone does not authorize a refund.

| ID | Example | Expected interpretation |
| --- | --- | --- |
| SC01 | Electronics headphones inherit defaults. A smartwatch in the same category overrides only the type to replacement-only. | Both retain the 7-day return-window attribute. Only the headphones allow a standard refund. A replacement deadline remains pending. |
| SC02 | A cotton shirt has no overrides. | Inherit both returnable status and 30 days from clothing. |
| SC03 | A home and kitchen blender overrides only its window to 21 days. | It remains returnable. At 18 days it is inside the custom window despite the 15-day default. |
| SC04 | A customer requests replacement of replacement-only earbuds two days after delivery. | Route to support to assess applicable conditions. Neither timing nor the label guarantees replacement. |
| SC05 | A non-returnable personal care item arrives damaged and requires manual review. | Refer the damage report to support. No automatic refund or exception follows. |
| SC06 | One order delivered 10 days ago contains the SC02 shirt and both SC01 products. | Shirt within window, headphones outside window, smartwatch excluded from standard refunds. Route any replacement request to support. |
| SC07 | A jacket inherited 30 days at purchase. Its product window later changed to 7 days. The customer asks 12 days after delivery. | Apply the preserved 30 days. The item passes the window check. |
