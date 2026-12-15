# AgentReliability

AgentReliability is a portfolio project for exploring reliable enterprise AI agents. The planned application is an e-commerce customer support agent backed by simulated business operations, automated evaluation, observability, and safe tool execution.

## Current status

This repository is at the **repository foundation** phase. The files in this phase document the project and its development plan. Application logic, integrations, evaluations, and deployment have not been implemented.

## Planned technology

The intended stack includes Python 3.11, Google Gen AI SDK with Gemini, LangChain Core and LangGraph, FastMCP, PostgreSQL with pgvector, SQLAlchemy and Alembic, FastAPI and Pydantic, hybrid retrieval-augmented generation (RAG), custom deterministic evaluation and DeepEval, Langfuse, Streamlit, Pytest, Ruff, Docker Compose, GitHub Actions, and Render. These are planned components; selection details and versions remain pending where recorded in [the decisions log](docs/decisions.md).

## Planned implementation sequence

See [PROJECT_PLAN.md](PROJECT_PLAN.md) for learning checkpoints and acceptance criteria for each phase.

1. Repository foundation
2. Database and business service layer
3. MCP tools and baseline agent
4. Automated evaluation framework
5. LangGraph orchestration and approval workflows
6. Advanced RAG and retrieval benchmarking
7. Observability and optimization
8. Application integration, CI/CD, and deployment
9. Documentation and portfolio preparation

## Development

The project targets Python 3.11 and follows the incremental workflow in [AGENTS.md](AGENTS.md). No application setup or run command is available yet because dependencies and application code have not been introduced. Use only original, synthetic, or public project data; never put credentials in source control. `.env.example` is a placeholder for future local configuration and contains no secrets.
