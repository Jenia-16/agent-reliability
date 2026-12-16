# ShopSphere support requirements

ShopSphere is a fictional retailer. All customer data is synthetic and all business operations, including payments and refunds, are simulated. This specification describes future behavior. See the [business policies](business-policies.md) for decisions and the [SOPs](sops.md) for workflows.

## Confirmed use cases

| ID | Customer goal | Observable result |
| --- | --- | --- |
| UC01 | Order tracking | Report verified status and available delivery information for an owned order. |
| UC02 | Order cancellation | Cancel an eligible order once with explicit approval, or explain why it cannot proceed. |
| UC03 | Returns and refund processing | Explain eligibility for each purchased item and distinguish a check from an approved refund initiation or support referral. |
| UC04 | Policy Q&A | Answer from approved policy and distinguish general guidance from terms for a specific purchase. |
| UC05 | Support escalation | Provide a clear reason and relevant context to support and report the verified ticket outcome. |
| UC06 | Multi-step customer requests | Handle dependencies, preserve separate approvals and report the outcome of each step. |

## Confirmed responsibilities and safeguards

- The customer identifies the request and explicitly approves cancellations and refunds. The trusted application supplies identity and approval state. Model arguments cannot establish either.
- The agent clarifies intent, requests narrow operations and explains results. It must never invent order details, delivery dates, refund amounts or policies, or report a failed or unverified action as successful.
- Business services validate inputs, ownership, authorization, eligibility and required approvals independently of the LLM. Protect every customer-specific read and write. Never expose unrestricted database access.
- Bind approval to the customer, operation, target resource and relevant parameters, including item, quantity and amount where applicable. A changed action needs matching approval. One approval cannot authorize unrelated steps.
- Retrying an operation must not repeat its effects, including ticket creation. Human support reviews exceptions and replacement requests. Automated replacements and real payment processing are outside scope.

## Preliminary tools

| Access | Proposed operations | Use cases |
| --- | --- | --- |
| Customer and order lookup | `get_customer`, `list_customer_orders`, `get_order` | UC01–UC03 |
| Refund checks | `check_refund_eligibility`, `get_refund_status` | UC03 |
| Policy lookup | `search_policy` | UC04 |
| Ticket lookup | `get_support_ticket` | UC05 |
| State changes | `cancel_order`, `initiate_refund`, `create_support_ticket` | UC02, UC03, UC05 respectively |

UC06 uses the operations of its component requests. Final tool boundaries, schemas and parameters are **Pending** phase 3.

## Preliminary database entities

- Customers
- Products
- Orders
- Order Items
- Refunds
- Support Tickets
- Action Approvals

Future persistence must support product overrides, the complete effective policy for each purchased item, item and quantity eligibility, prior refunds, remaining refundable amounts and duplicate prevention. Schema design remains **Pending**. See [decisions](decisions.md) for open questions.
