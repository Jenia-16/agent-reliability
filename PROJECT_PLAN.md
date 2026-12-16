# Project Plan

## Goal

Build an e-commerce customer support agent with simulated business operations and a reviewable path toward reliable tool use, automated evaluation, observability, and production-oriented engineering. The phases below are planned work, not a claim that those features already exist.

## Development principles

- Target Python 3.11; keep modules understandable and business rules separate from LLM orchestration.
- Use only original, synthetic, or public project data. Keep secrets in environment variables.
- Validate tool inputs and enforce authorization and business rules outside the LLM. Require approval for sensitive operations.
- Pin compatible dependencies when they are introduced; explain meaningful choices and observed results.
- Complete only the approved phase. Do not commit, push, deploy, or enable paid services without explicit approval.

## Phases

### 1. Repository foundation — complete

**Scope:** Project overview, roadmap, ignore rules, example environment file, and lightweight project logs.

**Learning checkpoint:** Understand how repository documentation, environment templates, and Git ignore rules support safe incremental development.

**Acceptance criteria:** The README distinguishes planned work from implemented work; the plan contains all phases, checkpoints, and acceptance criteria; `.gitignore` excludes local environments, secrets, caches, IDE settings, and generated evaluation outputs while allowing `.env.example`; the two logs are ready for concise updates. No application logic or dependencies are added.

### 2. Database and business service layer — current

**Scope:** Design the initial data model and implement business services for simulated commerce operations.

**Learning checkpoint:** See how persistence models differ from business rules, and how deterministic services keep policy independent of an LLM.

**Acceptance criteria:** The approved schema and migrations are documented; service functions validate inputs and enforce business rules; tests cover normal cases, edge cases, and failures using synthetic data.

#### 2A. Business requirements and policies — documentation complete

Document ShopSphere's [requirements](docs/requirements.md), [business policies](docs/business-policies.md) and [standard operating procedures](docs/sops.md). Database design and service implementation remain future Phase 2 work.

**Learning checkpoint** — Trace a customer request from intent through authorization, item eligibility and approval. Explain policy inheritance, purchase-time preservation and how safe retries prevent duplicate effects.

**Acceptance criteria** — Six use cases map to six procedures with failure handling. Seven synthetic scenarios illustrate the confirmed rules. Ten proposed tools and seven preliminary entities describe scope without defining schemas. Each affected procedure identifies [pending decisions](docs/decisions.md). Verify links, coverage and whitespace and record results in the [development log](docs/development-log.md).

### 3. MCP tools and baseline agent

**Scope:** Expose narrowly scoped business services as MCP tools and connect a configurable baseline agent.

**Learning checkpoint:** Understand tool schemas, input validation, and the boundary between model decisions and application authorization.

**Acceptance criteria:** Tools expose only approved service operations; invalid inputs are rejected; model/provider settings are configurable; tests demonstrate safe tool execution and failure handling.

### 4. Automated evaluation framework

**Scope:** Add deterministic evaluation first, then integrate DeepEval where useful.

**Learning checkpoint:** Distinguish reproducible business checks from model-based quality judgments, and interpret evaluation results without overstating them.

**Acceptance criteria:** A versioned synthetic evaluation set and documented metrics exist; deterministic checks are repeatable; external/model calls are mockable; reports identify failures and limitations.

### 5. LangGraph orchestration and approval workflows

**Scope:** Introduce graph-based workflows, state transitions, and human approval for sensitive operations.

**Learning checkpoint:** Understand explicit agent state, branching, and approval gates.

**Acceptance criteria:** Sensitive actions cannot execute without the configured approval path; authorization is enforced by business services; tests cover approval, rejection, and interrupted workflows.

### 6. Advanced RAG and retrieval benchmarking

**Scope:** Add hybrid retrieval over approved synthetic or public knowledge content and benchmark retrieval quality.

**Learning checkpoint:** Compare lexical and semantic retrieval, and learn how retrieval evaluation differs from answer evaluation.

**Acceptance criteria:** Ingestion and retrieval behavior are documented; benchmark data is reproducible; retrieval changes are evaluated against stated metrics and known limitations.

### 7. Observability and optimization

**Scope:** Add tracing and useful operational measurements, then make measured optimizations.

**Learning checkpoint:** Follow a request through tool, retrieval, and model steps; use measurements to justify optimization.

**Acceptance criteria:** Traces and metrics capture the agreed signals without exposing secrets; configuration is documented; any optimization includes before-and-after evidence from a repeatable method.

### 8. Application integration, CI/CD, and deployment

**Scope:** Integrate the user interface and API, add CI checks, container configuration, and prepare a deployment path.

**Learning checkpoint:** Understand how local application components, automated checks, and deployment configuration fit together.

**Acceptance criteria:** The local workflow is documented; CI runs the agreed checks; container configuration is reproducible; deployment steps and costs/risks are documented. Any external deployment or paid service requires separate explicit approval.

### 9. Documentation and portfolio preparation

**Scope:** Consolidate architecture, setup, evaluation evidence, limitations, and demonstration material.

**Learning checkpoint:** Explain system boundaries, trade-offs, and evidence clearly to another engineer.

**Acceptance criteria:** Documentation matches the implemented system; setup and evaluation can be followed from a clean checkout; claims are supported by observed results; limitations and pending work are explicit.

## Cross-phase completion

At each phase boundary, record meaningful decisions and actual verification results in `docs/decisions.md` and `docs/development-log.md`. Never report checks or metrics that were not run and observed.
