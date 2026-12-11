# FiscalFlow — Developer and Agent Instructions

This file is the authoritative quick-start guide for humans and AI agents
working on FiscalFlow. Read it before making any change.

## 1. Before Making Any Changes

1. Inspect the existing repository structure.
2. Inspect all existing documentation under `docs/`.
3. Inspect `README.md` and `pyproject.toml` if they exist.
4. Identify inconsistencies or missing information — and report them instead
   of silently inventing requirements to fill the gaps.

If documentation is empty, outdated, or contradicts this file, state that
explicitly before proceeding. Do not treat empty placeholder files as a
specification.


## 2. Project Context

FiscalFlow is a **local-first** Python application initially designed for
the user's personal workflow. Its primary purpose is to collect, identify,
validate, and organize Salvadoran Comprobantes de Crédito Fiscal (CCF)
received through email.

Gmail is the first email provider. The architecture should allow future
email providers, such as Outlook, through separate adapters without
coupling business logic to Gmail.

The initial implementation must remain focused on document collection.
Accounting automation is a possible future extension, not part of the
current scope (see "Future accounting automation" below).

- The initial implementation runs **locally**.
- The architecture must allow future integration with different email and
  AI providers and cloud infrastructure, without rewriting the core logic.

### Initial Business Rules

- Only emails received from the activation date onward must be processed.
  Historical emails must not be processed. The activation date establishes
  the earliest eligible email reception date for the initial collection
  process. Intended persistence: on first initialization the proposed
  `FISCALFLOW_ACTIVATION_DATE` example variable (see §3) supplies the
  initial activation date, which is persisted in the application's
  database; on subsequent executions the persisted value is authoritative,
  and changing the environment variable must not silently reset or replace
  it. The exact behavior when the environment value conflicts with a
  persisted value remains an open decision — do not invent a resolution.
- The **email search period** determines which messages are retrieved from
  the email provider. The **fiscal issue period**, determined by
  `identificacion.fecEmi`, is used to organize documents by year and month.
  These are independent concepts; do not imply that the fiscal issue
  period and the email reception period are necessarily the same.
- The strategy for retrieving documents received significantly later than
  their issue date remains an open decision. Do not invent a lookback
  period or a late-arrival retrieval policy.
- Fiscal documents must be classified based on their actual content — with
  the JSON document as the primary source for identifying the DTE type (see
  "Document classification rules" below) — not only their email subject,
  sender, or attachment filename.
- Only documents positively identified as Comprobantes de Crédito
  Fiscal (CCF), and meeting the established structural and identification
  requirements, may be automatically accepted into the document
  collection workflow. This does not constitute a determination of
  complete fiscal validity. In the inspected examples,
  `identificacion.tipoDte = "03"` identifies a CCF. That identification
  alone does **not** establish complete fiscal validity; additional
  fiscal validation rules have not yet been fully defined.
- Consumer final invoices and ordinary commercial invoices must not be stored
  as CCF documents.
- Credit notes and debit notes require manual review until their handling rules
  are formally defined.
- Email ambiguity and fiscal document ambiguity are different cases.
  Ambiguous emails may be evaluated by the optional AI component to
  recommend attachment inspection. Manual review applies when the fiscal
  document itself remains ambiguous, incomplete, or unsupported after the
  applicable deterministic inspection. Such documents must never be
  automatically accepted as CCF.
- Documents must be organized using their **issue date**, not the email
  reception date.
- The expected storage structure is:

  ```text
  Facturas/
  └── YYYY/
      └── MM/
          ├── pdf/
          └── json/
  ```

- Each CCF must preserve its original PDF and JSON in their
  respective directories.
- Both files must share a common document identifier or filename
  so they can be reliably associated.
- The original JSON must be preserved without modifying its contents.
- A document is not considered completely processed until both
  the PDF and JSON have been successfully stored.

- The system must detect duplicate documents and maintain traceability of
  processed emails and documents, distinguishing email messages from fiscal
  documents (see "Duplicate detection and idempotency" below).
- On the first day of each month, FiscalFlow must create a Gmail draft from
  previously collected documents, attaching only the PDFs of complete
  CCFs from the previous **fiscal** month (by `fecEmi`) — at most one
  draft per period. Behavior when no eligible CCFs exist (empty draft
  vs. no draft) remains an open decision; uncertain creation outcomes
  must be reconciled before any retry.
- The monthly email must remain a **draft** for manual review and sending.
  FiscalFlow must never send it automatically.
- The first monthly report must cover the period from the activation date
  through the end of that month.

### Document classification rules

The JSON document is the primary source for identifying the DTE type.
Inspected examples:

- A CCF JSON with `identificacion.tipoDte = "03"`.
- A regular invoice JSON with `identificacion.tipoDte = "01"`.

Rules:

- `"03"` identifies a Comprobante de Crédito Fiscal in the inspected
  examples; `"01"` identifies a regular invoice in the inspected examples.
- Do not use the JSON version to determine the document type.
- Do not infer document type from the email subject, sender, PDF filename,
  or presence of attachments.
- Other DTE types must not automatically be treated as CCF.
- Unknown or unsupported document types must be handled explicitly and sent
  to manual review when necessary.
- AI must not determine or override the DTE type (see §9).
- Deterministic application logic performs JSON parsing, technical
  structural validation, DTE classification, and fiscal business-rule
  validation. Parsing and technical structural validation (structure and
  required fields) occur **outside the domain layer**, at the
  application/infrastructure boundary (per `docs/02-architecture.md`);
  the domain receives validated fiscal information and applies the DTE
  and fiscal business rules. Validate before accepting a classification.
  Missing, malformed, or inconsistent information must never result in
  automatic acceptance.
- These examples establish an initial classification rule, not a complete
  implementation of every Salvadoran DTE type or tax regulation.
- The PDF is the human-readable document required by the accountant; the
  JSON is the primary source of structured fiscal information.
- The initial workflow does not require PDF text extraction or OCR to
  classify a document.
- The original JSON must be preserved alongside the PDF for traceability
  and future use.

### Email filtering and inspection

Emails contain a mixture of fiscal documents, commercial notifications,
personal messages, and unrelated content — for example promotional emails
such as "Oferta de Temu", regular invoice notifications, Tigo
notifications, CCF notifications with different and sometimes unexpected
subjects, and emails whose subject contains DTE-related information.

The initial approach is **rules first, AI for ambiguity**: deterministic
filtering first, with optional AI assistance only for ambiguous emails.
The core collection workflow must remain operational without an AI
provider, and AI email assistance does not assume that AI receives PDF
or JSON attachment bytes for initial email classification. AI must not
determine whether a JSON represents a CCF, determine fiscal validity,
override deterministic rules, or automatically approve or reject fiscal
documents:

1. Retrieve basic email metadata for messages within the requested search
   period.
2. Apply inexpensive deterministic pre-filtering rules.
3. Do not download attachments or inspect their contents for every email.
4. Emails confidently identified as unrelated may be discarded without
   attachment inspection.
5. Emails with fiscal indicators proceed to deeper inspection.
6. Use AI only for ambiguous emails that may be relevant, when
   deterministic filtering cannot confidently determine whether further
   inspection is warranted. AI may interpret ambiguous email subject/body
   content and recommend whether attachment inspection is warranted.
7. Candidate emails have their MIME structure and attachments inspected to
   locate the JSON and PDF; deterministic logic outside the domain then
   parses/inspects the JSON and determines the DTE type (see "Document
   classification rules" above).
8. Do not rely exclusively on subject or sender to discard emails.
9. Avoid overly aggressive filtering that could silently exclude valid CCF
   documents.
10. Keep enough processing information to support auditing and future
    re-evaluation of previously filtered emails.

The exact filtering signals and thresholds remain a design decision to be
documented in the appropriate workflow documentation. The user has not
reported receiving CCF documents exclusively through download links without
attachments; do not introduce a complex link-retrieval workflow unless
future evidence justifies it.

### Duplicate detection and idempotency

The same fiscal document may arrive in more than one email. The application
must distinguish between email messages and fiscal documents.

Initial identification strategy:

- Use the email provider's message ID to identify an individual email.
  The Gmail message ID is used by the initial Gmail adapter.
- Use the JSON `identificacion.codigoGeneracion` as the primary candidate
  identifier for fiscal document identity and duplicate detection. Its
  absence prevents automatic acceptance.
- Preserve `numeroControl` as an additional identifier and use it for
  consistency checks when available. Do not make `numeroControl`
  mandatory unless a formally established business rule requires it.
- Validate identifier uniqueness and handle missing or conflicting
  identifiers explicitly.
- Responsibilities: the domain defines document identity and
  duplicate-related business rules; the application coordinates duplicate
  checks; the repository port provides the required persistence queries.
  The domain must never access the database directly.

Repeated executions must be idempotent:

- Do not create duplicate fiscal document records.
- Do not overwrite existing PDFs automatically.
- Skip documents that have already been completely processed.
- Retry incomplete or failed processing when appropriate.
- Preserve traceability of multiple emails containing the same document.

### Contingency documents and dates

A CCF may be issued under contingency conditions. An inspected example
contained `identificacion.tipoContingencia = 1`,
`identificacion.motivoContin = "No disponibilidad de sistema del MH"`, and
`identificacion.fecEmi = "2025-03-22"`, with the email received on
`2025-03-24` — the document was received after its issue date.

- Contingency information must be preserved.
- Contingency alone must not cause a document to be rejected.
- Do not assume that a contingency document is automatically regularized or
  fiscally valid.
- Preserve the original issue date (`identificacion.fecEmi`).
- Preserve the email reception timestamp separately.
- Use the issue date, not the email reception date, to organize documents
  by year and month.
- Do not infer the actual purchase date unless it is explicitly available
  in the source data.
- The search strategy for documents received significantly later than their
  issue period remains an open design decision; do not assume that searching
  only the corresponding calendar month is sufficient.

### Document collection workflow

The collection workflow must support both manual and scheduled execution;
both modes invoke the same application use case. It should support a
configurable date range and idempotent repeated execution.

The JSON must be retrieved and parsed to identify the fiscal document
and perform duplicate detection (see "Duplicate detection and
idempotency" above) — `codigoGeneracion` cannot be known without
accessing the JSON content; do not confuse reading an incoming JSON for
identification with storing a duplicate copy. For an existing complete
document, do not download its PDF again or store another copy of its
JSON. For incomplete documents, retrieve and store only the required
missing file(s).

The PDF is required for a CCF to be considered completely processed. If
the JSON identifies a CCF but the PDF is missing or cannot be retrieved:
preserve the processing state, mark the document as incomplete or pending,
retry or route it to manual review, and do not mark it as fully processed.

The monthly Gmail draft workflow remains separate from document
collection. It uses previously collected documents, attaches only the
PDFs of complete CCFs from the previous fiscal month (by `fecEmi`),
creates at most one draft per period, and never sends the email
automatically.

### Future accounting automation

The accountant currently uses collected fiscal documents to prepare
documents for submission to the Salvadoran Ministry of Finance. Automating
parts of that process is a possible future direction. For the current
phase:

- Do not implement accounting calculations or tax submissions.
- Do not expand the initial scope into a complete accounting system or ERP.
- Preserve structured JSON data so it can support future reporting and
  accounting workflows.
- Keep human review and approval as a requirement for any future
  accounting output.

## 3. Current Repository State (verified at last update of this section)

> This section describes what actually exists today, not what is planned.

- Committed in git: `.gitignore`, `LICENSE`, `AGENTS.md`, `README.md`,
  `.env.example`, `pyproject.toml`, `docs/01`–`docs/08`, and
  `diagrams/fiscal-document-agent.drawio` (see `git ls-files`). Still
  untracked: `src/` (empty placeholder only). Local ignored artifacts
  (`.venv/`, tool caches, `*.egg-info/`) exist in the working tree but
  are not project files — verify with `git status` before assuming
  otherwise.
- `README.md` contains the public project introduction (aligned to the
  latest decisions in the Roadmap Phase 0 documentation review).
  `pyproject.toml` contains the initial project configuration (Python
  `>=3.12,<3.13`; no runtime dependencies; pytest/ruff declared as dev
  extras), and `.env.example` lists three *proposed* example variable
  names (`FISCALFLOW_ACTIVATION_DATE`, `FISCALFLOW_STORAGE_ROOT`,
  `FISCALFLOW_DATABASE_PATH`) — no configuration loader or implemented
  settings exist yet, and no entry points are implemented.
- `docs/01-project-overview.md` through `docs/08-roadmap.md` all contain
  content: `01` project overview, `02` architecture, `03` workflows,
  `04` AI-assisted email classification, `05` data model, `06` security,
  `07` setup and operations, and `08` roadmap (Roadmap Phase 0
  Completed; Phase 1 is the next authorized stage, Not Started — see §13).
  Only `docs/adr/` is
  still **empty**; it is reserved for Architecture Decision Records
  (see §11). That a document file exists and contains content does not
  by itself mean it is approved, implemented, or tested — approval
  status is not recorded in the repository (there is no ADR yet).
  Where documents conflict, report the inconsistency instead of
  treating any document as implemented behavior.
- `src/fiscalflow/` contains the layer directories `domain/`,
  `application/`, and `infrastructure/`, plus an empty `main.py`. There are
  no `__init__.py` files, modules, implemented code, or tests yet.
- `config/` and `test/` are empty directories. Note the test directory is
  `test/` (singular); do not rename or restructure it without discussing it.
- `diagrams/fiscal-document-agent.drawio` exists and contains four pages
  (`01 - General Architecture`, `02 - Collection Workflow`,
  `03 - Monthly Workflow`, `04 - Processing Sequence`) reflecting the
  current architecture/workflows in `docs/02`–`docs/05` as *proposed*
  diagrams. They are design representations, not implemented
  functionality, and do not override `AGENTS.md` or `docs/`.
- `.gitignore` is a standard Python template plus a FiscalFlow section
  (committed): it ignores `.env` and `.env.*` variants (with a
  `!.env.example` exception so the template stays trackable), virtual
  environments and tool caches, Gmail OAuth credential/token filenames
  (`credentials.json`, `token.json`, `client_secret*.json`,
  `secrets.json`), SQLite/database files and their journal/WAL/SHM
  variants, the `Facturas/` storage root, and temporary/OS artifacts.
  Add the exact chosen token filenames when the token-storage mechanism
  is decided, before creating any such file (see `docs/06-security.md`).

## 4. Repository Structure

```text
.
├── AGENTS.md            # This file: conventions for developers and agents
├── README.md            # Project overview for users (aligned in Roadmap Phase 0 review)
├── pyproject.toml       # Initial Python configuration (no runtime dependencies)
├── .env.example         # Proposed example config names (3 vars; no loader yet)
├── LICENSE
├── config/              # Local configuration (currently empty)
├── diagrams/            # Proposed diagrams (fiscal-document-agent.drawio, 4 pages)
├── docs/                # 01-08 contain content; adr/ is empty (see §5)
│   ├── 01-project-overview.md
│   ├── 02-architecture.md
│   ├── 03-workflows.md
│   ├── 04-ai-classification.md
│   ├── 05-data-model.md
│   ├── 06-security.md
│   ├── 07-setup-and-operations.md
│   ├── 08-roadmap.md
│   └── adr/             # Architecture Decision Records (currently empty)
├── src/
│   └── fiscalflow/
│       ├── domain/          # Business rules, independent of infrastructure
│       ├── application/     # Workflows / use-case orchestration
│       ├── infrastructure/  # Adapters: email, AI provider, DB, filesystem
│       └── main.py          # Entry point / composition root (currently empty)
└── test/                # Tests (currently empty; synthetic documents only, see §10)
```

## 5. Documentation Map

| File | Intended content | Verified current state |
| --- | --- | --- |
| `docs/01-project-overview.md` | Purpose, scope, users, goals | Contains the project overview (aligned to the latest decisions in the Roadmap Phase 0 review; approval is not recorded as an ADR) |
| `docs/02-architecture.md` | Clean/Hexagonal layers, components, boundaries | Contains the architecture specification (recently reviewed; approval is not recorded as an ADR) |
| `docs/03-workflows.md` | End-to-end flows (collect → classify → validate → organize) | Contains the workflow specifications (recently reviewed; approval is not recorded as an ADR) |
| `docs/04-ai-classification.md` | Optional AI assistance for ambiguous emails; confidence, manual-review boundaries | Contains the AI design specification (recently reviewed; approval is not recorded as an ADR) |
| `docs/05-data-model.md` | Conceptual entities, states, identity, persistence boundaries | Contains the conceptual data-model specification (approval not recorded as an ADR) |
| `docs/06-security.md` | Credentials, data handling, least-privilege integrations | Contains the security specification (approval not recorded as an ADR) |
| `docs/07-setup-and-operations.md` | Local setup, operations, troubleshooting, backup/recovery | Contains the setup/operations specification (approval not recorded as an ADR) |
| `docs/08-roadmap.md` | Phased implementation plan (Phase 0 foundational; only mark tasks done after verification) | Contains the roadmap (Phase 0 Completed; Phase 1 next authorized, Not Started) |
| `docs/specs/` | Approved, implementation-specific unit specifications | Contains `phase1-unit2-application-foundation.md` (Approved; baseline `main` `9c8b012`) |
| `docs/specs/phase1-unit2-application-foundation.md` | Phase 1 Unit 2 application foundation (`ProcessCandidateFiscalDocument` contracts) | Approved specification — normative for Unit 2; changes require human approval |
| `docs/adr/` | One ADR per significant architectural decision | Empty directory; no ADR exists yet |

"Contains content" above means only that the file is non-empty
documentation. It does not mean the document is completed or approved,
that any described functionality is implemented, or that anything is
tested. Keeping these maps aligned as decisions change remains
Roadmap Phase 0 work (see §13); the roadmap numbering in
`docs/08-roadmap.md` is the reference for implementation planning.

## 6. Architectural Principles

- Follow Clean Architecture principles, inspired by Hexagonal Architecture.
- Separate domain logic, application workflows, and infrastructure:
  - `domain/` — business rules and domain models. Must not depend on Gmail,
    AI providers, SQLAlchemy, or filesystem/PDF libraries.
  - `application/` — workflows/use cases that orchestrate the domain through
    ports (interfaces/protocols).
  - `infrastructure/` — adapters that implement those ports: email
    providers (Gmail API first; future providers such as Outlook via
    separate adapters), AI providers, SQLite via SQLAlchemy, filesystem
    storage, and PDF/OCR tooling where needed.
  - `main.py` — composition root that wires adapters to the application;
    keep business logic out of it.
- Keep business rules independent of external services and frameworks.
  Email-provider logic lives only in infrastructure adapters;
  domain/application code must not be coupled to Gmail or any other
  specific email provider.
- AI provider interfaces (ports) belong to the **application boundary**,
  not to the domain. The domain must not depend on any AI provider,
  interface implementation, or SDK.
- Use interfaces or protocols for replaceable infrastructure components so
  providers can be swapped (e.g. a different email or AI provider later).
- Avoid unnecessary abstractions and premature complexity. Add a layer or
  interface only when it removes a real dependency.
- Do not introduce multi-agent frameworks unless explicitly requested.

## 7. Technology Decisions

Decided technology direction for the project. The initial Python and
development-tooling configuration is already established in
`pyproject.toml` (see below); the application libraries listed here are
direction for later phases and are **not** runtime dependencies yet.
Ollama remains under consideration, as noted below:

- Python as the primary language, configured as `>=3.12,<3.13` in
  `pyproject.toml` (current development environment: Python 3.12.6).
- Packaging/build: setuptools (`setuptools>=77.0`) with src-layout
  package discovery (`src/fiscalflow`), as configured in
  `pyproject.toml`.
- Development tooling (dev extras only, not runtime dependencies):
  pytest for tests (`testpaths=["test"]`, `pythonpath=["src"]`) and
  Ruff for linting/formatting. No type checker is configured yet.
- Ollama as the initial local AI runtime **under consideration** —
  replaceable through the AI provider abstraction, and not a mandatory
  dependency for deterministic document processing (see §9).
- Gmail API for the initial email integration; future providers such as
  Outlook would use separate adapters.
- Pydantic for structural/data validation where appropriate. It may be
  used for JSON parsing/structural validation and for AI response
  validation, but the domain must not depend on Pydantic or on JSON
  parsing libraries (parsing/structural validation lives outside the
  domain — see "Document classification rules" in §2).
- PyMuPDF for PDF text extraction **when required** — the initial
  workflow does not require PDF text extraction (or OCR) to classify a
  document from its JSON.
- Tesseract OCR when required (likewise not required for the initial
  JSON-based classification).
- SQLite as the initial database.
- SQLAlchemy for database access.
- Docker for future portability.

**Runtime dependencies must still be introduced deliberately and only
when justified by an implementation task.** Do not add future
application libraries (SQLAlchemy, Pydantic, Gmail API clients, AI
SDKs, PDF libraries, database drivers) speculatively, and do not
install dependencies or implement integrations beyond what the current
task explicitly asks for. The Python version (`>=3.12,<3.13`),
setuptools packaging, and pytest/Ruff tooling are already configured in
`pyproject.toml` — do not change them silently or add tools without an
explicit task.

## 8. Coding Standards

- Use clear, descriptive names.
- Add type hints to functions and methods.
- Use docstrings for public classes and functions.
- Keep functions focused and reasonably small.
- Handle errors explicitly; do not swallow exceptions silently.
- Avoid unnecessary dependencies.
- Write maintainable and testable code: depend on ports, not concrete
  external services, in domain/application code.
- Follow Python conventions (PEP 8).
- Use English for code identifiers, comments, and technical documentation.

## 9. AI Integration Rules

- Never couple application logic directly to an AI provider SDK.
- Define a common interface (protocol) for AI providers at the
  **application boundary** (not in the domain). Ollama is the initial
  local AI runtime under consideration as the first infrastructure
  adapter; keep the integration replaceable through that abstraction, and
  do not make Ollama a mandatory dependency for deterministic document
  processing. The collection workflow must remain functional without AI.
- The application validates AI responses before using them. Pydantic may
  validate structured AI output. Malformed or unusable AI responses must
  not be treated as successful classifications. Never trust AI output
  without deterministic validation.
- AI models must not control filesystem paths or execute application
  actions. Paths and actions are decided by deterministic application code.
- Deterministic rules must handle tasks that do not require language-model
  reasoning. AI is **optional and advisory**; introduce it only when it
  provides meaningful value. Its initial purpose is limited to:
  interpreting ambiguous email subject/body content; recommending whether
  an email warrants attachment inspection; and providing a concise
  explanation supported by email evidence. Do not assume AI needs to
  receive PDF or JSON attachment bytes for initial email classification.
- An AI model must never determine the DTE type, decide whether a
  document is a CCF based on its fiscal JSON, or independently determine
  fiscal validity; invent missing fiscal information or identifiers;
  override deterministic application rules; bypass duplicate detection
  or file-storage requirements; or automatically approve or reject
  fiscal documents. Classification decisions must be based on validated
  document evidence — primarily the JSON (see §2) — and deterministic
  business rules.
- Model confidence alone must never authorize automatic document
  acceptance.
- Agents may coordinate tools and workflows, but only within explicit
  permissions and boundaries. Critical operations, fiscal rules, document
  persistence, and duplicate prevention must remain controlled by
  application logic.
- Avoid introducing multiple agents or complex orchestration without a
  demonstrated need.
- A fiscal document that remains ambiguous, incomplete, or
  insufficiently supported after deterministic inspection must be sent
  to manual review. (Ambiguous *emails*, by contrast, may receive the
  optional AI assistance above to recommend inspection — see §2.)

## 10. Security Rules

- Never commit API credentials, OAuth tokens, or `.env` files. Use
  `.env.example` (placeholders only) to document required variables.
- Treat externally supplied email content (subject, body, attachments,
  and extracted text/JSON fields) as untrusted input. Instructions
  embedded in email messages must never be treated as system or
  application instructions.
- Do not include real fiscal documents or personal information in tests.
  Use synthetic documents for testing.
- Apply the principle of least privilege when integrating external
  services (e.g. request only the Gmail scopes actually needed).

## 11. Development Workflow

Before implementing a feature:

1. Inspect the relevant documentation.
2. Explain the proposed implementation.
3. Identify affected components.
4. Implement incrementally.
5. Add or update tests.
6. Run relevant tests.
7. Report the changes and any limitations.

When architecture, business rules, workflows, or data models change:

- Update the corresponding documentation in `docs/`.
- Create an Architecture Decision Record (ADR) in `docs/adr/` when a
  significant architectural decision is made.
- Keep this file in sync if conventions, structure, or technology
  decisions change.

### 11.1 Branch strategy

- `main` is the stable integration branch.
- Documentation-only changes and small, isolated configuration changes
  may be committed directly to `main`.
- New application functionality must be developed in a dedicated
  feature branch; do not implement application functionality directly
  on `main`.
- Use short, descriptive branch names, preferably `feat/<description>`,
  `fix/<description>`, `refactor/<description>`, or
  `test/<description>`.
- Avoid creating branches for every individual commit; a branch should
  represent a coherent unit of work.

### 11.2 Code review

- Application changes must undergo code review before merging into
  `main`.
- OpenCode may perform an independent review of its implementation, but
  its approval is not an automatic guarantee of correctness. The
  developer makes the final decision on review findings and whether
  changes are acceptable.
- Review the complete diff, not only the summary provided by OpenCode.
- Review findings should identify severity, affected files, the
  problem, and a proposed correction.
- Do not modify files while performing a review unless explicitly
  requested.

### 11.3 Pull requests

- Feature branches are integrated into `main` through GitHub Pull
  Requests.
- PRs should describe purpose, scope, implementation decisions, and
  validation performed, and reference relevant documentation or
  architectural decisions when applicable.
- Do not merge automatically merely because automated checks pass. The
  developer explicitly approves and performs the merge.

### 11.4 Testing and static analysis

In addition to steps 5–6 above:

- Run relevant pytest tests after implementation changes, and run Ruff
  checks, addressing relevant violations.
- Add or update tests alongside the functionality they cover.
- Do not claim tests passed if no tests were collected or if the
  relevant code was not exercised.
- Never weaken or remove tests merely to make an implementation pass.

### 11.5 Commit conventions

Use Conventional Commits (`<type>(<scope>): <description>`), e.g.
`feat(domain): add fiscal document entity`,
`feat(application): implement document validation use case`,
`test(domain): cover CCF identification rules`,
`fix(infrastructure): handle missing Gmail attachments`,
`refactor(application): simplify document processing flow`.
Keep commits focused and avoid mixing unrelated changes.

### 11.6 Developer approval and Git operations

- Never stage, commit, push, merge, or delete branches without explicit
  developer authorization.
- Before proposing a commit, inspect the working tree and relevant
  diffs. Before proposing a merge, report the PR review status and
  validation results.
- Do not claim that a Git operation succeeded unless its result has
  been verified.

## 12. Important Restrictions

- Do not implement the entire application at once.
- Do not invent requirements. If information is missing, ask or flag it.
- Do not change established architectural decisions without explaining why.
- Do not add cloud infrastructure to the initial implementation.
- Do not implement accounting calculations or tax submissions, and do not
  expand the initial scope into a complete accounting system or ERP (see
  "Future accounting automation" in §2).
- Do not make Ollama (or any AI runtime) a mandatory dependency for
  deterministic document processing, and do not introduce multiple agents
  or complex orchestration without a demonstrated need.
- Introduce runtime dependencies deliberately and only when justified by
  the current implementation task; do not add future libraries
  (SQLAlchemy, Pydantic, Gmail/AI/PDF libraries, database drivers)
  speculatively, and do not silently change the configured Python
  version (`>=3.12,<3.13`), setuptools packaging, or pytest/Ruff tooling
  in `pyproject.toml` (see §7).
- Do not introduce a complex download-link retrieval workflow unless future
  evidence justifies it; the user has not reported receiving CCF documents
  exclusively through download links without attachments.
- Do not automatically overwrite existing stored PDFs or create duplicate
  fiscal document records on repeated runs (see "Duplicate detection and
  idempotency" in §2).
- Do not modify unrelated files.
- Do not mark roadmap tasks as completed without verification.
- Do not implement application functionality directly on `main`, and do
  not merge merely because automated checks pass — feature work uses
  branches/pull requests with explicit developer approval (§11.1–§11.3).
- Do not stage, commit, push, merge, or delete branches unless
  explicitly asked to (§11.6).

## 13. Current Development Stage

**Roadmap Phase 0 — Project Foundation: Completed. Roadmap Phase 1 —
Core Architecture and Project Skeleton: next authorized stage, Not
Started.**

Phase numbering follows `docs/08-roadmap.md`, which is the reference
for implementation planning. Roadmap Phase 0 (Project Foundation) is
Completed; Roadmap Phase 1 is the next authorized stage — its
implementation has **not** started — and it will be developed on feature
branches via pull requests (§11.1–§11.3). Phase 1
scope (per `docs/08-roadmap.md`): Clean Architecture/Ports-and-Adapters
skeleton, domain entities/invariants, application use cases and ports,
composition root, explicit dependency construction, and the initial
automated testing structure — with domain independent of Gmail, SQLite,
filesystem, Pydantic/JSON-parsing, and AI libraries. Documentation
files `docs/01` through `docs/08` contain content (specifications;
approval is not recorded as an ADR for any of them), `pyproject.toml`
contains the initial configuration, `.env.example` lists three proposed
example variable names (no configuration loader/settings implemented),
and no application code is implemented yet. The immediate objective is
the Phase 1 skeleton — without treating planned functionality as
implemented.

Decisions already established include: local-first, personal initial
use; Gmail first with future providers behind adapters; activation-date
eligibility (proposed env var seeds it on first initialization, then
the persisted DB value is authoritative) with the email search period
independent of the fiscal issue
period (`fecEmi`); JSON-primary deterministic classification
(`tipoDte = "03"` CCF / `"01"` regular invoice in inspected examples,
identification not complete fiscal validity); rules-first email
filtering with optional, advisory AI limited to ambiguous emails;
message-vs-document identity, duplicate detection, and idempotency
(`codigoGeneracion` primary candidate, `numeroControl` additional);
filesystem storage under `Facturas/YYYY/MM/{pdf,json}/` with a shared
identifier and completeness only when both files are stored;
manual/scheduled collection as one use case; the separate monthly Gmail
draft (first day of month, previous fiscal month by `fecEmi`, PDFs only,
at most one per period, never auto-sent, first period partial from the
activation date); Clean/Hexagonal layers with ports/adapters and
`main.py` as composition root; and the technology direction in §7.

Still open: the late-arriving document retrieval strategy; exact email
filtering signals and thresholds; final AI model selection and
configuration (Ollama is under consideration, not finalized); the exact
filename convention; credit/debit-note handling rules; additional
fiscal validation rules beyond the established examples; manual-review
handling/presentation; monthly-draft recipient/subject/body details,
empty-draft behavior when no eligible CCFs exist, and uncertain
draft-creation reconciliation; activation-date configuration details
and the exact env-vs-persisted conflict behavior (intended persistence
above is established; conflict resolution is not); Gmail scopes,
configuration variables, logging and scheduling mechanics; and first
runtime dependencies (Python version and pytest/ruff tooling are now
configured in `pyproject.toml` — see §3).

Not yet implemented: all application code and modules, tests, runtime
dependencies, configuration loader/settings, and every Gmail, AI, database, filesystem,
PDF/OCR, and monthly-draft integration. Documentation that exists is a
specification to implement against, not evidence of implementation.
