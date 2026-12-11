# 02. Architecture

> **Status: proposed architecture — Phase 1 (Project Foundation).**
> This document specifies the intended architecture. **No part of it is
> implemented yet**: `src/fiscalflow/domain/`, `application/`, and
> `infrastructure/` are empty directories, `src/fiscalflow/main.py` is an
> empty file, and `pyproject.toml` declares no dependencies. Treat every
> component, port, and adapter below as a design decision to implement
> against, not as existing code.

## 1. Purpose and scope of this document

This document explains the architectural style of FiscalFlow, its layers
and their responsibilities, the boundaries between business logic and
infrastructure, how the main components interact through ports and
adapters, and the respective roles of the filesystem (original document
files) and the database (application persistence).

It is based on the decisions recorded in `AGENTS.md`, which remains the
authoritative source for project conventions and business rules. Where
other documents lag behind those decisions, they should be updated to
match rather than the other way around.

Out of scope for this document — each topic has its own document:

| Topic | Document |
| --- | --- |
| Purpose, scope, business rules | `01-project-overview.md` |
| Detailed workflow sequences and error-state transitions | `03-workflows.md` |
| Optional AI-assisted email classification (ambiguous emails) | `04-ai-classification.md` |
| Data model (entities, fields, schema) | `05-data-model.md` |
| Security, credentials, data handling | `06-security.md` |
| Setup, operations, scheduling mechanics | `07-setup-and-operations.md` |
| Roadmap | `08-roadmap.md` |

## 2. Architectural style and rationale

FiscalFlow follows **Clean Architecture** principles inspired by
**Hexagonal Architecture (Ports and Adapters)**:

- Business rules live in the centre and must not depend on Gmail, AI
  providers, databases, filesystems, or PDF libraries.
- Application use cases depend on **ports** (interfaces/protocols owned by
  the application layer), never on concrete infrastructure.
- Infrastructure provides **adapters** implementing those ports. Only the
  composition root knows which concrete adapters are wired together.
- Dependencies point inward: infrastructure → application → domain.
  Domain depends on nothing outside itself.

Rationale, given that FiscalFlow is a local-first application for a
personal workflow that must remain safe to evolve:

- **Fiscal correctness stays deterministic.** Classification is based on
  validated JSON fiscal information and explicit rules (e.g.
  `identificacion.tipoDte = "03"` for a CCF in the inspected examples),
  controlled by application/domain logic — never by a model alone.
- **External providers are volatile; rules are not.** Gmail, an AI
  runtime, SQLite, or the filesystem may be replaced without rewriting
  the domain or the use cases, as long as the change stays behind a port.
- **Testability.** Use cases can be exercised with fake adapters and
  synthetic documents, without real email, AI services, or fiscal data.
- **Proportionality.** No cloud infrastructure, multi-agent framework, or
  abstraction layer is introduced without a concrete, present need.
  Ports exist only where a real external dependency must be isolated.

## 3. Layers and responsibilities

### 3.1 Domain — `src/fiscalflow/domain/`

Responsible for core business concepts and deterministic rules, including:

- Fiscal document concepts — including the distinction between an **email
  message** and a **fiscal document** (the same document may arrive in
  several emails).
- Document classification rules based on **validated fiscal information**.
  JSON parsing and technical structural validation (structure and
  required fields, as a technical matter) belong **outside** the domain
  layer, at the infrastructure/application boundary, *before* the domain
  receives the information. The domain then applies deterministic
  business rules, including DTE-type classification — never based on
  subject, sender, filename, or attachment presence.
- Business rules for document identification and duplicate prevention.
  The domain **defines** document identity and the duplicate-related
  business rules (e.g. the primary candidate document identifier
  `identificacion.codigoGeneracion`, `numeroControl` preserved as an
  additional identifier, uniqueness validation, explicit handling of
  missing/conflicting identifiers). The application layer *coordinates*
  duplicate checks, and the document repository port provides the
  persistence queries needed to identify existing documents (see §3.2
  and §4). The domain must never access SQLite, SQLAlchemy, or the
  database directly.
- Domain-level processing states and constraints (e.g. a CCF is not
  complete until both its PDF and JSON are stored; ambiguous or
  insufficiently supported cases belong to manual review, never to
  automatic acceptance).

The domain layer **must remain independent** of Gmail, AI providers,
databases, SQLAlchemy, filesystem libraries, PDF processing libraries,
Pydantic, and JSON parsing libraries. It receives already-parsed,
technically validated fiscal information and applies business rules to
it; it never parses JSON itself. Provider-specific identifiers (such as
a Gmail message ID) are translated at the adapter boundary; the domain
works with provider-neutral concepts.

This document does **not** define the complete data model; entities,
fields, and persistence structure belong in `05-data-model.md`.

### 3.2 Application — `src/fiscalflow/application/`

Responsible for application use cases and orchestration, including:

- **Document collection** — coordinating, at a high level, email
  retrieval, candidate inspection, classification/duplicate checks on
  already technically validated fiscal information, and persistence.
  (Detailed sequences and error-state transitions belong in
  `03-workflows.md`.)
- **Monthly Gmail draft creation** — a separate use case that works from
  previously collected documents, attaches the PDFs for the relevant
  period, creates at most one draft per period, and never sends mail
  automatically.

Principles:

- The application layer depends on ports (interfaces/protocols), not on
  concrete infrastructure implementations.
- It coordinates operations but contains no provider-specific Gmail logic
  and no AI SDK dependencies.
- Critical operations — fiscal rules, document persistence decisions,
  duplicate prevention — remain controlled here and in the domain, not
  delegated to an AI component. For duplicates specifically: the domain
  defines document identity and duplicate-related rules, this layer
  coordinates the checks, and the document repository port supplies the
  persistence queries for existing documents. Neither this layer nor the
  domain accesses the database directly — only the persistence adapter
  behind the port does.
- Manual and scheduled execution of collection are two invocation modes
  of the **same use case**; invocation mechanics are a
  composition/infrastructure concern (see §8), not separate workflows.

### 3.3 Infrastructure — `src/fiscalflow/infrastructure/`

Responsible for implementing external integrations and technical
operations as adapters behind the ports defined by the application layer:

| Proposed adapter | Responsibility | Initial technology direction |
| --- | --- | --- |
| Email provider adapter | Email metadata/message access for a given **email search period**, candidate MIME and attachment inspection, and Gmail draft creation | Gmail API first; future providers (e.g. Outlook) via separate adapters |
| AI provider adapter | Optional assistance for ambiguous **emails** only: interpret subject/body and recommend whether attachment inspection is warranted; does not analyze PDF/JSON attachments in the initial design | Ollama under consideration as the first local runtime; replaceable, and not required for deterministic processing |
| Persistence adapter | Document/message records, traceability, and the persistence queries the application uses for duplicate checks and idempotency | SQLite initially, accessed via SQLAlchemy |
| File storage adapter | Storing original PDF/JSON files, existence checks, resolving stored files (e.g. for draft attachments) | Local filesystem under `Facturas/YYYY/MM/{pdf,json}/` (see §6) |
| Configuration & logging | Supplying configuration to adapters; technical logging/audit support | Concrete mechanisms undecided — see `07-setup-and-operations.md` |

PDF/OCR tooling (PyMuPDF, Tesseract) is infrastructure support *when
required*; the initial workflow does not need it to classify documents,
which is JSON-based (see `AGENTS.md` §2). Keep components replaceable
where there is a real architectural benefit, and do not introduce
frameworks or dependencies that have not been approved.

### 3.4 Composition root — `src/fiscalflow/main.py`

`main.py` is the only place that knows the concrete wiring. Its role is to:

- Initialize and configure infrastructure adapters (including their
  configuration and credentials handling at startup).
- Inject adapter implementations into the application use cases through
  the ports.
- Coordinate application startup (including which use case is invoked).
- Keep business rules and workflow logic **outside** the entry point.

The file is currently empty; this is its intended role, not existing
behavior.

## 4. Ports and adapters

Application use cases communicate with infrastructure exclusively through
ports. A port is an application-owned abstraction (interface/protocol);
an adapter is its infrastructure implementation. The conceptual port
candidates are:

| Port (conceptual) | Purpose |
| --- | --- |
| **Email provider port** | Retrieve email metadata/messages for a given **email search period** — which determines only which messages are retrieved, independently of fiscal issue dates (see §5–§6) — inspect candidate message structure/attachments, and — through the email-provider boundary — create a draft with attachments. Whether draft creation is part of this port or a separate small port is a design detail to ratify; either way, application code must not depend on Gmail-specific APIs. |
| **AI provider port** | Optional assistance for ambiguous **emails** only: interpret subject/body content and recommend whether attachment inspection is warranted, returning structured output that is technically validated outside the domain before it can influence behavior. It does not classify fiscal documents, analyze PDF/JSON attachments in the initial design, or determine fiscal validity or acceptance. Deterministic processing must work without it. |
| **Document repository port** | Persist records and provide the persistence queries the application needs — including queries to identify existing documents for duplicate checks — plus traceability, idempotency and processing-completeness support, and retrieval of previously collected documents for a period. It executes queries only; duplicate *decisions* follow domain rules coordinated by the application. No schema is defined here (see `05-data-model.md`). |
| **File storage port** | Store original PDF/JSON files under the issue-date structure with a shared document identifier, check existence/completeness, and resolve stored files (e.g. PDFs for monthly draft attachments). |

> **Unit 2 specification:** Concrete Unit 2 port signatures, application
> models, and processing contracts are specified in
> [`docs/specs/phase1-unit2-application-foundation.md`](specs/phase1-unit2-application-foundation.md).
> The AI provider port shown in this target architecture belongs to
> Phase 7 and is not part of Phase 1 Unit 2.

Key rules:

- **Gmail first, providers replaceable.** Gmail is the initial email
  adapter. A future provider such as Outlook should be implementable as
  a new adapter behind the email port, without changing domain rules or
  coupling application logic to provider-specific APIs.
- **AI providers stay replaceable.** The ambiguous-email assistance
  capability sits behind the AI port; Ollama is only the runtime under
  consideration for the first adapter. No AI provider may classify a
  fiscal document from its JSON, determine the DTE type, or
  independently determine fiscal validity, and model confidence never
  authorizes automatic acceptance.
- **No leaky abstractions.** Provider SDK types and payloads stay inside
  adapters; the application layer sees only port-level concepts.
- **Proportionality.** Do not create an abstraction for every class or
  operation. A port is justified only where it isolates a real external
  dependency or a genuinely replaceable capability.

How the pieces fit together (proposed target design, not implemented
code):

```mermaid
flowchart TD
    subgraph comp["Composition root — main.py (proposed)"]
        User["Manual or scheduled invocation"]
    end
    subgraph app["Application — use cases (proposed)"]
        Collect["Document collection use case"]
        Draft["Monthly draft use case"]
    end
    subgraph dom["Domain — rules (proposed)"]
        Rules["Classification, identification,<br/>duplicate & completeness rules"]
    end
    subgraph ports["Ports (conceptual)"]
        PEmail["Email provider port"]
        PAI["AI provider port (optional)"]
        PRepo["Document repository port"]
        PFiles["File storage port"]
    end
    subgraph infra["Infrastructure adapters (proposed)"]
        Gmail["Gmail API adapter"]
        AI["AI adapter — Ollama under consideration"]
        DB["SQLite via SQLAlchemy adapter"]
        FS["Filesystem adapter<br/>Facturas/YYYY/MM/pdf + json"]
    end

    User -->|"same use case"| Collect
    Collect --> Rules
    Draft --> Rules
    Collect --> PEmail --> Gmail
    Collect -.->|"ambiguous emails only"| PAI -.-> AI
    Collect --> PRepo --> DB
    Collect --> PFiles --> FS
    Draft --> PRepo
    Draft --> PFiles
    Draft --> PEmail
```

## 5. Component interaction (overview)

At component level — detailed sequences are deferred to
`03-workflows.md`:

1. **Collection.** The collection use case asks the email port for
   messages in the requested **email search period** (from the activation
   date onward). That search period determines only which email messages
   are retrieved; it is independent of the fiscal issue date
   (`identificacion.fecEmi`), which determines document organization
   (see §6). The strategy for retrieving documents received
   significantly after their issue period remains an open decision — do
   not assume searching only the corresponding calendar month is
   sufficient. The use case then applies deterministic pre-filtering and
   inspects attachments only for candidate messages, locating the JSON
   and PDF. The JSON is parsed and technically/structurally validated
   **outside** the domain layer; the domain receives the validated
   fiscal information and applies the classification/identification
   business rules. The AI port is consulted only for ambiguous emails
   (to recommend attachment inspection), and its output never decides
   fiscal classification or acceptance by itself. For duplicates,
   the application coordinates the check using domain identity/duplicate
   rules and the persistence queries provided through the repository
   port; accepted documents are then stored through the file storage
   port and recorded through the repository port, preserving
   traceability of both messages and documents. A document counts as
   completely processed only once **both** files are stored.
2. **Monthly draft.** The separate monthly use case queries the
   repository for previously collected documents of the period,
   resolves their stored PDFs through the file storage port, and asks
   the email port to create **one** Gmail draft with those PDFs — for
   manual review and sending by the user, never sent automatically.

## 6. Document storage architecture (filesystem)

The filesystem is the storage location for the **original** fiscal
document files. The database does not replace it (see §7).

```text
Facturas/
└── YYYY/
    └── MM/
        ├── pdf/
        │   └── <document_identifier>.pdf
        └── json/
            └── <document_identifier>.json
```

Rules:

- Organize documents using the fiscal **issue date**
  (`identificacion.fecEmi`), not the email reception date. The reception
  timestamp is preserved separately in the processing record. The
  **email search period** used to retrieve messages is a third,
  independent concept: it controls retrieval only and never determines
  the `YYYY/MM` organization. How to retrieve documents received
  significantly after their issue period remains an open decision (see
  §5).
- Store the original PDF and JSON in **separate directories**
  (`pdf/` and `json/`).
- Both files share a common document identifier so they can be reliably
  associated. (**Exact filename convention remains to be defined** — in
  `05-data-model.md`. The `<document_identifier>` above is a placeholder
  for the shared identifier stem, not a decided format.)
- Preserve the original JSON content **without modifying it**; the PDF
  is likewise stored as received.
- A CCF is not considered completely processed until **both** files have
  been successfully stored. A CCF whose PDF is missing or irretrievable
  stays incomplete/pending (retry or manual review) — never complete.
- Repeated executions must not overwrite existing stored files
  automatically or create duplicate document records.
- The monthly draft attaches PDFs from the `pdf/` directory.

The filesystem adapter enforces these mechanics (directory layout,
shared identifier, existence/completeness checks, no silent overwrite);
*decisions* about what may be stored remain in domain/application logic.
Local filesystem storage is the initial target; a different storage
backend could later be introduced behind the file storage port only if
a real need is demonstrated — object/cloud storage is explicitly not
part of the initial implementation.

## 7. Database and persistence architecture

The database is the application's persistence for **processing
information**, complementing — not replacing — the files on disk:

- **Technology direction:** SQLite locally, accessed through SQLAlchemy
  in the persistence adapter. SQLAlchemy (like every infrastructure
  dependency) is confined to infrastructure; domain and application code
  depend only on the document repository port.
- **Role:** support the behaviors the workflows require — traceability
  of processed email messages and fiscal documents (distinguished from
  each other), duplicate detection and idempotent re-execution
  (message identifiers, candidate document identifiers such as
  `codigoGeneracion` and `numeroControl`, uniqueness checks),
  processing-completeness state, audit/re-evaluation of previously
  filtered email, retrieval of previously collected documents for a
  monthly period, and support for the at-most-one-draft-per-period rule.
  Duplicate responsibilities are split deliberately: the domain defines
  document identity and duplicate-related rules, the application
  coordinates the checks, and this persistence layer — reached only
  through the repository port — provides the queries that identify
  existing documents. The domain never accesses SQLite, SQLAlchemy, or
  the database directly.
- **Boundary:** this document defines the *role* of persistence only.
  Entities, fields, relationships, constraints, and schema decisions
  belong in `05-data-model.md` and are deliberately not defined here.
  Likewise, whether/how structured JSON fields are projected into
  database records is a data-model decision; the originals themselves
  live unmodified on the filesystem (§6).

Keeping persistence behind a repository port means the local SQLite
choice stays simple and personal-scale now, without locking the domain
or use cases to a database product.

## 8. Configuration, logging, and invocation boundaries

- **Configuration** is supplied to adapters at composition time (via the
  environment/`main.py` wiring). Domain and application code must not
  read provider credentials or environment-specific settings directly.
  The configuration loader mechanism and defaults are still undecided
  (`pyproject.toml` now contains the initial project configuration and
  `.env.example` lists three proposed example variable names; no loader
  or implemented settings exist yet) and belong in
  `07-setup-and-operations.md`;
  credential handling itself belongs in `06-security.md`.
- **Logging** is a cross-cutting infrastructure concern. Whatever
  mechanism is chosen later, it must support auditing of processing
  decisions without leaking secrets or document contents into the
  repository. No logging framework is approved or decided yet.
- **Invocation.** Manual and scheduled collection invoke the same
  application use case, and the monthly draft use case runs on the first
  day of each month. *How* runs are triggered (scheduler, manual
  command, or both) is an infrastructure/composition detail deferred to
  `03-workflows.md` / `07-setup-and-operations.md`, not an architectural
  layer.

## 9. Accommodating future changes

The architecture is designed to absorb foreseeable change at the edges,
without building speculative machinery now:

| Future change | How the architecture accommodates it | Guardrail |
| --- | --- | --- |
| New email provider (e.g. Outlook) | New adapter behind the email provider port; composition wiring changes only | No domain/application coupling to provider APIs |
| Different or no AI provider | AI sits behind its port and is optional; deterministic paths do not require it | AI never determines fiscal validity alone; outputs validated |
| Database or storage technology change | Replace the adapter behind the repository / file storage port | Only with a demonstrated need; no premature multi-backend abstraction |
| Additional DTE types or refined fiscal rules | Rules are localized in the domain and evolve explicitly; unknown/unsupported types route to manual review | `tipoDte` examples are an initial rule, not complete tax regulation |
| Accounting automation (possible future) | Original structured JSON and traceability are preserved, enabling future reporting use cases | Out of current scope: no accounting calculations, tax submissions, or ERP; any future accounting output requires human review/approval and its own design |
| Docker / cloud deployment | Local-first design with adapters at the edges keeps portability possible later | Docker is for future portability; cloud infrastructure is not part of the initial implementation |

Explicit non-goals of the architecture: multi-agent frameworks,
an abstraction for every class, cloud/object storage in the initial
implementation, and accounting computation. Complexity must be earned by
a concrete architectural reason.

## 10. Implementation status and repository mapping

| Path | Architectural role | Verified current state |
| --- | --- | --- |
| `src/fiscalflow/domain/` | Domain layer (§3.1) | Empty directory; no code |
| `src/fiscalflow/application/` | Application use cases (§3.2) | Empty directory; no code |
| `src/fiscalflow/infrastructure/` | Adapters (§3.3) | Empty directory; no code |
| `src/fiscalflow/main.py` | Composition root (§3.4) | Empty file (0 bytes) |
| `pyproject.toml` | Project metadata/dependencies | Empty; no dependencies declared |
| `config/`, `test/` | Configuration / synthetic-document tests | Empty directories |

Accordingly: the ports in §4 are **conceptual** — no interfaces,
protocols, classes, or adapters exist yet — and technology choices such
as Gmail API, Ollama, SQLite/SQLAlchemy, PyMuPDF, and Tesseract are
decided directions, none of them installed or implemented. The draft
diagram in `diagrams/` is not authoritative over this document or
`AGENTS.md`.

## 11. Key decisions and open architectural decisions

**Settled direction** (from `AGENTS.md`): Clean/Hexagonal layers with
inward dependencies; ports-and-adapters isolation of email, AI,
persistence, and storage; Gmail as the first email adapter with future
providers behind the same port; SQLite via SQLAlchemy as the initial
persistence direction; filesystem as the home of original PDF/JSON files
in issue-date `pdf/`/`json/` directories sharing one identifier;
`main.py` as composition root; deterministic JSON-based classification
with AI optional and subordinate. Three boundary clarifications are part
of that direction: the email search period (retrieval) and the fiscal
issue date (organization) are independent concepts, with the
late-received-document search strategy still open; JSON parsing and
technical structural validation occur outside the domain, which receives
validated fiscal information and applies business rules (no Pydantic or
JSON-parsing dependency in the domain); and duplicate detection is split
across domain rules, application coordination, and repository-port
queries, with no direct database access from the domain.

**Still open** (to be ratified in the referenced documents, with ADRs in
`docs/adr/` where significant): exact port interfaces and whether draft
creation belongs to the email port or its own port; the exact shared
filename/identifier format; the data model/schema; detailed workflow
sequences, error transitions, filtering signals/thresholds, and
late-received contingency search strategy; the final AI runtime/model
selection (Ollama under consideration); configuration variables, Gmail
scopes, logging mechanism, and scheduling technology; and how manual
review is presented.

## 12. Related documents

- `01-project-overview.md` — purpose, scope, and business rules.
- `03-workflows.md` — detailed collection and monthly-draft workflows.
- `04-ai-classification.md` — optional AI-assisted email classification (ambiguous emails) and its limits.
- `05-data-model.md` — entities, fields, schema, filename convention.
- `06-security.md` — credentials, scopes, and data handling.
- `07-setup-and-operations.md` — configuration, logging, execution.
- `08-roadmap.md` — phased plan.
- `AGENTS.md` (repository root) — authoritative conventions and rules.
