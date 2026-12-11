# 08. Roadmap

> **Status: proposed implementation sequence — Phase 0 Completed; Phase 1 next authorized, Not Started.**
> This roadmap defines what needs to be built, in what order, and what
> “done” means per phase. It is a technical implementation roadmap,
> **not** a task tracker: individual tasks, priorities, statuses, and
> due dates belong in Notion's `FiscalFlow Tasks` database, which is
> external to this repository. No dates, deadlines, or estimates are
> stated or implied anywhere in this document.

## 1. Project status and planning principles

- Roadmap Phase 0 is **Completed** (see the evidence-based status in
  §3): its foundation work — specifications, `pyproject.toml`,
  `.gitignore` protections, `.env.example` proposed names — is
  committed/verified. Roadmap Phase 1 is the next authorized stage, but
  its implementation has **not** started (all Phase 1–9 statuses below
  are `Not Started`); naming Phase 1 the next stage does not mean
  skeleton work is under way. Documentation existing in `docs/01`–`08`
  is specification, not implementation.
- **No functionality may be marked Completed without repository
  evidence** (code, tests, and verification). As of inspection, phases
  1–9 below are all `Not Started` — no application code, runtime
  dependencies, configuration loader/settings, database, or integration
  exists. (What does exist is development-environment setup only:
  `pyproject.toml` tooling/configuration, the proposed `.env.example`
  names, and a verified local `.venv` with the editable installation —
  none of which is application functionality.)
- Phases may be refined as implementation reveals new requirements;
  refining a phase boundary is preferable to forcing work into a stale
  plan.
- Testing, security, error handling, and maintainability are
  **continuous, cross-cutting concerns** (§4), not activities deferred
  to Phase 9.
- The **deterministic collection workflow must work without AI**. AI is
  optional, advisory, and must not block the core application
  (`docs/04`).
- Gmail is the first provider, but the application core must not depend
  on Gmail-specific implementation details (ports/adapters,
  `docs/02`).
- Do not introduce unnecessary agents, microservices, infrastructure,
  or dependencies. The initial scope stays local-first and
  personal-use.

Phase statuses used below (`Not Started`, `In Progress`, `Blocked`,
`Completed`) are assigned only from repository evidence.

## 2. Phase overview and status

> **Numbering note:** this roadmap starts at Phase 0 (foundation
> decisions). Earlier revisions of `AGENTS.md` and `README.md` called
> the foundation stage “Phase 1 — Project Foundation”; that corresponds
> to roadmap **Phase 0** here, **not** to roadmap Phase 1 (project
> skeleton), which has not begun. This roadmap's phase numbering is the
> reference for implementation planning: `AGENTS.md` §13 and
> `README.md` now both follow it (Phase 0 Completed; Phase 1 next
> authorized, Not Started — see the Phase 0 status in §3).

| Phase | Title | Status (evidence-based) |
| --- | --- | --- |
| 0 | Project Foundation | **Completed** — foundation configuration/specifications committed (`pyproject.toml`, `.env.example`, `.gitignore` protections, `docs/01`–`08`); acceptance criteria met (see Phase 0 status below; committing this correction pass is the remaining administrative step only) |
| 1 | Core Architecture and Project Skeleton | Not Started — empty layer directories only |
| 2 | Infrastructure Foundation | Not Started — no config/persistence/filesystem code |
| 3 | Gmail Integration | Not Started — no Gmail adapter, credentials, or tokens |
| 4 | Email Filtering and Attachment Inspection | Not Started |
| 5 | Fiscal Document Processing | Not Started |
| 6 | Document Collection and Idempotency | Not Started |
| 7 | Optional AI-Assisted Email Classification | Not Started (optional; depends on Phase 6) |
| 8 | Monthly Gmail Draft | Not Started |
| 9 | Testing and Operational Readiness | Not Started (consolidation phase; testing/security run continuously from Phase 1) |

## 3. Phases

### Phase 0 — Project Foundation

- **Objective:** Review and consolidate the project specifications and
  resolve the decisions that block implementation, so later phases
  build on settled ground.
- **Scope:** documentation consistency review across `AGENTS.md`,
  `README.md`, and `docs/01`–`08`, explicitly including updating the
  documentation inventory/status descriptions in `AGENTS.md` and
  `README.md` to reflect that `docs/04-ai-classification.md`,
  `docs/05-data-model.md`, `docs/06-security.md`,
  `docs/07-setup-and-operations.md`, and `docs/08-roadmap.md` now
  contain content (their existing maps/status statements predate
  several of these files and must not be assumed current); supported
  Python version;
  dependency/packaging management; configuration conventions;
  development/testing conventions (test runner, formatter/linter tooling
  choices); repository hygiene, including the `.gitignore` gaps for
  credential/token files, database variants, and the `Facturas/`
  storage root identified in `06-security.md` §2.3.
- **Dependencies:** none (entry phase). Feeds every later phase.
- **Deliverables:** aligned specifications with outdated statements
  corrected (notably `docs/01`; documentation inventory/status
  descriptions in `AGENTS.md` and `README.md` updated for the
  `docs/04`–`08` content above; and the phase numbering in
  `AGENTS.md`/`README.md` aligned to this roadmap, which is the
  reference for implementation planning); recorded decisions for
  Python version,
  packaging, configuration conventions, and development/testing
  conventions; `.gitignore` safety patterns in place before any
  credential/token/data files are created.
- **Acceptance criteria:** no known contradictions between the
  authoritative documents on points the next phases depend on; the
  Phase 1/2-blocking decisions in §6 (“Block Phase 1…” group) are
  recorded (in documents and, where significant, ADRs); repository
  hygiene items from `06-security.md` §2.3 are applied or explicitly
  scheduled before Phase 3. Creating documents alone does **not**
  satisfy this phase — decisions must actually be made.
- **Deferred beyond Phase 0 (explicitly not resolved here):** ADR
  creation is deferred to Phase 1, when substantive implementation
  decisions arise; the configuration loader/defaults and the
  activation-date env-vs-persisted conflict behavior will be decided
  in Phase 1; storage-root/database location and initialization
  decisions must be resolved before persistence implementation
  (Phase 2); data schema, processing-state names/transitions, and
  audit details belong to Phase 2 (`05-data-model.md` §8). These are
  deferred decisions owned by those phases — not resolved
  architectural choices — and Phase 0 must not be marked Completed on
  their basis.
- **Status (evidence-based): Completed.** Completed and committed:
  specifications `docs/01`–`08` aligned; Python `>=3.12,<3.13` +
  setuptools + pytest/ruff configured in `pyproject.toml`;
  `.gitignore` credential/token/database/`Facturas/` protections
  committed; `.env.example` proposed names present (no loader/settings
  implemented); verified `.venv` (Python 3.12.6, editable install, Ruff
  clean, Pytest detects empty suite); no application code, runtime
  dependencies, database, or integrations. Acceptance is now
  demonstrably met: (1) the stale current-state snapshot in
  `06-security.md` §1.3 has been refreshed to the committed state, so
  the “no known contradictions” criterion holds on the points later
  phases depend on; (2) `README.md`'s status headings/rows have been
  flipped to Phase 0-Completed / Phase 1-next (its numbering already
  followed this roadmap). The only remaining step is committing this
  correction pass itself (Git integration — an administrative step, not
  an unmet technical criterion). Deferred decisions above remain owned
  by Phases 1–2 and are not, by themselves, Phase 0 blockers.

### Phase 1 — Core Architecture and Project Skeleton

- **Objective:** Establish the initial Python project structure with
  Clean Architecture / Ports and Adapters boundaries and no external
  integrations.
- **Scope:** `domain/` entities, invariants, and deterministic business
  rules (message-vs-document identity, classification on validated
  fiscal information, duplicate/completeness rules);
  `application/` use-case structure and ports (email provider,
  document repository, file storage) — **no AI port in Phase 1**: AI is
  optional, belongs to Phase 7 when there is a concrete need for the
  integration, and must not be on the deterministic critical path;
  composition-root location `src/fiscalflow/main.py` with an explicit
  dependency-construction approach, wiring only the real dependencies
  that exist in this phase — do not invent frameworks, fake adapters,
  or artificial service wiring for adapters not yet implemented;
  initial automated testing structure, with synthetic fixtures/fakes
  where useful and without introducing unnecessary abstractions.
- **Unit 2 specification:**
  [`docs/specs/phase1-unit2-application-foundation.md`](specs/phase1-unit2-application-foundation.md)
  is the normative specification for the Application Foundation unit
  (`ProcessCandidateFiscalDocument` only); changes to it require
  explicit human approval.
- **Dependencies:** Phase 0 (Python version, packaging, testing
  conventions, configuration conventions).
- **Deliverables:** importable skeleton with enforced layering
  (domain independent of Gmail, SQLite/SQLAlchemy, filesystem
  implementations, Pydantic, JSON parsing libraries, and AI SDKs);
  port definitions at the application boundary; composition-root
  wiring with explicit construction (no framework invented here);
  baseline test suite running green.
- **Acceptance criteria:** skeleton imports and its tests pass; a
  dependency check shows no infrastructure imports in `domain/` (and
  no AI/Gmail-specific code outside adapters' future homes); no
  provider, database, or AI integration exists yet — by design.

### Phase 2 — Infrastructure Foundation

- **Objective:** Implement the initial infrastructure the application
  layers depend on, behind the Phase 1 ports.
- **Scope:** configuration loading and validation (outside the domain);
  SQLite persistence via SQLAlchemy in the infrastructure adapter;
  repository adapters implementing the document repository port;
  filesystem storage adapter for original PDF/JSON under
  `Facturas/YYYY/MM/{pdf,json}/` (shared identifier, no overwrites);
  ProcessingEvent persistence; logging with safe error handling
  (no secrets/bodies/payloads, per `06-security.md` §7); database
  initialization and schema-evolution strategy.
- **Dependencies:** Phase 1 (ports/entities); Phase 0 configuration
  conventions; the still-open schema-level decisions in
  `05-data-model.md` §8 that Phase 2 needs (projected field list,
  state names/transitions, audit fields — §6).
- **Deliverables:** working config load from the chosen mechanism;
  initialized local SQLite database (created by running code, not by
  hand); repository queries for identity/duplicate checks, period
  retrieval, and traceability; filesystem adapter honoring the
  no-overwrite and shared-identifier rules; initialized event logging.
- **Acceptance criteria:** persistence/filesystem round-trips verified
  by tests with synthetic documents only; domain/application code
  contains no SQLAlchemy or database types; incomplete-document and
  duplicate scenarios from `05-data-model.md` §5–§6 are representable
  and tested; optional/undecided model elements (e.g. SHA-256,
  DraftDocument snapshot, collection-run entity) are **not**
  prematurely implemented.

### Phase 3 — Gmail Integration

- **Objective:** Implement the initial Gmail provider adapter behind
  the email port, with Gmail specifics confined to infrastructure.
- **Scope:** Gmail OAuth authorization; secure credential/token
  handling (mechanism decided in Phase 0/§6 before this starts);
  Gmail API client in the adapter; message metadata retrieval and
  message search constrained to the configured email search scope;
  provider message identifiers mapped to provider-neutral identity;
  provider-specific error handling (sanitized, no credential leakage).
- **Dependencies:** Phase 2 (configuration, persistence for
  message records/events); Phase 1 email port; OAuth scope and
  token-storage decisions (§6 blockers for this phase).
- **Deliverables:** adapter implementing the email port for metadata/
  search (and the MIME/attachment access Phase 4 needs);
  authorization lifecycle including expiry/revocation behavior;
  no Gmail types or SDK types leaking into application/domain code.
- **Acceptance criteria:** metadata retrieval works for an authorized
  test mailbox through the port interface (verification method per
  Phase 0 testing conventions — no real fiscal data in automated
  tests); expired/revoked-token and provider-error paths fail safely
  without discarding mail; credentials/tokens never appear in Git,
  logs, or errors.

### Phase 4 — Email Filtering and Attachment Inspection

- **Objective:** Implement the first stage of document discovery:
  cheap deterministic filtering plus candidate inspection, without
  downloading everything or involving AI by default.
- **Scope:** deterministic metadata-based filtering (clearly unrelated
  excluded without attachment download; never subject/sender-only
  rejection); preservation of ambiguous potentially-relevant emails;
  MIME structure inspection for candidates (metadata before bytes);
  attachment identification (JSON/PDF candidates) without unnecessary
  downloads; recording filtering/inspection outcomes as events.
  Optional AI evaluation hookup is **Phase 7**, not required here.
- **Dependencies:** Phase 3 (metadata/MIME access); Phase 2 (event
  persistence); filtering signals/thresholds decision (§6).
- **Deliverables:** working filtering + candidate-inspection stages of
  the collection use case (`03-workflows.md` §3.2–3.3) driven by
  synthetic/fake-provider tests plus authorized-mailbox verification;
  attachment bytes downloaded only for candidates that need them.
- **Acceptance criteria:** established examples behave as specified
  (Temu-style excluded early; Econoparts/DTE-03-style subjects reach
  inspection and are not subject-rejected); no code path downloads
  every attachment; filtering decisions are auditable and
  re-evaluable.

### Phase 5 — Fiscal Document Processing

- **Objective:** Deterministically identify and validate fiscal
  documents from their JSON — the classification core, with no AI
  involvement.
- **Scope:** JSON attachment retrieval; JSON parsing; technical
  structural validation **outside** the domain; extraction of required
  fiscal fields; DTE classification via `identificacion.tipoDte`
  (initial known rules: `"03"` CCF, `"01"` regular invoice — not
  assumed exhaustive); validation of `codigoGeneracion` (primary;
  absence blocks automatic acceptance) and `numeroControl`
  (additional, consistency when present); handling of malformed,
  incomplete, unknown, or inconsistent documents; manual-review
  outcomes where automatic processing is unsupported (including
  credit/debit notes until their rules are defined).
- **Dependencies:** Phase 4 (candidate JSON retrieval); Phase 1
  (domain rules); Phase 2 (parsing/validation boundary tooling).
- **Deliverables:** deterministic identification pipeline returning
  descriptive outcomes per `03-workflows.md` §3.9 (CCF identified /
  not a CCF / review-required), with original JSON preserved
  unmodified for downstream storage.
- **Acceptance criteria:** synthetic-JSON tests cover `03`, `01`,
  unknown types, malformed/missing fields, missing `codigoGeneracion`,
  and credit/debit routing; CCF identification is never equated with
  complete fiscal validity; AI is absent from this path and cannot
  override DTE classification (verified by tests/architecture).

### Phase 6 — Document Collection and Idempotency

- **Objective:** Complete the deterministic end-to-end collection
  workflow: from filtered email to a fully stored, traceable CCF.
- **Scope:** coordination of Phases 4–5; conditional PDF retrieval
  (after identifier validation and duplicate check, per
  `03-workflows.md` §3.6–3.7); persistence of original PDF+JSON under
  `Facturas/YYYY/MM/{pdf,json}/` by `fecEmi` with a shared identifier
  (exact filename format decided in/before this phase, §6);
  document identity and duplicate detection via the repository;
  association of multiple source emails with one document; prevention
  of duplicate records/files; incomplete-document handling (missing
  PDF/file → incomplete, retryable, no overwrite); processing
  outcomes/retries; recovery of missing files without overwriting
  originals. Manual and scheduled triggers invoke the same use case
  (trigger mechanics per §6, not invented here).
- **Dependencies:** Phases 2 (persistence/filesystem), 3 (retrieval),
  4 (filtering/inspection), 5 (identification). **Not** dependent on
  Phase 7 (AI).
- **Deliverables:** a complete deterministic collection path
  demonstrable end-to-end with synthetic/fake-provider tests and an
  authorized-mailbox verification; completeness enforced (both files
  stored) with full email↔document traceability.
- **Acceptance criteria:** duplicate deliveries (complete → no
  re-download/re-store; incomplete → missing file only), missing-PDF,
  malformed-JSON, and retry scenarios pass tests; repeated runs are
  idempotent (no duplicate records/files, no overwrites); the workflow
  completes with AI entirely absent.

### Phase 7 — Optional AI-Assisted Email Classification

- **Objective:** Add the optional AI integration **only after** the
  deterministic filtering and collection path (Phase 6) is functional.
- **Scope:** AI provider port (application boundary) and infrastructure
  adapter; provider/model configuration; structured response
  validation; evaluation of ambiguous email subject/body only;
  recommendation on whether attachment inspection is warranted;
  conservative fallback (unavailable/uncertain/malformed AI never
  discards potentially relevant mail and never blocks collection);
  privacy/data-handling controls per `06-security.md` §6.
- **Dependencies:** Phase 6 (deterministic path working without AI);
  Phase 4 (ambiguous-email handoff); provider/model and external-data
  policy decisions (§6 — blockers *for this phase only*).
- **Deliverables:** adapter behind the AI port (Ollama is a candidate,
  not a requirement); validated structured recommendations recorded as
  events where policy requires; collection demonstrably unchanged in
  behavior when AI is disabled or failing.
- **Acceptance criteria:** ambiguous-email cases from `docs/04` §9
  behave as specified; AI cannot affect DTE classification, acceptance,
  storage, or paths (verified by tests); malformed/timeout/absent-model
  scenarios fall back deterministically; no fiscal attachments are
  sent to the AI in the initial design.

### Phase 8 — Monthly Gmail Draft

- **Objective:** Implement the separate monthly reporting workflow over
  already-collected documents.
- **Scope:** previous-fiscal-month selection by `fecEmi` (first period
  partial: activation → month-end); retrieval of complete stored CCFs
  from the local repository/filesystem (**no Gmail rescan**);
  attachment of stored PDFs only; Gmail draft creation through the
  email adapter; at-most-one-draft-per-period enforcement with period/
  draft recording; safe handling of uncertain creation outcomes and
  retries (reconciliation mechanism decided in this phase, §6);
  manual review before sending — never automatic sending.
- **Dependencies:** Phase 6 (reliable collected/stored documents);
  Phase 2 (repository period queries, draft record); Phase 3 (Gmail
  draft capability and authorized scopes). **Not** dependent on
  Phase 7.
- **Deliverables:** monthly draft use case producing exactly the
  eligible PDFs for the period; draft outcome recorded with enough
  information for safe retry; recipient/subject/body configuration
  decided and documented (currently open).
- **Acceptance criteria:** tests/fake-provider verification show:
  correct `fecEmi` period membership (incl. first partial period),
  PDFs-only attachments, incomplete documents excluded, repeated runs
  create no second draft, uncertain-outcome retry creates no
  duplicate, and no code path sends mail.

### Phase 9 — Testing and Operational Readiness

- **Objective:** Consolidate final readiness for reliable real-world
  use of whatever preceding phases have actually delivered. (Testing
  and security also run continuously in Phases 1–8; this phase does
  not postpone them.)
- **Scope:** unit/integration suite completion; Gmail integration
  testing with safe strategies (synthetic/fake-first; any live
  verification authorized and credential-safe); end-to-end collection
  tests; duplicate/retry, missing/malformed attachment, and
  inconsistent-identifier scenarios; database↔filesystem consistency
  checks; OAuth revocation and provider-failure scenarios; backup/
  restore verification (§6 policy decided by then); logging and
  sensitive-data review; documentation updated from actual
  implementation; operational validation before relying on automated
  (scheduled) execution.
- **Dependencies:** the implemented subset of Phases 1–8 it certifies
  (Phase 7 only if AI is enabled); backup/recovery and logging
  decisions (§6).
- **Deliverables:** readiness evidence (passing suites per the Phase 0
  testing conventions), restore-verification procedure exercised at
  least once on synthetic data, updated setup/operations docs
  reflecting reality, and an explicit go/no-go record for automated
  execution.
- **Acceptance criteria:** all enabled capabilities pass their tests;
  a backup taken and restored yields a consistent dataset; no known
  sensitive-data leakage in logs/events; docs match behavior. If a
  preceding phase was deferred (e.g. AI), readiness is certified for
  the delivered subset only — never marked complete by assumption.

## 4. Cross-cutting concerns

- **Automated testing:** synthetic fixtures and fake adapters from
  Phase 1 onward; each phase's acceptance criteria are test-verified;
  live-provider verification is authorized, credential-safe, and
  separate from automated suites. Real fiscal documents are never
  test data.
- **Security and privacy:** least-privilege Gmail scopes, secret
  handling, untrusted-email treatment, data minimization, and AI
  boundaries (`06-security.md`, `04-ai-classification.md`) reviewed at
  every phase that touches credentials, content, or storage; the
  `.gitignore` hygiene items land in Phase 0, before secrets/data exist.
- **Error handling and recovery:** deterministic failure states,
  retryable incomplete processing (Phase 6), safe provider/AI failure
  fallbacks (Phases 3/7), and non-destructive recovery conventions
  (§11 of `docs/07`) are designed per phase, consolidated in Phase 9.
- **Idempotency and data integrity:** identity/duplicate rules and
  both-files completeness from Phase 1/2 onward; no-overwrite and
  derived-completeness invariants (`05-data-model.md` §5) verified in
  Phases 5–6 and re-verified in Phase 9.
- **Documentation maintenance:** every phase updates the affected
  docs (and `docs/01` alignment completes in Phase 0); significant
  decisions get ADRs; setup/operations (`docs/07`) is rewritten from
  planned to verified only as each capability lands.
- **Observability and auditability:** ProcessingEvent history
  (Phase 2) carries filtering, inspection, AI-consideration,
  classification, duplicate, storage, retry, review, and draft
  outcomes; monitoring presentation (§10 of `docs/07`) stays
  interface-light until a real need is demonstrated.
- **Maintainability and boundaries:** domain independence is checked
  each phase (Phase 1) and defended at every adapter addition;
  abstractions only where a real external dependency exists; no
  agents/microservices/cloud infrastructure enters the initial scope.

## 5. Dependencies and critical path

```mermaid
flowchart TD
    P0["Phase 0<br/>Foundation decisions"]
    P1["Phase 1<br/>Skeleton & ports"]
    P2["Phase 2<br/>Infrastructure foundation"]
    P3["Phase 3<br/>Gmail adapter"]
    P4["Phase 4<br/>Filtering & inspection"]
    P5["Phase 5<br/>Fiscal processing"]
    P6["Phase 6<br/>Collection & idempotency"]
    P7["Phase 7<br/>Optional AI (ambiguous emails)"]
    P8["Phase 8<br/>Monthly draft"]
    P9["Phase 9<br/>Operational readiness"]

    P0 --> P1 --> P2
    P2 --> P3 --> P4 --> P5
    P2 --> P6
    P3 --> P6
    P4 --> P6
    P5 --> P6
    P4 -.->|"ambiguous-email hook"| P7
    P6 -.->|"only after deterministic path works"| P7
    P6 --> P8
    P3 -->|"draft creation capability"| P8
    P6 --> P9
    P8 --> P9
    P7 -.->|"only if AI enabled"| P9
    P3 -.-> P9
```

Reading of the diagram: the **critical path** is
0 → 1 → 2 → 3 → 4 → 5 → 6 → 8 → 9 (with Phase 2's storage also feeding
Phase 6 directly). Phase 7 is an optional side branch off Phases 4/6
and is **not** on the critical path: the deterministic collection and
monthly draft neither depend on nor wait for AI. Phase 9 certifies
whatever was actually built (Phases 3/6/8 outputs, plus 7 only if
enabled). Testing and security run along every arrow above (§4), not
only into Phase 9.

## 6. Open decisions and risks

Decisions are grouped by *when they block*, not reopened here:

**Block Phase 1 start/completion (Phase 0 outcomes):** supported
Python version; packaging/dependency management; configuration
conventions (names/mechanism); development/testing conventions;
`.gitignore` hygiene patterns (before secrets/data exist).

**Block specific later phases (decide by then, not now):**
schema-level details and state names (Phase 2 completion; `05` §8);
Gmail OAuth scopes and token storage (Phase 3 authorization);
filtering signals/thresholds (Phase 4 completion); exact filename/
shared-identifier format (Phase 6 storage acceptance);
credit/debit-note handling rules and any additional fiscal-validation/
sufficient-evidence rules (Phase 5 routing beyond manual-review
defaults); draft recipient/subject/body and uncertain-outcome
reconciliation (Phase 8); backup/retention and recovery verification
(Phase 9 sign-off).

**Safely deferrable:** AI provider/model selection and external-data
policy (blocks Phase 7 only); late-arrival retrieval strategy (initial
collection can ship on the configured search scope, but must not claim
guaranteed capture until decided); scheduler mechanics and execution
frequency (manual use case first); manual-review presentation
mechanism; logging destination/verbosity; filename-adjacent polish
such as SHA-256 adoption or a collection-run entity (only if a real
need appears); audit retention/redaction specifics beyond `docs/05`
principles.

**Risks if ignored:** building on undecided Python/packaging/config
foundations (rework); accumulating real fiscal data before backup and
storage-root protections exist (Phase 0/.gitignore items); letting the
optional AI branch creep into classification authority (guarded by
Phase 5/7 acceptance criteria); and certifying scheduled automation
(Phase 9) before restore verification exists.

## 7. Related documentation

- `AGENTS.md` — authoritative decisions and working rules.
- `README.md` — public overview; its roadmap summary is superseded in
  detail by this document.
- `docs/01-project-overview.md` — purpose, scope, business rules
  (aligned in the Phase 0 review; approval not recorded as an ADR).
- `docs/02-architecture.md` — layers, ports, composition root.
- `docs/03-workflows.md` — collection and monthly-draft workflows.
- `docs/04-ai-classification.md` — optional AI boundaries/fallbacks.
- `docs/05-data-model.md` — conceptual entities, states, invariants.
- `docs/06-security.md` — credentials, privacy, threats, checklist.
- `docs/07-setup-and-operations.md` — setup/operations procedures.
- Notion `FiscalFlow Tasks` — the detailed task database (tasks,
  priorities, statuses, due dates). It lives outside this GitHub
  repository and is referenced here only as the task-management
  companion; this roadmap intentionally does not duplicate it.
