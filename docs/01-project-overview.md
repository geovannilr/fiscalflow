# 01. Project Overview

## 1. Purpose

This document defines the purpose, objectives, scope, and functional expectations of FiscalFlow.

It serves as the functional reference for the project's development and establishes the business rules and constraints that must guide future technical and architectural decisions.

## 2. Project Description

FiscalFlow is a Python application designed to automate the collection, classification, validation, and organization of Salvadoran Comprobantes de Crédito Fiscal (CCF) received through email.

The initial implementation focuses on a personal workflow using Gmail as the email provider and running locally.

The application is designed with modularity and extensibility in mind, allowing future support for additional email providers and AI services without coupling the core business logic to specific external platforms. Architecturally it follows Clean Architecture / Ports and Adapters (`docs/02`): the domain holds fiscal business concepts and rules, the application orchestrates use cases through ports, and infrastructure implements Gmail, persistence, filesystem, and optional AI adapters. The deterministic core collection workflow must work without AI.

## 3. Problem Statement

Fiscal documents received through email are mixed with other messages and attachments, including:

- Comprobantes de Crédito Fiscal (CCF).
- Consumer final invoices.
- Ordinary commercial invoices.
- Credit notes and debit notes.
- Other unrelated documents.

Manually identifying the relevant documents, verifying their fiscal classification, organizing them by issue date, and preparing monthly collections requires repetitive work.

Incorrectly classifying a document can also lead to accounting and organizational problems.

FiscalFlow aims to reduce this manual effort through automated document processing, conservative classification rules, and traceability.

## 4. Project Objectives

The main objectives are:

1. **Automate document collection:** Retrieve relevant emails and fiscal documents from Gmail starting on a configured activation date.
2. **Identify CCF documents:** Analyze document content to distinguish CCFs from other document types.
3. **Apply reliable validation:** Deterministic JSON parsing/structural validation (outside the domain) and `tipoDte` classification, with optional AI assistance limited to ambiguous emails (§5.1, §7.2).
4. **Organize documents:** Store accepted CCF documents using their issue date.
5. **Prevent duplicates:** Avoid storing the same document multiple times.
6. **Maintain traceability:** Keep records of processed emails and documents.
7. **Simplify monthly reporting:** Create a Gmail draft containing the collected CCF PDFs from the previous month.

## 5. Scope

### 5.1 Initial Scope

The first version of FiscalFlow includes:

- Local execution.
- Gmail integration as the initial email provider.
- Processing emails received from the activation date onward, within a configured email search scope (retrieval only; fiscal organization/reporting use the issue date `fecEmi`).
- Deterministic metadata filtering, then MIME/attachment inspection of candidates only.
- Retrieval and parsing of candidate JSON with technical structural validation outside the domain, and deterministic DTE classification (`tipoDte = "03"` CCF / `"01"` regular invoice in inspected examples; JSON version not used).
- Fiscal identifier validation (`codigoGeneracion` primary — absence blocks automatic acceptance; `numeroControl` additional, consistency when present) and duplicate detection.
- Optional AI assistance **only** for ambiguous emails, recommending whether attachment inspection is warranted. AI never classifies fiscal documents, determines DTE type/fiscal validity, or replaces JSON rules, and the workflow works without AI.
- Manual review for ambiguous, incomplete, unsupported, or inconsistent fiscal documents after deterministic inspection.
- Local storage of original PDF and JSON separately by issue date (`Facturas/YYYY/MM/pdf/` and `json/`, shared document identifier; exact filename format open), complete only when both are stored, with no overwrites/duplicates.
- Traceability of all source emails per document.
- Monthly Gmail draft generation from previously collected complete CCFs (previous fiscal month by `fecEmi`, PDFs only, at most one per period, never sent automatically).

### 5.2 Out of Scope

The following capabilities are excluded from the initial implementation:

- Processing historical emails received before the activation date.
- Automatically accepting ambiguous or insufficiently supported documents.
- Automatically storing consumer final invoices or ordinary commercial invoices as CCFs.
- Automatic handling of credit notes and debit notes.
- Automatically sending monthly emails.
- Cloud infrastructure and cloud-based document storage.
- Multi-agent frameworks.
- Additional email providers such as Outlook.
- AI determination of DTE type or complete fiscal validity, and requiring PDF text extraction/OCR for initial CCF identification (the initial workflow is JSON-based).

Additional email providers may be considered in future versions.

## 6. Main Workflows

FiscalFlow has two main workflows.

### 6.1 Fiscal Document Collection and Classification

This workflow is responsible for identifying, validating, and organizing CCF documents received through email.

The expected process is:

1. Retrieve email metadata from Gmail within the configured email search scope, from the activation date onward (the search period governs retrieval only, not fiscal organization).
2. Apply inexpensive deterministic pre-filtering. Clearly unrelated messages may be excluded without inspecting/downloading attachments when evidence is sufficient; never discard on subject/sender alone. Record filtering decisions for traceability/re-evaluation.
3. For ambiguous emails only, optional AI may interpret subject/body and recommend whether attachment inspection is warranted. AI never classifies the fiscal document or decides validity, and is not required.
4. Inspect candidate MIME structure (metadata before bytes) to locate JSON/PDF candidates, downloading only files needed. Attachment/PDF presence alone does not establish a CCF, and PDF text extraction/OCR is not required for initial classification.
5. Retrieve and parse candidate JSON; perform technical structural validation outside the domain, then apply deterministic rules to the validated fiscal information.
6. Classify by `identificacion.tipoDte`: `"03"` identifies a CCF and `"01"` a regular invoice in the inspected examples (JSON version is not used; other types are not automatically CCFs; credit/debit notes require manual review until their rules are defined). Identification alone does not establish complete fiscal validity.
7. For positively identified CCFs, validate fiscal identifiers (`codigoGeneracion` primary — absence blocks automatic acceptance; `numeroControl` additional, consistency when present) and check for an existing document. An existing complete document is associated with the new email without downloading its PDF again or storing another JSON copy; an existing incomplete document retrieves only missing file(s).
8. For a new CCF, retrieve its PDF and store both originals by `fecEmi` under `Facturas/YYYY/MM/pdf/` and `json/` with a shared document identifier (exact format open), preserving originals unmodified and never overwriting. A document is complete only when both files are stored.
9. Route ambiguous/incomplete/unsupported/inconsistent fiscal documents (including unknown DTE types) to manual review or an exception outcome; record outcomes, errors, retries, associations, and contingency/date information (issue date and reception timestamp kept separate) for traceability.

### 6.2 Monthly Gmail Draft Generation

This workflow prepares a monthly collection of previously processed CCF documents.

The expected process is:

1. Run on the intended first day of each month.
2. Determine the previous **fiscal** reporting period by `fecEmi` (not email reception date). The first report is partial: activation date through the end of that calendar month.
3. Query only locally stored documents (never rescan Gmail) for complete CCFs of that period.
4. Attach only their stored PDFs — never JSON, never incomplete/non-CCF documents, and no summaries.
5. Create at most one Gmail draft per fiscal period, record its outcome, reconcile uncertain creation outcomes before any retry, and leave the draft for manual review and sending.

Behavior when no eligible CCFs exist (empty draft vs. no draft) remains an open decision (§10).

FiscalFlow must never send the monthly email automatically.

## 7. Business Rules

The following rules define the expected application behavior.

### 7.1 Email Processing

- Only emails received on or after the configured activation date are eligible for processing.
- Historical emails received before the activation date must not be processed.
- The initial email provider is Gmail.
- Email reception date and document issue date must be treated as different values.
- The email search period determines which messages are retrieved; the fiscal issue period (`fecEmi`) determines storage organization and monthly reporting. The activation date is the earliest eligible reception date. The retrieval strategy for documents received significantly later than their issue date remains open — no fixed lookback or capture guarantee is established.

### 7.2 Document Classification

- Classification must be based on actual document content, primarily the JSON: deterministic logic outside the domain parses it and performs technical structural validation; the domain then applies DTE/fiscal business rules to the validated information.
- Email subject, sender, attachment filename, and attachment presence must not be sufficient evidence for classification, and the JSON version must not determine the DTE type.
- `identificacion.tipoDte = "03"` identifies a CCF and `"01"` a regular invoice in the inspected examples; other types must not automatically be treated as CCF. These examples do not define every DTE type or fiscal validation rule, and CCF identification alone does not establish complete fiscal validity.
- Only documents positively identified as CCF **and** meeting the established structural and identification requirements may be automatically accepted into the collection workflow. `codigoGeneracion` is the primary fiscal identifier (its absence prevents automatic acceptance); `numeroControl` is additional and used for consistency checks when present.
- Consumer final invoices and ordinary commercial invoices must not be stored as CCF documents.
- Credit notes and debit notes must be sent for manual review until their handling rules are formally defined.
- Unknown/unsupported types and malformed, incomplete, inconsistent, or otherwise insufficiently supported fiscal information must be sent for manual review (or an exception outcome) — never automatically accepted. Model confidence alone must never determine automatic acceptance, and AI must never determine/override the DTE type or fiscal validity.

### 7.3 Document Storage

- Only accepted CCF documents can be stored in the CCF document collection.
- Documents must be organized using their fiscal issue date (`fecEmi`), not the email reception date, with originals preserved unmodified in separate directories under one shared document identifier:

  `Facturas/YYYY/MM/pdf/<document_identifier>.pdf`
  `Facturas/YYYY/MM/json/<document_identifier>.json`

  The exact filename format remains an open decision (§10).
- A document is complete only when both its PDF and JSON have been stored successfully; existing files are never silently overwritten.
- Duplicate documents must be detected without creating duplicate records/files: an already-complete document arriving in another email is associated with its existing record (its PDF is not downloaded again and no second JSON copy is stored; the JSON is still retrieved/parsed as needed to identify it), and an incomplete document retrieves only missing file(s).
- Processing records must be maintained for traceability, preserving each source-email association, processing state, and errors.

### 7.4 Monthly Draft Generation

- A monthly draft is intended to be created on the first day of each month, using only locally stored documents (never by rescanning Gmail).
- The draft must attach only the PDFs of complete CCFs belonging to the previous **fiscal** reporting period (by `fecEmi`); JSON files and incomplete/unverified documents are never attached, and no summaries are included.
- The first (partial) reporting period starts on the activation date and ends on the last day of that month.
- The system must not send emails automatically; the user reviews and sends manually.
- At most one draft must be created per fiscal reporting period. Uncertain creation outcomes must be reconciled before retrying so no duplicate is created.
- Behavior when no eligible CCFs exist (empty draft vs. no draft) remains an open decision (§10).

## 8. Expected Outcomes

When implemented, FiscalFlow is expected to provide:

- A centralized local collection of accepted CCF documents.
- Consistent document classification and organization.
- Reduced manual effort when identifying and filing fiscal documents.
- Better visibility into processed and reviewed documents.
- Protection against duplicate document storage.
- A monthly Gmail draft ready for manual review and sending.

## 9. Assumptions and Constraints

The initial project is based on the following assumptions and constraints:

- Gmail is the only supported email provider in the initial implementation.
- The application initially runs on a local machine.
- Ollama is under consideration as an optional local AI runtime (available in the current development environment for evaluation); it is not finalized or mandatory, and the workflow must operate without AI.
- Document processing must prioritize accuracy and conservative classification over automatic acceptance.
- Documents with insufficient evidence require manual review.
- Fiscal documents and credentials must be handled securely.
- Real fiscal documents must not be committed to the source code repository or used in public test fixtures.

## 10. Open Questions

The following decisions remain open and must be resolved during project development:

- What email search strategy should retrieve documents received significantly later than their fiscal issue date? (No fixed lookback or capture guarantee is established.)
- How should the activation date be configured and persisted?
- How will manual review be presented and managed, including the final handling rules for credit notes and debit notes?
- What are the collection execution frequency and scheduling mechanics? (Manual and scheduled triggers invoking the same use case are established; frequency/mechanics are not.)
- What monthly-draft recipient, subject, and body details apply; what happens when no eligible CCFs exist (empty draft vs. no draft); and how are uncertain draft-creation outcomes reconciled before retrying?
- What additional fiscal validation rules and document attributes are required for sufficient support, beyond the established `tipoDte` examples and identifier checks?

These questions must be resolved before implementing the corresponding functionality.

## 11. Current status and references

FiscalFlow is in Roadmap Phase 0 (Project Foundation, in progress — see `docs/08-roadmap.md`, whose phase numbering is the reference for implementation planning). Documentation `docs/01`–`docs/08` and the four-page proposed diagrams in `diagrams/fiscal-document-agent.drawio` describe the intended design; **no functionality is implemented yet** (no code, dependencies, configuration, database, or integrations exist). Detailed specifications live in `docs/02` (architecture), `docs/03` (workflows), `docs/04` (AI assistance boundaries), `docs/05` (data model), `docs/06` (security), and `docs/07` (setup/operations); `AGENTS.md` remains the authoritative developer/agent instruction summary.