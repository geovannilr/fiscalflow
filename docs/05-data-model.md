# 05. Data Model

> **Status: proposed conceptual model — Phase 1 (Project Foundation).**
> This is a design specification, not an implementation. No database
> schema, tables, SQLAlchemy models, migrations, or database file exists
> yet, and nothing here is implemented or tested. Entities, fields, and
> constraints below are **proposals** derived from the established
> decisions in `AGENTS.md`, `03-workflows.md`, and
> `04-ai-classification.md`. Where a detail is not yet decided, this
> document says so explicitly instead of presenting a guess as settled.

## 1. Purpose and status

This document bridges the business rules and workflows already
documented with a future persistence implementation (SQLite initially,
accessed via SQLAlchemy in the infrastructure layer — see
`02-architecture.md` §7). It defines the *concepts* that persistence
must represent:

- email messages and fiscal documents as different concepts, with a
  many-to-many traceability association between them;
- original files on the filesystem and the processing information the
  database stores about them;
- separate processing outcomes, classification/identification results,
  completeness, file states, and draft states — never one generic
  `status`;
- identity, uniqueness, and duplicate handling that keep repeated
  executions idempotent.

Out of scope here: exact field types, nullability, SQL constraints,
migration mechanics, repository method signatures, filename format,
audit-retention policy, and any accounting/tax-submission data (the
initial scope is document collection only; no accounting automation).

## 2. Modeling principles

Established rules the model must preserve:

- An **email message** and a **fiscal document** are different concepts.
  The same fiscal document may arrive in multiple email messages, and
  one email may be associated with one or more fiscal documents.
- Gmail is the initial provider only. The model is **provider-neutral**:
  a provider message ID identifies an email *within its provider*
  (Gmail message ID in the initial adapter); no Gmail SDK types or
  Gmail-only identifiers are baked into concepts.
- `identificacion.codigoGeneracion` is the **primary candidate
  identifier** for a fiscal document; its absence prevents automatic
  acceptance. `identificacion.numeroControl` is an **additional**
  identifier — preserved, used for consistency checks when present,
  never a replacement for `codigoGeneracion`, and not mandatory unless
  a formally established rule requires it.
- Missing, malformed, incomplete, or inconsistent fiscal information
  must never result in automatic acceptance.
- `identificacion.tipoDte = "03"` identifies a CCF and `"01"` a regular
  invoice **in the inspected examples**. These examples do not
  implement every DTE type and do not establish complete fiscal
  validity. (JSON version never determines type.)
- Fiscal issue date (`identificacion.fecEmi`) and email reception
  timestamp are stored as **separate values**. `fecEmi` determines the
  filesystem year/month and the fiscal reporting period; the email
  search period determines only which messages are retrieved.
- Contingency fields (`tipoContingencia`, `motivoContin`) are preserved
  when present. Contingency alone neither rejects nor validates a
  document.
- Original PDF and JSON files are preserved **unmodified** on the
  filesystem (never as database blobs), in separate directories under
  one shared document identifier:
  `Facturas/YYYY/MM/pdf/<document_identifier>.pdf` and
  `Facturas/YYYY/MM/json/<document_identifier>.json`. The exact
  filename format remains undecided.
- A CCF is complete for collection only after **both** original files
  are successfully stored. Existing files are never silently
  overwritten; repeated executions are idempotent; an already-complete
  document arriving in another email creates no new document record or
  file copies; incomplete documents are retryable by retrieving only
  missing files.
- Monthly drafts are separate from collection: they query already
  collected complete CCFs by fiscal issue period, attach only stored
  PDFs, create at most one draft per period, and never send
  automatically.

## 3. Conceptual entities

> Field tables below list **candidate** fields and their purpose. Exact
> types, optionality, and constraints are open (§8) unless a business
> rule above already fixes the semantics. “Internal identifier” means a
> conceptual surrogate identity for the record, distinct from every
> provider/fiscal identifier; its generation mechanism is an
> implementation detail.

### 3.1 EmailMessage

A provider-neutral email message that FiscalFlow has retrieved and
processed at least at metadata level.

| Candidate field | Purpose |
| --- | --- |
| Internal identifier | Stable record identity within FiscalFlow |
| Email provider | Which provider the message ID belongs to (initially Gmail) |
| Provider message ID | Identifies this email within its provider |
| Reception timestamp | When the email was received (≠ fiscal issue date) |
| Minimal filtering metadata | Only the metadata justified for filtering/traceability (exact retained set undecided; §8) |
| Latest processing outcome | Current projection of the message's processing state (§5.1); full history lives in ProcessingEvent |

Explicitly **not** assumed: complete email bodies or full headers must
be persisted. Consistent with `04-ai-classification.md` §8, retention
must respect data minimization — record what filtering/traceability
requires, not the whole message by default.

### 3.2 FiscalDocument

A unique fiscal document, independent of the emails that delivered it.

| Candidate field | Purpose |
| --- | --- |
| Internal identifier | Stable record identity within FiscalFlow |
| `codigoGeneracion` | Primary candidate fiscal identifier (structured projection from JSON) |
| `numeroControl` | Additional identifier, when present |
| `tipoDte` | DTE code as extracted from validated JSON (raw value preserved for unknown types) |
| `fecEmi` | Fiscal issue date — drives filesystem `YYYY/MM` and the monthly fiscal period |
| `tipoContingencia`, `motivoContin` | Contingency information, when present |
| Identification/classification outcome | Current projection (§5.2): e.g. CCF identified / not a CCF / unknown-requiring-review |
| Collection completeness | Current projection (§5.3): complete only when both required files are stored |
| Created/updated timestamps | Record lifecycle candidates, where useful |

Deliberate non-goals for now: no mandatory issuer/receiver, amount,
supplier, establishment, or tax fields are proposed — no established
requirement justifies them (the monthly draft explicitly excludes such
summaries), and inventing a tax-validation schema is out of scope.
Whether any further structured fields are projected into the database
is an open decision (§8).

**Structured projection vs. original JSON:** the original JSON remains
on the filesystem, unmodified, as the authoritative original. The
database should project only the small structured subset needed for
identification, classification, duplicate detection, period queries,
and traceability (identifiers, `tipoDte`, `fecEmi`, contingency, and
the outcome/completeness projections above) — duplicating the entire
JSON into the database is unnecessary and is **not** proposed. The
exact projected field list remains open (§8).

A related representation question is deliberately left open: when
`codigoGeneracion` is absent (so automatic acceptance is impossible),
whether the evidence becomes a review-only FiscalDocument record, or
exists only as processing events on the EmailMessage, until review
resolves it (§8). The model must never fabricate an identifier.

### 3.3 DocumentFile

Each **successfully stored** original file has its own persistence
record: a `DocumentFile` record represents an original file that has
actually been stored on the filesystem, and is created only on
successful storage. A missing `DocumentFile` record for a required
type (`pdf` or `json`) means that required file has not been stored —
there is no separate entity or record for expected/missing files.
Retrieval/storage attempts and failures are recorded as
ProcessingEvents (§3.5), not as DocumentFile records. A separate record
per file (rather than file fields collapsed onto FiscalDocument) is
recommended because completeness, missing-file retry, and integrity
are per-file concerns: a document can have its JSON stored while its
PDF is still missing. Completeness (§5.3) is derived from the presence
of both required DocumentFile records.

| Candidate field | Purpose |
| --- | --- |
| Internal identifier | Stable record identity for this stored file |
| Fiscal document reference | The FiscalDocument this file belongs to |
| File type | `pdf` or `json` (conceptual values) |
| Relative storage path | Path under `Facturas/YYYY/MM/{pdf,json}/` using the shared document identifier |
| Original filename | Candidate technical metadata, only if useful |
| Storage state | Existence of the record itself means “successfully stored” (§5.4); absence of a required-type record means “not stored” — no missing-file records |
| File size | Candidate technical metadata |
| SHA-256 hash | **Candidate only** — see below |
| Stored-at timestamp | When this copy was stored |

The path and shared identifier must follow §2's structure; the exact
filename convention is undecided.

**SHA-256 — proposed role, not an approved rule:** a hash could
support *file-integrity verification* (confirming stored bytes match
what was retrieved, detecting corruption or accidental alteration).
It is **not** proposed as the fiscal-document identity or duplicate
rule: identical file bytes do not by themselves prove fiscal identity,
and fiscal identity is governed by `codigoGeneracion` and consistency
checks (§6). Whether hashes are computed/stored at all is open (§8).

### 3.4 Email–document association (EmailDocument)

An explicit association entity is **recommended**: the relationship is
many-to-many (one email may carry several fiscal documents; one
document may arrive in several emails), and FiscalFlow must preserve
each source-message association without duplicating the document.

| Candidate field | Purpose |
| --- | --- |
| Internal identifier | Stable identity of this association |
| Email message reference | Source message |
| Fiscal document reference | Document delivered by that message |
| Associated-at timestamp | When the association was established (candidate) |
| Discovering processing event | Link to the ProcessingEvent that established it (candidate) |

A candidate uniqueness rule is one association per
(message, document) pair, supporting idempotent reprocessing (§6).

### 3.5 ProcessingEvent (history/audit)

A minimal append-only event history is **recommended** over mutable
status-only records: current-state fields on EmailMessage/
FiscalDocument (§3.1/§3.2) answer “where are we now?”, while events
answer “how did we get here, and can we re-evaluate?” — which filtering
re-evaluation, retries, and audit requirements need.

Each event conceptually records: internal identifier; timestamp; a
**conceptual polymorphic subject reference** — the event's subject is
one of an email message, fiscal document, document file, or monthly
draft, as applicable to the event kind. The final persistence design
must preserve referential integrity for whichever subject an event
points to; the exact representation of that reference remains
undecided (§8). Each event also records a descriptive kind/outcome
(filtering decision, attachment
inspection decision, optional AI recommendation considered, JSON
validation result, DTE identification result, duplicate-check outcome,
file retrieval/storage result, retry/error, manual-review routing,
draft creation); the acting component kind (deterministic logic, AI
assistance, manual review, system); and a minimal outcome/error detail
where useful.

Constraints: append-only in spirit (corrections are new events, not
rewrites); no full email bodies or unnecessary personal/fiscal data
recorded merely for auditing. For AI-related events, follow
`04-ai-classification.md` §8: model/provider, recommendation,
explanation/evidence, timestamp, and resulting outcome are *candidate*
content — exact fields, retention, and redaction are undecided (§8).

A separate **collection-run entity is not proposed**: no established
requirement needs run-level records beyond message/document history,
and manual vs. scheduled invocation is a trigger distinction, not a
data distinction. If run-level diagnostics later justify it, events
could carry invocation context; that remains an open option (§8).

### 3.6 MonthlyDraft

A persistence record for monthly Gmail drafts, supporting
at-most-one-per-period, safe retry, and audit of what was created.

| Candidate field | Purpose |
| --- | --- |
| Internal identifier | Stable record identity |
| Fiscal period start / end | Reporting period by `fecEmi` (first period may be partial: activation date → month-end) |
| Creation state/outcome | Per §5.5 (conceptual values, final names open) |
| Provider draft identifier | External draft ID when available (Gmail in the initial adapter) |
| Created-at timestamp | When the draft was created (candidate) |
| Error information | When creation failed and a safe retry is needed (candidate) |

The record distinguishes the **fiscal** reporting period from email
reception dates. It does not assume recipient/subject/body values or
any Gmail draft API implementation (all undecided, §8).

Which documents a draft included can be *derived* (complete CCFs whose
`fecEmi` falls in the period at creation time) or *snapshotted* (explicit
draft↔document association records). A snapshot association is
recommended as a **candidate** for auditability of exactly which PDFs
were attached; whether it is stored is an open decision (§8). The
included relationships are shown in §4 accordingly.

### 3.7 DraftDocument (candidate association)

`DraftDocument` is a **candidate** association entity between
MonthlyDraft and FiscalDocument, shown in the §4 diagram. If persisted,
it would preserve exactly which documents were included in a draft at
creation time — an audit snapshot of the PDFs attached, as opposed to
re-deriving inclusion later from the fiscal period alone (documents
collected or completed after creation, or later corrections, must not
rewrite what a past draft contained). Candidate content, if adopted:
internal identifier; MonthlyDraft reference; FiscalDocument reference
(the attached PDF is that document's stored `pdf` DocumentFile, §3.3);
and an inclusion timestamp. Whether this association is persisted at
all — versus inclusion being purely derived from the fiscal period —
remains an open decision (§8); no uniqueness beyond
at-most-one-draft-per-period (§3.6) is proposed here.

## 4. Relationships and cardinality

```mermaid
erDiagram
    EMAIL_MESSAGE ||--o{ EMAIL_DOCUMENT : "source of"
    FISCAL_DOCUMENT ||--o{ EMAIL_DOCUMENT : "delivered by"
    FISCAL_DOCUMENT ||--o{ DOCUMENT_FILE : "stored as originals pdf+json"
    EMAIL_MESSAGE ||--o{ PROCESSING_EVENT : "subject of"
    FISCAL_DOCUMENT ||--o{ PROCESSING_EVENT : "subject of"
    DOCUMENT_FILE ||--o{ PROCESSING_EVENT : "subject of"
    MONTHLY_DRAFT ||--o{ PROCESSING_EVENT : "subject of"
    MONTHLY_DRAFT ||--o{ DRAFT_DOCUMENT : "includes (candidate snapshot)"
    FISCAL_DOCUMENT ||--o{ DRAFT_DOCUMENT : "included in (candidate snapshot)"
```

Cardinality rules (conceptual, not implemented foreign keys):

- **EmailMessage ↔ FiscalDocument is many-to-many**, realized through
  the explicit EmailDocument association (§3.4): one email may be
  associated with one or more fiscal documents; one fiscal document
  may be associated with multiple email messages. No one-to-one
  assumption is made.
- **FiscalDocument → DocumentFile is one-to-many over time, at most one
  stored record per required type**: each DocumentFile represents an
  original successfully stored (§3.3), so completeness requires exactly
  the `pdf` and `json` records to exist (one each), derived from their
  presence. Absence of a required-type record means that file has not
  been stored — no expected/missing-file records exist. Retrieval
  attempts and failures are ProcessingEvents, not file records.
- **ProcessingEvent is append-only history**: zero or more events per
  message/document/file/draft. Each event's subject is a conceptual
  polymorphic reference to one of those four (§3.5); the final design
  must preserve referential integrity, with the exact representation
  undecided.
- **MonthlyDraft ↔ FiscalDocument**: a draft references one fiscal
  reporting period (candidate-unique, §6) and includes the complete
  CCFs whose `fecEmi` lies in that period and whose PDFs were attached.
  The DRAFT_DOCUMENT association above is the candidate snapshot form;
  a purely derived relationship is the alternative (§3.6, §8).

## 5. Processing states and invariants

Five distinct state concepts are kept separate. The value labels below
are **proposed conceptual wording** aligned with `03-workflows.md`
§3.9's descriptive outcomes; final persisted names and transition rules
are open (§8). Nothing collapses into one generic `status`.

| # | Concept | Lives on | Proposed conceptual values |
| --- | --- | --- | --- |
| 5.1 | Email processing outcome | EmailMessage (current projection; history in events) | awaiting processing · excluded by deterministic filtering · candidate requiring inspection · inspected/associated · review or exception · failed (retryable) |
| 5.2 | Fiscal identification/classification outcome | FiscalDocument | CCF identified · not a CCF (e.g. `01`) · unknown/unsupported → review · undeterminable from invalid/incomplete data → review |
| 5.3 | Collection completeness | FiscalDocument (derived from its files) | incomplete · complete (complete only when both required DocumentFile records — `pdf` and `json` — are present) |
| 5.4 | File storage state | DocumentFile (per stored file) | stored — a record exists only after successful storage; absence of a required-type record means “not stored” (retrieval/storage attempts and failures are ProcessingEvents, §3.5; no missing-file records) |
| 5.5 | Monthly draft creation state | MonthlyDraft | creation pending / in progress · outcome uncertain · created (provider draft ID recorded when available) · creation failed, retryable |

Transient vs. terminal: technical failures (including AI failures,
which are not fiscal outcomes at all) are **retryable conditions**
recorded as events; exclusions and identifications are outcomes of a
processing pass whose evidence is retained for possible re-evaluation;
manual-review routing is an awaiting-human outcome, not a failure and
not a rejection invented by the system. Retry counts, timeouts, and
scheduling mechanics are **not** defined here (workflows/operations
topics). A MonthlyDraft in *outcome uncertain* (§5.5) is likewise
transient: the provider may have created the draft even though
FiscalFlow received no successful response, so retrying creation
without reconciliation could produce a duplicate draft for the period.
How that reconciliation works remains an open decision (§8); this model
only guarantees the state can be represented.

Invariants (must hold in any future implementation):

1. A document cannot be complete (§5.3) if either required original
   file is missing — i.e. no stored DocumentFile record exists for
   `pdf` or for `json` (§5.4).
2. A missing `codigoGeneracion` prevents automatic acceptance.
3. An unsupported or ambiguous fiscal document cannot be automatically
   accepted (unknown DTE, credit/debit notes pending their rules,
   malformed/inconsistent data → review).
4. A duplicate email does not imply a duplicate fiscal document
   (message identity ≠ document identity, §6).
5. A complete existing document is not downloaded/stored again —
   except that its JSON may be retrieved/parsed solely to identify it
   for the duplicate check, without storing another copy
   (`03-workflows.md` §3.6).
6. A file is never silently overwritten.
7. Only complete CCF documents with available stored PDFs are eligible
   for monthly drafts (§3.6).

## 6. Identity, uniqueness, and duplicate handling

Four different identity notions must never be conflated:

| Identity | Scope | Basis |
| --- | --- | --- |
| Internal record identity | Within FiscalFlow's persistence | Conceptual surrogate per entity (§3) — an implementation detail |
| Email identity | Within its provider | (provider, provider message ID) |
| Fiscal document identity | Across all source emails | Primarily `codigoGeneracion`, validated for consistency (incl. `numeroControl` when present) |
| File integrity | Per stored original | Path/type under the shared identifier; SHA-256 only as a candidate integrity check (§3.3) |

Candidate uniqueness constraints (to be ratified with the schema, §8):

- **(provider, provider message ID)** identifies one EmailMessage —
  the same provider ID in another provider is a different email.
- **`codigoGeneracion`** is the primary candidate unique identifier
  for a FiscalDocument, applicable once present and validated.
  Missing or conflicting identifiers (e.g. same code with inconsistent
  `numeroControl`/`tipoDte`/`fecEmi`) require explicit handling and
  must **never be silently merged** into one document.
- **`numeroControl`** supports consistency checks; it does not replace
  `codigoGeneracion` and is not mandatory absent an established rule.
- **(email message, fiscal document)** association is a candidate
  unique pair — many emails may point to one document, and (where an
  email carries several) one email to several documents, without
  duplicating either.
- **(fiscal document, file type)** has at most one stored DocumentFile
  at a time; attempts are events (§4), and absence of that record means
  the required file is not stored (§3.3/§5.4).
- **MonthlyDraft period** (start, end) is a candidate unique key,
  enforcing at most one draft per fiscal reporting period.

Duplicate handling follows `03-workflows.md` §3.6: the application
coordinates checks using repository-port queries; the domain defines
identity/duplicate rules and never accesses the database. Identical
file bytes (equal hashes, if hashes are ever stored) are **not** proof
that two fiscal documents are fiscally identical, and distinct bytes
do not by themselves prove distinct fiscal documents — fiscal identity
comes from the identifiers above.

No filename convention is defined here: `<document_identifier>` in
§2 is a placeholder for the shared PDF/JSON stem, whose exact format
remains open (§8).

## 7. Persistence and filesystem boundaries

Consistent with `02-architecture.md` §7:

| Concern | Database (SQLite direction) | Filesystem |
| --- | --- | --- |
| Stores | Processing information: messages, projected fiscal fields, associations, outcomes/events, file references, draft records | The original PDF and JSON bytes, unmodified |
| Accessed via | Repository ports (application boundary); SQLAlchemy only inside the infrastructure persistence adapter | File storage port; filesystem adapter only |
| Never | Holds file blobs in place of originals (§3.2's projection is metadata, not a copy of the JSON); exposes SQLAlchemy types to domain/application | Decides fiscal acceptance — storage mechanics only; acceptance/completeness decisions stay in domain/application logic |

Domain and application layers must not depend on SQLAlchemy or
database-specific types; repository ports belong to the application
boundary and execute queries — duplicate/completeness *decisions*
follow domain rules coordinated by the application.

## 8. Open decisions

Only genuinely unresolved decisions are listed; established rules above
are not reopened:

- Exact field types, nullability, and schema constraints for every
  proposed entity (including internal-identifier generation).
- Exact list of structured fiscal fields projected into the database
  beyond identifiers/`tipoDte`/`fecEmi`/contingency/outcomes.
- Final processing-state names and transition rules for §5's five
  concepts (labels above are proposals aligned with workflow outcomes).
- Exact filename convention / shared identifier stem (and how it
  relates to `codigoGeneracion`).
- Whether/how SHA-256 hashes are stored and used (integrity only —
  never as fiscal identity).
- Exact audit-event fields, retention, and redaction — including how
  much email/fiscal evidence events may retain.
- Whether AI assessments are persisted, and at what level of detail
  (per `04-ai-classification.md` §8/§10).
- How uncertain Gmail draft-creation outcomes (e.g. provider timeout
  after possible creation) are reconciled to guarantee at-most-one
  draft per period.
- Whether a collection-run entity is necessary, or message/document
  processing history suffices (§3.5 recommends the latter for now).
- Representation of review-only evidence when `codigoGeneracion` is
  absent (FiscalDocument record vs. message-level events only, §3.2).
- MonthlyDraft inclusion: stored snapshot association vs. purely
  derived-from-period relationship (§3.7).
- Exact retained EmailMessage metadata set (data minimization, §3.1).
- Candidate uniqueness enforcement details for conflicting
  `codigoGeneracion` values (§6 proposes the rule; mechanics are
  schema-level).

Application-layer DTOs defined in approved unit specifications (e.g.
`StructuredFiscalInfo` and `StoredFiscalDocument` in
[`docs/specs/phase1-unit2-application-foundation.md`](specs/phase1-unit2-application-foundation.md))
are **not** automatically approved persistence entities or database
schema definitions; persistence projections remain the candidate
decisions of §3/§8 above.

## 9. Related documents

- `01-project-overview.md` — purpose, scope, and business rules.
- `02-architecture.md` — layers, ports, persistence/filesystem roles.
- `03-workflows.md` — collection/draft workflows and outcomes (§3.9).
- `04-ai-classification.md` — AI (advisory, email-only) and audit
  principles for AI-related events.
- `06-security.md` — credentials, data handling, retention security.
- `07-setup-and-operations.md` — database/file setup and operations.
- `08-roadmap.md` — phased plan.
- `AGENTS.md` (repository root) — authoritative business rules.
