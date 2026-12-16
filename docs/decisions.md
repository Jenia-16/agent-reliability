# Decisions and Pending Questions

Record decisions that affect implementation here. Items marked **Pending** are intentionally deferred until the phase where evidence and requirements are clearer.

## Confirmed project direction

- **Application domain:** E-commerce customer support with simulated business operations.
- **Project goals:** Demonstrate reliable agentic AI, automated evaluation, observability, and production-oriented engineering.
- **Target Python version:** Python 3.11.
- **Data policy:** Use original, synthetic, or public data only.
- **Development approach:** Spec-driven, learning-oriented, incremental work with business rules enforced outside the LLM.

## Confirmed Phase 2A decisions

The [requirements](requirements.md) define ShopSphere's simulated operations. The [policies](business-policies.md) give the detailed rules.

- Resolve product overrides attribute by attribute and preserve the full effective policy at purchase so later catalog changes cannot alter customer rights.
- Assess individual purchased items and quantities to handle mixed orders and cap refunds at the remaining eligible amount paid.
- Enforce trusted identity and action-specific approval outside the model to prevent self-authorization. Prevent duplicate effects so retries are safe.
- Route replacement requests to support for conditional review. This keeps automated replacement processing outside the initial scope.

## Pending business decisions

The [SOPs](sops.md) reference these questions by ID. No example resolves them.

| ID | Status | Question |
| --- | --- | --- |
| P01 | Pending | Are partial amounts or selected quantities refundable? |
| P02 | Pending | Which payment states permit refunds and how should unpaid cancellations be handled? |
| P03 | Pending | How are discounts, taxes, shipping and promotions allocated to each item or quantity? |
| P04 | Pending | Does the delivery day count, is the final day inclusive and which time zone applies? |
| P05 | Pending | When does approval expire or require renewal for an unchanged action? |
| P06 | Pending | Must returned goods be received or inspected before refund initiation? |
| P07 | Pending | What delay qualifies as significant? |
| P08 | Pending | Which exceptions require review and what evidence is needed? |
| P09 | Pending | How should support priorities be assigned? |
| P10 | Pending | Does ticket creation require separate explicit approval? |
| P11 | Pending | Which replacement conditions and deadlines apply? |
| P12 | Pending | How should missing historical terms or absent applicable windows be resolved? |
| P13 | Pending | May independent steps continue after another step fails? |

## Pending architectural decisions

- **Dependency versions and packaging:** Pending phase 2; select compatible, pinned versions when dependencies are introduced.
- **Database schema, migrations, and vector storage details:** Pending phase 2 and phase 6.
- **Gemini model, Google Gen AI configuration, and provider abstraction:** Pending phase 3; keep model/provider configuration changeable.
- **MCP server transport and tool boundaries:** Pending phase 3, based on the business service interface.
- **Evaluation dataset format, metrics, and DeepEval role:** Pending phase 4; establish deterministic checks before model-based metrics.
- **Approval interaction and persistence model:** Pending phase 5; sensitive actions must require approval.
- **Hybrid retrieval strategy and benchmark corpus:** Pending phase 6; use only synthetic or public content.
- **Langfuse configuration, telemetry policy, and optimization targets:** Pending phase 7.
- **API/UI integration, CI details, and Render deployment configuration:** Pending phase 8. No paid service or external deployment is enabled by this plan.
