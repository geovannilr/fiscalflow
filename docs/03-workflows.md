# 03. Workflows

> **Status: proposed workflows — Phase 1 (Project Foundation).**
> This document specifies the intended functional workflows. **Nothing
> described here is implemented yet.** It follows `AGENTS.md` (the
> authoritative source for business rules) and `02-architecture.md`
> (layers, ports, and adapters), and it does not introduce new business
> rules. Where older documents describe superseded behavior, the
> decisions recorded in `AGENTS.md` and summarized here prevail.

## 1. General principles

FiscalFlow has two workflows: **document collection** and **monthly
Gmail draft generation**. Both are described below.

Common principles:

- FiscalFlow is initially a **local-first** application for collecting
  and organizing Salvadoran Comprobantes de Crédito Fiscal (CCF).
- Gmail is the first and only email provider to be implemented
  initially. The workflows below are nevertheless described in
  provider-neutral terms (an email provider port and adapters, per
  `02-architecture.md` §4); Gmail-specific details belong to the adapter,
  not to the workflows.
- Collection can be triggered **manually or by a scheduled execution**;
  both triggers invoke the **same application use case**. The execution
  frequency has **not** been decided.
- Processing must be **idempotent**: repeated executions must not create
  duplicate records or overwrite existing documents.
- **Traceability** between fiscal documents and the email messages
  through which they were received must be preserved.
- Email subject, sender, or body alone can **never** establish that a
  message contains a CCF. Classification is based on the fiscal
  document's actual content — primarily its JSON (see §3.4).
- AI is optional, subordinate to deterministic rules, and never decides
  fiscal validity (see §3.5 and `04-ai-classification.md`).

## 2. Workflow relationship (overview)

Collection populates the local repository and filesystem. The monthly
draft workflow is separate: it consumes **previously collected, stored**
documents and never recollects from Gmail.

```mermaid
flowchart TD
    Trigger["Collection trigger<br/>manual or scheduled<br/>(same use case)"]
    Collect["Workflow 1<br/>Document Collection<br/>(§3)"]
    Stored[("Local repository + filesystem<br/>complete CCFs: PDF + JSON<br/>by fecEmi year/month")]
    MonthlyTrigger["Monthly trigger<br/>first day of month"]
    Draft["Workflow 2<br/>Monthly Gmail Draft (§4)<br/>uses stored documents only<br/>— no Gmail rescan —"]
    GmailDraft["Gmail draft<br/>PDF attachments only<br/>at most one per period"]
    ManualSend["User manually reviews<br/>and sends — never automatic"]

    Trigger --> Collect
    Collect -->|"complete CCFs stored;<br/>also records excluded,<br/>incomplete, duplicate and<br/>review cases for traceability"| Stored
    MonthlyTrigger --> Draft
    Stored --> Draft
    Draft --> GmailDraft --> ManualSend
```

## 3. Workflow 1 — Document Collection

### 3.1 Execution and search scope

- The workflow can be started **manually or through a scheduled
  trigger**; both invoke the same application use case. The scheduled
  execution frequency has not been decided.
- The **initial activation date** defines the earliest point from which
  FiscalFlow collects messages. Only messages received on or after that
  date are eligible; historical email before it is never processed.
- Two independent date concepts must not be conflated:

  | Concept | Determines |
  | --- | --- |
  | **Email search period** | Which email messages are retrieved from the email provider |
  | **Fiscal issue period** (`identificacion.fecEmi`) | The storage year and month (`Facturas/YYYY/MM/...`) and the monthly reporting period (§4) |

- The email reception date and the fiscal issue date are **not** assumed
  to be the same; both are preserved separately (see §3.10).
- The strategy for retrieving documents received significantly after
  their issue period remains an **open decision**. No fixed lookback
  period is defined here, and no search window is guaranteed to capture
  every late-arriving document (see §6).

### 3.2 Retrieve email metadata and pre-filter messages

1. Retrieve the necessary email **metadata** for messages within the
   configured search scope.
2. Apply **inexpensive deterministic pre-filtering** before any
   attachment inspection.
3. Messages that are clearly promotional or unrelated may be excluded at
   this stage **when there is sufficient evidence** that they are not
   relevant — based on the available metadata and content, not on a
   hunch from the subject line.
4. Do **not** discard a message solely because its subject or sender
   does not look fiscal.
5. Record enough information about each filtering decision to support
   traceability and possible future re-evaluation. Do not download every
   attachment from every email.

Examples:

- `Oferta de Temu` may be safely excluded when its available metadata
  and content clearly indicate a promotion.
- `Informe de documento - ... DTE-03...` may still be a CCF candidate
  even if its subject is not obvious.
- `Factura Electrónica Econoparts` may require attachment inspection.

The exact filtering signals and thresholds remain a design decision
(see §6); the examples above illustrate principles, not a complete
signal list.

### 3.3 Inspect candidate messages

- For candidate messages, inspect the **MIME structure** to identify
  possible JSON and PDF attachments.
- Inspected attachment *metadata/structure* is not the same as
  downloading attachment *bytes*: download only the files needed for
  candidate fiscal documents.
- The presence of attachments alone does not establish that a message
  contains a CCF, and neither does the presence of a PDF alone.
- PDF text extraction or OCR is **not** required for the initial
  classification process (§3.4 is JSON-based).

### 3.4 Locate and process the JSON

- The JSON is the **primary source** for identifying the DTE type and
  extracting structured fiscal information.
- Parse the JSON and perform its **technical structural validation
  outside the domain layer** (per `02-architecture.md` §3.1); the domain
  receives validated fiscal information and applies business rules.
- Use `identificacion.tipoDte` as the primary field for DTE
  classification. Under the currently established rule:
  - `tipoDte = "03"` identifies a **CCF**.
  - `tipoDte = "01"` identifies a **regular invoice**, not a CCF.
- Do not use the JSON **version** to determine whether a document is a
  CCF, and do not treat every other DTE type as a CCF. Only
  positively identified CCF documents may be automatically accepted and
  stored; consumer final invoices and ordinary commercial invoices must
  not be stored as CCF documents. Credit notes and debit notes require
  manual review until their handling rules are formally defined.
- The two known examples do **not** define all possible DTE types or
  fiscal validation rules. Accordingly, `tipoDte = "03"` identifies a
  document *as a CCF* under the established classification rules; it
  does **not** by itself establish complete fiscal validity. Any
  additional fiscal validation rules remain to be defined — this
  document does not invent them, and outcomes below therefore say
  “CCF identified,” not “valid CCF” (§3.9).
- Missing fields, malformed JSON, unknown types, or inconsistent fiscal
  identifiers must **never** be automatically accepted as CCFs; route
  them to an appropriate review or exception outcome (§3.9).
- Preserve the original JSON file **without modifying its contents**.

### 3.5 AI-assisted handling of ambiguous emails

- AI assistance is **optional** and is used only when deterministic
  filtering cannot confidently determine whether an email deserves
  further inspection.
- AI may help interpret ambiguous email content and recommend whether
  attachment inspection is warranted. Its output is validated before it
  can influence behavior.
- AI must not replace structured JSON classification, must not decide
  fiscal validity, and must not override the deterministic DTE rules.
  Model confidence alone is never sufficient to accept a document as a
  CCF.
- Clearly unrelated messages should not require AI analysis. AI is not
  a mandatory step for every email.

### 3.6 Validate fiscal identity and detect duplicates

This check runs **before** any PDF is retrieved. Identifying the fiscal
document relies on the JSON attachment retrieved and parsed in
§3.3–§3.4 to extract `codigoGeneracion` — that identifier cannot be
known without accessing the JSON content. The duplicate check therefore
may use a JSON retrieved/parsed solely for identification, while an
already complete document's PDF is never downloaded again and no second
copy of its JSON is stored:

1. For a document positively identified as a CCF (§3.4), validate its
   fiscal identifiers:
   - `identificacion.codigoGeneracion` is the **primary fiscal document
     identifier**. Its absence prevents automatic acceptance.
   - `identificacion.numeroControl` is an **additional identifier**:
     preserved, and used for consistency checks **when present**. It is
     not implied to be mandatory unless an established business rule
     explicitly requires it.
   - If a required identifier is missing, or identifiers are
     inconsistent, route the document to an appropriate review or
     exception outcome (§3.9) — never automatic acceptance.
2. Distinguish the identity of an **email message** (provider message
   ID; Gmail message ID in the initial adapter) from the identity of a
   **fiscal document**: one fiscal document may arrive in more than one
   email.
3. Check whether the fiscal document already exists. The **application
   coordinates** this check using the repository port, which provides
   the persistence queries that identify existing documents; the domain
   defines the identity/duplicate rules and never queries the database
   directly (per `02-architecture.md` §3.1/§4).
4. If the document already exists, **associate the newly discovered
   source email with the existing document** (preserving traceability
   of all source messages):
   - *Existing document is complete* — finish here: the JSON already
     retrieved/parsed for identification (§3.4) is **not stored again**
     (no duplicate copy, record, or file), and the PDF is **not
     downloaded again**.
   - *Existing document is incomplete* — continue to §3.7 to retrieve
     and store whichever required file is still missing, completing
     the **existing** record (no duplicate record or file).
5. If the document does not exist, continue to §3.7 to retrieve its PDF
   and, in §3.8, store both original files.

Repeated emails containing the same fiscal document must never create
duplicate document records or duplicate stored files.

### 3.7 Retrieve and verify the PDF

PDF retrieval happens only when §3.6 shows it is needed — for a new
CCF, or for an existing incomplete document whose PDF (or another
required file) is still missing:

- A CCF must have **both** its original JSON and its corresponding PDF.
  The PDF is the human-readable fiscal document and is required for the
  collection workflow to consider the document complete.
- When a CCF is identified (§3.4) but its PDF is unavailable — or the
  missing required file of an existing incomplete document cannot be
  retrieved — the document is **not** completely processed: record the
  incomplete condition so it can be retried or routed to manual review.
- A missing PDF does not mean the JSON is not a CCF: identification
  (§3.4) is JSON-based and unaffected.
- Never overwrite an existing stored PDF (or JSON) with a newly
  retrieved copy; files already stored are not stored again. In
  particular, a JSON retrieved/parsed only to identify the document and
  perform the duplicate check (§3.6) is not stored again if a copy is
  already stored; for an existing incomplete document, retrieve and
  store only the required file(s) still missing.

### 3.8 Store the fiscal document

Accepted CCF documents are stored by **fiscal issue date**
(`identificacion.fecEmi`), never by email reception date:

```text
Facturas/YYYY/MM/pdf/<document_identifier>.pdf
Facturas/YYYY/MM/json/<document_identifier>.json
```

- The PDF and JSON use the **same document identifier as the filename
  base** so they can be reliably associated. The exact filename format
  remains an open decision (§6).
- Preserve the original PDF and JSON as received, in their respective
  directories; do not overwrite existing files or create duplicates.
- For an existing incomplete document (§3.6), store only the file(s)
  still missing; for an existing complete document, store **nothing**
  again (a JSON retrieved/parsed solely for identification is not
  stored as another copy).
- A document is **complete only when both** its PDF and JSON have been
  stored successfully (identification as a CCF under §3.4 does not by
  itself establish complete fiscal validity).
- Preserve the relevant fiscal information, source email references,
  processing state, and errors needed for traceability (the persisted
  representation itself belongs in `05-data-model.md`).

### 3.9 Processing outcomes, retries, and exceptions

The collection workflow must at least distinguish these descriptive
outcomes (no database schema or implementation-specific state names are
defined here; persistence representation belongs in
`05-data-model.md`). Terminology note: “CCF identified” means classified
as a CCF under the established DTE rules (§3.4); it does **not** claim
complete fiscal validity, whose additional rules remain undefined:

| Outcome | Meaning |
| --- | --- |
| Excluded by deterministic filtering | Message confidently identified as unrelated/promotional; excluded without attachment inspection, with the decision recorded |
| Candidate requiring further inspection | Message has fiscal indicators or remains ambiguous (AI may have assisted, §3.5); proceeds to MIME/attachment inspection |
| Determined not to contain a CCF | Inspected message/documents are not CCFs (e.g. regular invoice `tipoDte = "01"`, consumer final or ordinary commercial invoice); nothing is stored as a CCF |
| CCF identified, fully stored | Document classified as a CCF under §3.4 whose PDF **and** JSON are stored under §3.8 (identification only — not a claim of complete fiscal validity) |
| CCF identified, incomplete | CCF identified from its JSON, but its PDF or another required file is missing; recorded for retry or manual review, never marked complete |
| Invalid, incomplete, unknown, or inconsistent fiscal data requiring review | Malformed/missing JSON fields, unknown/unsupported DTE types (including a missing primary identifier `codigoGeneracion`), credit/debit notes (until their rules are defined), or missing/conflicting identifiers |
| Processing failure that may be retried | A technical failure interrupted processing; the recorded state must allow a safe retry |
| Duplicate: existing complete document via another email | The document already exists complete; the new message is associated with it and processing finishes without downloading the PDF again or storing another copy of the JSON (the JSON was retrieved/parsed only to identify the document and check for duplicates; no duplicate record or file is created) |
| Duplicate: existing incomplete document via another email | The document already exists incomplete; the message is associated with it and processing continues to retrieve/store only the missing file(s), completing the existing record |

Idempotency rules across all outcomes:

- Fully stored documents' PDFs are not downloaded again, and their
  files are not stored again unnecessarily, nor ever overwritten. Their
  JSON may be retrieved/parsed as needed to identify the document and
  perform the duplicate check (§3.6), without storing another copy.
- Incomplete or failed processing can be retried; a retry must not
  create duplicate records or files.
- Additional emails containing an existing document are associated with
  that document rather than creating a new one.

### 3.10 Contingency information and dates

- Preserve `identificacion.tipoContingencia` and
  `identificacion.motivoContin` when present.
- A contingency indicator does **not** automatically invalidate or
  reject a CCF — and does not by itself establish fiscal validity or
  regularization.
- Preserve the fiscal issue date (`identificacion.fecEmi`) and the
  email reception timestamp as **separate values**; folder year/month
  come from `fecEmi` (§3.8).
- Do not infer an actual purchase date from either the issue date or
  the reception date.

### 3.11 Collection workflow diagram (detailed)

```mermaid
flowchart TD
    Start["Start collection<br/>manual or scheduled<br/>(same use case)"]
    Scope["Email search scope<br/>from activation date onward<br/>search period = retrieval only"]
    Meta["Retrieve email metadata<br/>(provider-neutral)"]
    Pre{"Deterministic<br/>pre-filtering"}
    Excluded["Record exclusion<br/>(traceability)"]
    Ambiguous{"Ambiguous?<br/>deterministic rules<br/>not confident"}
    AI["Optional AI assistance<br/>interpret ambiguous email;<br/>recommend inspection<br/>— never decides validity —"]
    Inspect["Inspect MIME structure<br/>(metadata before bytes)<br/>locate JSON + PDF candidates"]
    JSONOK{"JSON available and<br/>technically valid?<br/>(validation outside domain)"}
    Review["Review / exception outcome<br/>recorded; never auto-accepted"]
    DTE{"tipoDte classification<br/>on validated fiscal info"}
    NotCCF["Not a CCF<br/>01 regular invoice:<br/>not stored as CCF"]
    CreditDebit["Credit / debit notes<br/>→ manual review<br/>(handling rules undefined)"]
    Ident{"Fiscal identifiers valid?<br/>codigoGeneracion present;<br/>numeroControl consistent if present"}
    Dup{"Document already exists?<br/>(repository query,<br/>app-coordinated)"}
    ExistsComplete{"Existing document<br/>complete?"}
    AssocComplete["Associate email with existing<br/>complete document — finish<br/>no PDF download; JSON not re-stored"]
    AssocIncomplete["Associate email with existing<br/>incomplete document"]
    RetrieveMissing["Retrieve only missing<br/>required file(s)"]
    RetrievePDF["Retrieve PDF<br/>(JSON already located)"]
    Avail{"Required files<br/>now available?"}
    Incomplete["CCF identified, incomplete<br/>recorded for retry<br/>or manual review"]
    Store["Store originals by fecEmi<br/>Facturas/YYYY/MM/pdf/ + json/<br/>new: both; existing: missing only<br/>shared identifier, no overwrite"]
    Complete["CCF identified, fully stored<br/>traceability recorded"]
    Fail["Processing failure<br/>recorded for safe retry<br/>(idempotent)"]

    Start --> Scope --> Meta --> Pre
    Pre -->|"clearly unrelated,<br/>sufficient evidence"| Excluded
    Pre -->|"fiscal indicators<br/>or candidate"| Inspect
    Pre --> Ambiguous
    Ambiguous -->|"yes"| AI --> Inspect
    Ambiguous -->|"no — clear candidate"| Inspect
    Inspect --> JSONOK
    JSONOK -->|"no: missing / malformed"| Review
    JSONOK -->|"yes"| DTE
    DTE -->|"03 — CCF identified"| Ident
    DTE -->|"01 — regular invoice"| NotCCF
    DTE -->|"credit / debit notes"| CreditDebit
    DTE -->|"unknown / unsupported"| Review
    Ident -->|"no: required identifier<br/>missing or inconsistent"| Review
    Ident -->|"yes"| Dup
    Dup -->|"yes"| ExistsComplete
    ExistsComplete -->|"yes — complete"| AssocComplete
    ExistsComplete -->|"no — incomplete"| AssocIncomplete --> RetrieveMissing
    Dup -->|"no — new document"| RetrievePDF
    RetrieveMissing --> Avail
    RetrievePDF --> Avail
    Avail -->|"no"| Incomplete
    Avail -->|"yes"| Store --> Complete
    CollectFail["Any step fails technically"] -.-> Fail
    Fail -.->|"retry, idempotently"| Start
```

## 4. Workflow 2 — Monthly Gmail Draft

This workflow is separate from collection. It uses only **previously
collected and stored** documents; it must not rescan Gmail to recollect
documents.

### 4.1 Trigger and reporting period

- Intended execution: the **first day of each month**.
- It prepares a Gmail draft containing the PDFs of **complete CCFs from
  the previous fiscal month**.
- The reporting period is based on the fiscal issue date
  (`identificacion.fecEmi`), **not** the email reception date.
- Its only sources are the **local repository and filesystem** (the
  stored collection from Workflow 1).

### 4.2 Retrieve eligible documents

- Query the repository for **complete** CCFs belonging to the
  `fecEmi` reporting period.
- Include only documents whose stored PDF is available; use those
  stored PDF files as the draft attachments.
- Do **not** attach JSON files, and do not include incomplete or
  unverified documents.

### 4.3 Create the draft

- Create a Gmail draft with the eligible PDFs attached.
- **Never send the email automatically.**
- Do not include any summary of establishments, suppliers, or monetary
  amounts: the draft contains the PDF attachments only, apart from any
  minimal email fields required by the implementation.
- The exact recipient, subject, and body configuration are not yet
  established and remain open (§6).

### 4.4 Idempotency and reporting periods

- Create **at most one draft per fiscal reporting period**; repeated
  executions must not create multiple drafts for the same period.
- Record enough information to identify the reporting period and the
  draft created.
- If draft creation fails, retain enough information to support a
  **safe retry** that does not duplicate the draft.
- Do not send or automatically finalize the draft; it remains for the
  user to review and send manually.

### 4.5 Initial partial reporting period

- The first reporting period after activation may be **partial**: it
  covers the period from the activation date through the end of that
  calendar month.
- The first applicable monthly draft represents that partial period.
- Subsequent drafts cover complete previous calendar months. The
  initial partial period must not be confused with normal monthly
  reporting.

### 4.6 Monthly draft workflow diagram (detailed)

```mermaid
flowchart TD
    Start["Run on first day of month"] --> Period["Determine reporting period<br/>by fecEmi (previous fiscal month;<br/>first period may be partial)"]
    Period --> Query["Query local repository<br/>complete CCFs of the period<br/>— no Gmail rescan —"]
    Query --> Eligible{"Complete CCFs with<br/>stored PDF available?"}
    Eligible -->|"none"| NoDocs["No eligible documents<br/>for this period"]
    Eligible -->|"yes"| Exists{"Draft already recorded<br/>for this period?"}
    Exists -->|"yes"| Skip["Do not create another draft<br/>(at most one per period)"]
    Exists -->|"no"| Create["Create Gmail draft<br/>stored PDFs attached only<br/>(no JSON, no summaries)"]
    Create --> Fail{"Creation<br/>succeeded?"}
    Fail -->|"yes"| Record["Record reporting period<br/>and draft created"]
    Fail -->|"no"| RetryInfo["Record failure information<br/>for safe retry"]
    Record --> Leave["Leave draft for manual<br/>review and sending<br/>— never send automatically —"]
    RetryInfo -.->|"safe retry, no duplicates"| Exists
```

## 5. Relationship to architecture and other documents

- Layer/port responsibilities for both workflows are defined in
  `02-architecture.md` (§3.2 use cases, §4 ports); this document defines
  only the functional sequences and outcomes.
- AI classification limits are detailed in `04-ai-classification.md`;
  persisted states/records in `05-data-model.md`; credential, scope, and
  scheduling mechanics in `06-security.md` / `07-setup-and-operations.md`.

## 6. Open decisions

Only genuinely unresolved decisions are listed here; established
decisions above are not reopened:

- **Email search strategy for late-arriving documents** — how to
  retrieve CCFs received significantly after their fiscal issue date,
  without inventing a fixed lookback period or guaranteeing capture.
- **Exact filename format** for stored PDF/JSON pairs (the shared
  `<document_identifier>` stem in §3.8 is a placeholder).
- **Collection execution frequency** (and, consequently, the scheduling
  mechanics; manual and scheduled modes themselves are decided).
- **Handling and presentation of items requiring manual review** —
  including final handling rules for credit notes and debit notes.
- **Monthly draft recipient, subject, and body** details (attachments
  are decided: stored PDFs only).
- **Exact deterministic filtering signals and thresholds** used in
  pre-filtering/candidate selection (§3.2 examples are principles, not
  a complete signal set).
- **Activation-date configuration and persistence** details (the
  activation-date rule itself is established).
- **What constitutes sufficient supporting evidence** beyond the
  currently established `tipoDte` examples and identifier checks for
  positive CCF identification in all cases.
