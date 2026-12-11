# FiscalFlow

FiscalFlow is a Python application that collects, classifies, validates, and
organizes Salvadoran **Comprobantes de Crédito Fiscal (CCF)** received through
email.

The initial implementation uses Gmail, with an architecture designed to
support additional email providers in the future.

> **Status: Roadmap Phase 0 — Project Foundation (in progress); Roadmap Phases 1–9 Not Started.**
> FiscalFlow is not yet functional. No Gmail, AI, PDF, database, or
> monthly-draft integration has been implemented yet. This README describes
> the confirmed design intent and separates it from what is still planned or
> undecided. See [Development status](#development-status).

## The problem

CCF documents arrive by email mixed together with other kinds of documents:
consumer final invoices, ordinary commercial invoices, credit notes, debit
notes, and unrelated messages. Manually finding the CCF documents in that
inbox, checking what each document actually is, filing it in the right
place, and assembling the month's documents for review is slow,
error-prone, and hard to trace — and a misfiled non-CCF document treated as
a CCF can cause real accounting problems downstream.

FiscalFlow addresses this by processing email received from an activation
date onward: it retrieves email metadata, filters deterministically
before inspecting attachments, and identifies each fiscal document
**primarily from its JSON content**. Only documents positively
identified as CCF and meeting the established structural and
identification requirements may be automatically accepted into the
collection workflow — identification alone is not a determination of
complete fiscal validity. Ambiguous *emails* may receive optional AI
assistance to recommend attachment inspection, while a fiscal document
that remains ambiguous, incomplete, or unsupported after deterministic
inspection goes to manual review instead of being silently accepted.

## Scope

### Initial scope

- Local-first implementation for processing CCF documents received in
  Gmail (initial provider; workflows remain provider-neutral).
- Only emails received **from the activation date onward** are processed;
  historical email is never processed. The activation date is the
  earliest eligible email reception date, while the **email search
  period** (which messages are retrieved) is independent of the fiscal
  issue period.
- Classification is JSON-primary: the JSON determines the DTE type
  (`tipoDte = "03"` identifies a CCF and `"01"` a regular invoice in the
  examples reviewed) — never the email subject, sender, attachment
  filename, attachment presence, or JSON version alone.
- Only documents positively identified as CCF **and** meeting the
  established structural and identification requirements may be
  automatically accepted into the collection workflow. Identification
  does not by itself establish complete fiscal validity.
- Accepted CCF documents are organized by **fiscal issue date**
  (`identificacion.fecEmi`, not the email reception date) with original
  PDF and JSON stored separately under a shared document identifier:
  `Facturas/YYYY/MM/pdf/<document_identifier>.pdf` and
  `Facturas/YYYY/MM/json/<document_identifier>.json` (exact filename
  format still open). Original JSON is preserved unmodified, and a CCF
  counts as complete for collection only when **both** files are stored.
- Duplicate detection and traceability: an already-complete document is
  not downloaded/stored again when another email contains it; an
  incomplete document retrieves only the missing file(s); existing
  files are never overwritten.
- A monthly Gmail **draft** (never automatically sent), created on the
  first day of each month from previously collected documents, attaching
  only the PDFs of complete CCFs from the previous **fiscal** month (by
  `fecEmi`), for manual review and sending. It does not rescan Gmail.

### Out of scope (initial implementation)

- Processing email received before the activation date.
- Automatically accepting ambiguous documents, or storing consumer final
  invoices / ordinary commercial invoices as if they were CCF documents.
- Automatic handling of credit notes and debit notes — these go to manual
  review until their handling rules are formally defined.
- Cloud infrastructure, and automatically sending the monthly email.
- Multi-agent frameworks.
- AI determination of DTE type or fiscal validity, and requiring PDF
  text extraction/OCR for initial CCF identification (JSON-based;
  extraction/OCR only when required for other purposes).

## Main workflows

### 1. Fiscal document collection and classification

Planned flow, following the confirmed business rules:

1. **Retrieve metadata and pre-filter** — From the activation date onward,
   retrieve email metadata within the configured search scope and apply
   inexpensive deterministic filtering. Clearly unrelated messages may be
   discarded without downloading or inspecting attachments when there is
   sufficient evidence; a message is never discarded solely because its
   subject or sender does not look fiscal, and filtering decisions are
   recorded for traceability/re-evaluation.
   *(Planned — not implemented.)*
2. **Optional AI for ambiguous emails** — Only when deterministic
   filtering cannot confidently determine whether further inspection is
   warranted, optional AI may interpret ambiguous subject/body content
   and recommend whether attachment inspection is warranted. AI is
   advisory only: it must not classify a fiscal document from its JSON,
   determine `tipoDte` or fiscal validity, override deterministic rules,
   or automatically accept/reject a document. The workflow works without
   AI. *(Planned — not implemented.)*
3. **Inspect candidates; retrieve JSON as needed** — For candidate
   messages, inspect MIME structure (metadata before bytes) to locate
   JSON/PDF attachments, downloading only files needed for candidate
   fiscal documents. Attachment or PDF presence alone never establishes
   a CCF, and PDF text extraction/OCR is not required for initial
   classification. *(Planned — not implemented.)*
4. **Parse, validate, and classify from JSON** — Deterministic logic
   outside the domain parses the JSON and performs technical structural
   validation; the domain then applies business rules to the validated
   information. `tipoDte = "03"` identifies a CCF and `"01"` a regular
   invoice in the examples reviewed; the JSON version is not used, other
   DTE types are not automatically CCFs, and credit/debit notes go to
   manual review until their handling rules are defined. Unknown,
   malformed, incomplete, or inconsistent JSON is never automatically
   accepted. Identification as a CCF does not by itself establish
   complete fiscal validity. *(Planned — not implemented.)*
5. **Validate identifiers and check duplicates** — For a positively
   identified CCF, validate fiscal identifiers before any PDF
   retrieval: `codigoGeneracion` is the primary identifier (its absence
   prevents automatic acceptance) and `numeroControl` is additional,
   used for consistency checks when present. The application coordinates
   the existence check via repository queries (provider message ID ≠
   fiscal document identity). If the document already exists complete,
   associate the new email and finish — no PDF re-download, no second
   JSON copy stored. If it exists incomplete, retrieve only the missing
   file(s). *(Planned — not implemented.)*
6. **Store and trace** — For a new CCF, retrieve its PDF (the
   human-readable document also required); a CCF missing its PDF stays
   incomplete for retry/manual review and is never marked complete.
   Store original PDF and JSON by `fecEmi` under
   `Facturas/YYYY/MM/pdf/<document_identifier>.pdf` and
   `Facturas/YYYY/MM/json/<document_identifier>.json` (shared
   identifier; exact filename format still open), preserving the
   original JSON unmodified, never overwriting or duplicating files,
   and recording fiscal information, source messages, state, and errors
   for traceability. Contingency fields
   (`tipoContingencia`/`motivoContin`) are preserved when present and
   neither reject nor validate a document by themselves; issue date
   and reception timestamp are kept separate, and no purchase date is
   inferred. *(Planned — not implemented.)*

### 2. Monthly Gmail draft generation

Planned flow:

1. On the **first day of each month**, determine the previous **fiscal**
   month by `fecEmi` (not email reception date). The first report is
   partial: it covers the activation date through the end of that month.
2. Query the local repository/filesystem — without rescanning Gmail —
   for **complete** CCFs of that period whose stored PDF is available.
3. Create **at most one Gmail draft per period** attaching only those
   stored PDFs (no JSON, no incomplete/unverified documents).
4. Record the period and draft created (supporting a safe, duplicate-free
   retry if creation fails). The draft remains for manual review and
   sending — FiscalFlow must never send it automatically.

*(Planned — not implemented.)*

## Architecture

FiscalFlow follows Clean Architecture principles inspired by Hexagonal
Architecture:

- **`domain/`** — fiscal business concepts and deterministic rules. It
  has no Gmail, database, JSON-parsing, Pydantic, PDF/OCR, or AI SDK
  dependencies; it receives already-validated fiscal information.
- **`application/`** — workflows/use cases that orchestrate the domain
  through ports (interfaces/protocols), including the AI provider port,
  which belongs at this application boundary — not in the domain.
- **`infrastructure/`** — adapters implementing those ports: Gmail API
  (initial email adapter), filesystem storage, SQLite via SQLAlchemy
  persistence, an optional AI adapter (Ollama under consideration), and
  PDF/OCR tooling only when required.
- **`main.py`** — the intended composition root that wires adapters to the
  application workflows.
- Email integration is handled through a provider abstraction.
  Gmail is the initial adapter, while the architecture allows future
  adapters for Outlook or other email providers without changing
  the application workflows.

Deterministic application logic outside the domain parses JSON and
performs technical structural validation (Pydantic may be used there,
and for validating AI responses, without owning domain business rules);
the domain then applies DTE classification and fiscal business rules.
Application logic is never coupled directly to an AI provider SDK. AI is
optional and advisory for ambiguous emails only; it does not control
filesystem paths or execute application actions, and the workflow
operates without it.

The diagram below shows this **target** design. It reflects confirmed
decisions only — no code implementing it exists yet. The editable source
diagrams live in
[`diagrams/fiscal-document-agent.drawio`](diagrams/fiscal-document-agent.drawio),
which contains four proposed pages (General Architecture, Collection
Workflow, Monthly Workflow, Processing Sequence) reflecting
`docs/02`–`docs/05`; they are design diagrams, not implemented
functionality.

```mermaid
flowchart TD
    Gmail["Gmail (initial provider)<br/>(from activation date onward)"]
    Collect["Planned: collection workflow<br/>manual or scheduled (same use case)"]
    Extract["Planned: metadata filtering<br/>+ optional AI for ambiguous emails<br/>+ MIME inspection"]
    Classify["Planned: JSON parsing/validation<br/>outside domain + tipoDte<br/>classification (03 CCF / 01 regular)"]
    Rules{"Planned: deterministic business rules<br/>on validated fiscal information"}
    Manual["Manual review<br/>(fiscal document ambiguous/<br/>incomplete; credit/debit notes)"]
    NotCCF["Not stored as CCF<br/>(01 regular invoice,<br/>consumer final / ordinary)"]
    Store["Planned: store CCF identified +<br/>valid identifiers, duplicate check<br/>Facturas/YYYY/MM/pdf + json<br/>shared identifier, by fecEmi, no overwrite"]
    Draft["Planned: monthly Gmail draft<br/>(first day; previous fiscal month<br/>by fecEmi, stored PDFs only, no rescan)"]
    Send["Manual review and sending<br/>by the user — never automatic"]

    Gmail --> Collect --> Extract --> Classify --> Rules
    Rules -->|"03" + structural/identifier<br/>requirements met| Store
    Rules -->|Fiscal document ambiguous/<br/>incomplete/unsupported| Manual
    Rules -->|"01" / non-CCF types| NotCCF
    Store --> Draft --> Send
```

## Technology stack

Statuses below distinguish the decided direction from items merely
under consideration or conditional. **None of these is used by
implemented application code yet** — runtime dependencies are
intentionally empty in `pyproject.toml` (only pytest/ruff dev extras
are declared). (Ollama happens to be available
in the current development environment, but it is not a mandatory or
finalized application dependency.)

| Technology | Intended role | Status |
| --- | --- | --- |
| Python | Implementation language | Configured `>=3.12,<3.13` (current dev environment 3.12.6); not implemented |
| Gmail API | Initial email integration | Decided direction; not implemented |
| Ollama | Optional local AI runtime (ambiguous emails only) behind an application port | Under consideration — available locally, **not mandatory/finalized**; not implemented in the application |
| Pydantic | Structural/data and AI-response validation at the appropriate boundary | Decided direction; not implemented; never a domain dependency |
| PyMuPDF | PDF text extraction **only when required** | Conditional; not required for initial CCF identification; not implemented |
| Tesseract | OCR **only when required** | Conditional; not required for initial CCF identification; not implemented |
| SQLite | Initial database | Decided direction; not implemented |
| SQLAlchemy | Database access in the persistence adapter | Decided direction; not implemented |
| Docker | Future portability consideration | Future consideration; not yet used |

## Project structure

This is the repository as it currently exists. Directories are scaffolding
for the planned layers; there is no implemented code yet.

```text
.
├── AGENTS.md            # Developer/agent instructions and project conventions
├── README.md            # This file
├── pyproject.toml       # Initial Python configuration (no runtime dependencies)
├── .env.example         # Proposed example config names (3 vars; no loader yet)
├── LICENSE              # MIT License
├── config/              # Local configuration (currently empty)
├── diagrams/
│   └── fiscal-document-agent.drawio   # Proposed diagrams, 4 pages (architecture, collection, monthly, sequence)
├── docs/                # Design docs: 01-08 contain specifications; adr/ empty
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
│       ├── domain/          # Planned: business rules (currently empty)
│       ├── application/     # Planned: workflows/use cases (currently empty)
│       ├── infrastructure/  # Planned: Gmail/AI/DB/filesystem adapters (currently empty)
│       └── main.py          # Planned entry point (currently an empty file)
└── test/                  # Tests will use synthetic documents only (currently empty)
```

## Installation

There is currently **nothing to install or run** as an application:
`pyproject.toml` declares no runtime dependencies (pytest/ruff dev
extras only), `.env.example` lists three *proposed* example variable
names with no configuration loader or implemented settings behind them,
`src/fiscalflow/main.py` is an empty file, and no application
integration (Gmail, AI, database, PDF/OCR) has been implemented. The
configured Python requirement is `>=3.12,<3.13`.

The only verified steps today are to obtain the sources:

```bash
git clone https://github.com/geovannilr/fiscalflow.git
cd fiscalflow
```

**Configuration (proposed, not implemented):** `.env.example` lists
three proposed example names — `FISCALFLOW_ACTIVATION_DATE` (earliest
eligible email reception date; intended to seed the persisted
activation date on first initialization, after which the persisted
database value is authoritative and environment changes must not
silently reset it — exact conflict behavior still open),
`FISCALFLOW_STORAGE_ROOT` (parent of the `Facturas/` tree; location/
default open), and `FISCALFLOW_DATABASE_PATH` (SQLite file; location
open). No loader or settings exist yet, and Gmail OAuth
credentials/tokens remain separate files outside Git and environment
variables. See `docs/07-setup-and-operations.md` §4.

Project-specific installation and setup instructions will be added to this
README — and to `docs/07-setup-and-operations.md` — only once they have
been implemented and verified.

## Development status

**Roadmap Phase 0 — Project Foundation (in progress).**

| Area | State |
| --- | --- |
| Project conventions (`AGENTS.md`) | Established |
| Repository scaffold (layer directories) | In place, empty (no code) |
| Documentation (`docs/01`–`docs/08`, this README) | Content present — specifications only, none implemented; approval not recorded as an ADR |
| `pyproject.toml`, `.env.example` | Initial configuration present; `.env.example` proposed names only — no loader/settings implemented |
| Python version, test tooling, first runtime dependencies | Python `>=3.12,<3.13` + pytest/ruff configured; runtime dependencies pending decisions (Roadmap Phase 0) |
| Gmail integration | Planned — not implemented |
| PDF text extraction / OCR | Only when required — not implemented; not required for initial identification |
| Optional AI assistance for ambiguous emails | Under consideration — not implemented; never classifies fiscal documents |
| Database (SQLite/SQLAlchemy), storage, traceability | Planned — not implemented |
| Monthly Gmail draft generation | Planned — not implemented |
| Automated tests | Planned — not implemented |

### Implemented vs. planned

- **In place today:** repository scaffold (empty code directories),
  developer/agent conventions in `AGENTS.md`, documentation content in
  `docs/01`–`docs/08` and this README (specifications, not code), MIT
  `LICENSE`, and a standard Python `.gitignore`. No application
  functionality is implemented or tested. `pyproject.toml` contains
  the initial configuration and `.env.example` lists proposed example
  names (no loader or settings implemented).
- **Planned:** everything in the two workflows above — metadata
  retrieval and deterministic filtering, candidate/MIME inspection,
  JSON parsing/validation and `tipoDte` classification, identifier
  validation and duplicate detection, PDF retrieval and storage of
  both originals, traceability, and monthly draft generation.

### Known open decisions

The following are not yet decided and are deliberately **not** presented
above as facts:

- Supported Python version; test runner, formatter, and linter.
- Exact filename format for stored PDF/JSON pairs (shared
  `<document_identifier>` format).
- Late-arrival search/lookback strategy for documents received
  significantly after their fiscal issue date (no fixed window is
  assumed or guaranteed).
- Collection execution frequency and scheduling mechanics (manual and
  scheduled modes themselves are decided: same use case).
- Exact deterministic filtering signals and thresholds.
- Handling rules for credit notes and debit notes, and how manual
  review items are presented/managed.
- Additional fiscal validation rules beyond the established examples,
  and what constitutes sufficient supporting evidence in all cases.
- Final AI model selection/configuration (Ollama is under
  consideration, not finalized or mandatory).
- Monthly draft recipient, subject, and body details; empty-draft
  behavior when no eligible CCFs exist; and reconciliation of uncertain
  draft-creation outcomes before retrying.
- Configuration loader mechanism, defaults, and the exact
  activation-date behavior when the environment variable conflicts
  with the persisted value (intended persistence is in Installation
  above); and the Gmail scopes required.
- The first ADR(s), and keeping documentation inventories aligned as
  decisions change.

## Roadmap

No dates are committed. Phase numbering follows `docs/08-roadmap.md`
(the reference for implementation planning); tasks are only marked
complete after verification, and detailed tasks live in Notion's
`FiscalFlow Tasks` database, not in this repository.

- **Roadmap Phase 0 — Project Foundation** *(current, in progress)*:
  consolidate the specifications and resolve the decisions that block
  implementation — keep documentation inventories aligned, and decide
  the still-open items (first runtime dependencies, filename format,
  late-arrival search strategy,
  filtering signals/thresholds, credit/debit-note handling, final AI
  selection), incrementally and before implementing any integration.
- **Roadmap Phases 1–9** *(Not Started)*: skeleton/architecture,
  infrastructure foundation, Gmail integration, filtering/inspection,
  fiscal processing, complete collection, optional AI, monthly draft,
  and operational readiness — sequenced and specified in
  `docs/08-roadmap.md`. Local execution remains the initial target;
  future AI-provider or cloud integration is kept possible by the
  port-and-adapter design.

## Documentation

- [`AGENTS.md`](AGENTS.md) — authoritative conventions for developers and
  AI agents working on this repository. Read it before making changes.
- `docs/` — design documentation. `01-project-overview.md`,
  `02-architecture.md`, `03-workflows.md`, `04-ai-classification.md`,
  `05-data-model.md`, `06-security.md`, `07-setup-and-operations.md`,
  and `08-roadmap.md` contain specifications (approval is not recorded
  as an ADR for any of them); `docs/adr/` is still empty. Documentation
  describes intended behavior — no functionality is implemented yet.
- [`diagrams/fiscal-document-agent.drawio`](diagrams/fiscal-document-agent.drawio)
  — editable proposed diagrams (4 pages: architecture, collection,
  monthly draft, processing sequence) reflecting `docs/02`–`docs/05`.

## License

FiscalFlow is released under the [MIT License](LICENSE).
