# ShopSphere support requirements

ShopSphere is a fictional retailer. Use synthetic customer data and simulate payment, verification and fulfilment. These are specifications for future services. The [policies](business-policies.md) determine outcomes, the [SOPs](sops.md) guide interactions and the [database design](database-schema.md) defines persistence.

## Customer goals and observable outcomes

| ID | Goal | Expected result |
| --- | --- | --- |
| UC01 | Order tracking | Report verified status, tracking and delivery information for an owned order. |
| UC02 | Order cancellation | Cancel an eligible order once and distinguish cancellation from refund progress. |
| UC03 | Returns and refunds | Assess all eligible items, a line or selected units. Initiate only the approved selection and report each outcome. |
| UC04 | Policy Q&A | Separate general guidance from historical purchase eligibility. |
| UC05 | Support escalation | Explain the referral, obtain authorization and report the verified ticket result. |
| UC06 | Multi-step requests | Respect dependencies and report each action independently. |
| UC07 | Automated replacement and exchange | Find eligible same-product variants, reserve stock on approved initiation and report fulfilment status. |

## Shared safeguards

- Trusted backend session context supplies simulated authenticated identity. Check ownership on every customer-specific read, mutation and replay. Knowing an identifier or satisfying a foreign key grants no access.
- The agent clarifies intent and communicates verified results. It cannot supply trusted approval, set priority, authorize itself, access unrestricted SQL or override policy. Validate all tool inputs independently.
- Bind explicit single-use authorization to one customer, action, operation and exact parameters. Customer-requested support has the specific exception in SOP-05. Separate sensitive actions require separate approvals.
- Services enforce historical policies, remaining shared quantities, exact INR amounts, inventory and safe retries transactionally. No arbitrary monetary requests, replacement chains, cross-product exchanges or price adjustments.
- Use approved general information for retrieval. Never infer missing purchase terms, credentials, execution success or refund completion. No real banking details, financial transfers, logistics or authentication platform.

## Proposed MCP inventory

| Access | Operation | Use |
| --- | --- | --- |
| Read | `get_customer` | Authorized customer context for applicable requests |
| Read | `list_customer_orders` | UC01 and order selection |
| Read | `get_order` | UC01–UC05 and UC07, including replacement status |
| Read | `check_refund_eligibility` | UC03 |
| Read | `get_refund_status` | UC02 and UC03 |
| Read | `get_support_ticket` | UC05 |
| Read | `search_policy` | UC04 |
| Read | `check_replacement_eligibility` | UC07 |
| Read | `list_replacement_options` | UC07 |
| Mutation | `cancel_order` | UC02 |
| Mutation | `initiate_refund` | UC03 |
| Mutation | `create_support_ticket` | UC05 |
| Mutation | `initiate_replacement` | UC07 |

UC06 composes the relevant operations. The nine reads and four mutations are proposed interfaces for Phase 3. The nine business tables are specified in the schema. Provider choice, MCP transport and tool parameter schemas remain deferred.
