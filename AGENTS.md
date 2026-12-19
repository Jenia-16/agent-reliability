
# AgentReliability  - Development Instructions

## Project Overview
Build a reliable e-commerce customer support AI agent
with automated evaluation, observability, and safe
tool execution.

## Development Guidelines
- Use Python 3.12 and modular architecture.
- Follow PEP 8 and use meaningful names.
- Use type hints and concise docstrings.
- Prefer simple solutions over unnecessary abstractions.
- Do not introduce dependencies without justification.
- Keep business logic separate from LLM orchestration.

## Security
- Never hardcode API keys or credentials.
- Use environment variables for secrets.
- Use only synthetic or public data.
- Validate all tool inputs.
- Enforce business rules independently of the LLM.
- Require approval for sensitive operations.

## Testing
- Write unit tests for business logic.
- Cover edge cases and failure scenarios.
- Mock external API calls where appropriate.
- Run relevant tests after implementation.
- Never modify tests merely to hide failures.

## Development Workflow
- Work only on the requested feature.
- Explain major architectural decisions.
- Avoid unrelated changes.
- Ask before destructive or major architectural changes.
- Summarize modified files and test results.
- Explain limitations and assumptions.

## Learning-Oriented Development
- Explain unfamiliar technologies when introduced.
- Keep implementations understandable and reviewable.
- Highlight important concepts and trade-offs.
- Do not implement future phases prematurely.


## Implementation and Verification Workflow

- Read PROJECT_PLAN.md before starting a new phase.
- Inspect the repository before proposing changes.
- Present an implementation plan and wait for approval
  before making substantial changes.
- Define acceptance criteria before implementation.
- Prefer test-driven development for business logic.
- Keep LLM orchestration separate from business services.
- Enforce authorization and business rules outside the LLM.
- Never expose unrestricted database access to the agent.
- Use configurable LLM models and providers.
- Pin compatible dependency versions.
- Do not fabricate test results or evaluation metrics.
- Document meaningful decisions and observed test results.
- Do not commit, push, deploy, or enable paid services
  without explicit approval.
- Stop after completing the approved phase.
- Use only original, synthetic, or public project data.
