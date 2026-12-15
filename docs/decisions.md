# Decisions and Pending Questions

Record decisions that affect implementation here. Items marked **Pending** are intentionally deferred until the phase where evidence and requirements are clearer.

## Confirmed project direction

- **Application domain:** E-commerce customer support with simulated business operations.
- **Project goals:** Demonstrate reliable agentic AI, automated evaluation, observability, and production-oriented engineering.
- **Target Python version:** Python 3.11.
- **Data policy:** Use original, synthetic, or public data only.
- **Development approach:** Spec-driven, learning-oriented, incremental work with business rules enforced outside the LLM.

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
