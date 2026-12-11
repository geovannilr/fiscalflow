# FiscalFlow — Phase 1, Unit 2: Application Foundation

> **Status:** Approved specification
> **Baseline:** `main` at commit `9c8b012`
> **Scope:** `ProcessCandidateFiscalDocument` only
> **Change control:** changes require explicit human approval and must be recorded in a revision note.
> **Revision history:** Clarified `CandidateProcessingResult.document_ref` semantics — when a document record was persisted it always contains that document's normalized `codigo_generacion` (including when `internal_ref` is `None`) and never `internal_ref`; approved clarification, no scope/outcome/port changes.
> **Revision history:** Added AC-017 (existing complete duplicate where `associate_source_email` fails) — test-coverage clarification of FR-007/FR-014, no behavior change.
> **Revision history:** Clarified empty-`original_json_bytes` precedence over DTE classification (FR-002, §D step 1, AC-013) — approved clarification; the current implementation already follows this order, so no behavior change. This specification is the normative reference for this unit and must not be modified during implementation merely to match implementation choices; if implementation reveals a necessary change, stop and request approval first.

Specification only. Nothing is implemented yet. **E** = established in existing documentation (source cited); **P** = proposed here and requiring approval. The six previously approved decisions are preserved throughout: (1) no parser port/component in Unit 2, (2) missing `fec_emi` → manual review, (3) conflicting identifiers prevent source-email association, (4) processing events are best-effort, (5) `codigoGeneracion` is the provisional storage identifier, (6) synchronous Protocols + minimal exception set suffice.

## A. Purpose and problem statement

Unit 1 provides pure domain identification (`classify_dte`, `FiscalIdentifiers`). Unit 2 adds the application foundation for processing **one already-structured fiscal-document candidate**: coordinating domain classification, identifier validation, duplicate detection, conditional PDF retrieval, original-file storage, repository recording, and outcome reporting — behind three ports, tested entirely with fakes. It exists so later units (parser, adapters, collection orchestration, monthly draft) plug into settled seams instead of reshaping them.

## B. Scope

**Included:** the single use case `ProcessCandidateFiscalDocument`; the three ports with only the methods it needs; application models; deterministic outcome/error semantics (§§H–I); acceptance criteria (§J).

**Excluded / deferred:** `CollectFiscalDocuments` orchestration (retrieval, filtering, MIME inspection, run management) — later collection unit; JSON parsing/structural validation implementation and any parser port (Phase 5, §F); Gmail/SQLite/filesystem adapters (Phases 2–3); AI port/adapter (Phase 7); monthly draft use case and draft-creation port method (Phase 8); composition-root wiring in `main.py`, CLI/scheduling, configuration loading; new runtime dependencies.

## C. Functional requirements

| ID | Requirement | Src |
|---|---|---|
| FR-001 | The use case receives structured fiscal fields, the original JSON bytes **separately**, source-email context, and an optional PDF attachment reference. It never parses JSON. | E `03`§3.4, `02`§3.1; P DTO shape |
| FR-002 | `original_json_bytes` **must be non-empty**, and `StructuredFiscalInfo` must represent information extracted from *those same bytes*; ensuring that correspondence is the future parser’s responsibility (§F). Empty bytes → review outcome, no storage (P). Unit 2 performs no parsing and no correspondence verification beyond this emptiness guard. The emptiness guard is evaluated **before** DTE classification, so empty bytes yield `REVIEW_REQUIRED` even when `raw_tipo_dte` would otherwise classify as `NOT_CCF`. | P input contract |
| FR-003 | DTE classification is delegated to domain `classify_dte`: `"03"`→CCF identified, `"01"`→not-CCF, anything else/empty/`None`→review-required. No other code is treated as CCF; no fiscal-validity claim is made. | E `03`§3.4, Unit 1 |
| FR-004 | For CCF-identified candidates, `fec_emi` must be present and identifiers must validate via domain `FiscalIdentifiers` **before** duplicate check, any storage, or association; missing `codigoGeneracion` (or `fec_emi`) → review, never acceptance/fabrication. | E `03`§3.6, `05`§6; P fec_emi gate |
| FR-005 | Existence is checked via the repository port by `codigoGeneracion`; application coordinates, domain defines identity rules, domain never accesses the database. | E `02`§3.2/§4 |
| FR-006 | Identifier consistency against an existing record (`numero_control` when both present, `fec_emi`, DTE type) is checked **before any new storage or association**; any conflict → review outcome, no merge, no store, no associate, no PDF fetch. | E `05`§6; P check set |
| FR-007 | Existing complete duplicate: associate source email, finish; no PDF download, no JSON re-store, no duplicate record/file. | E `03`§3.6 |
| FR-008 | Existing incomplete duplicate: retrieve/store **only** missing file type(s); never overwrite stored originals. | E `03`§3.6–3.8 |
| FR-009 | New CCF exact order: validate structured info + identifiers → existence check → store JSON if missing → retrieve+store PDF if missing and available → save/update record + association → complete only when both file records exist. | E `03`§3.6–3.8 |
| FR-010 | No PDF reference ⇒ store JSON, persist incomplete document, return `CCF_IDENTIFIED_INCOMPLETE`. PDF reference present but fetch raises `EmailProviderError` **or returns empty bytes** ⇒ preserve/store JSON, persist incomplete document when possible, return `FAILED_RETRYABLE` (result may carry the persisted document ref + stored file refs). Retry resumes from the missing PDF only. | E/P — `03`§3.6 + FS-017 in traceability |
| FR-011 | Recovery without overwriting: an already-stored file is recovered via `find_stored_file` → `StoredFileRef` (§E trust rule) and **reused, never re-stored**; if identity cannot be safely reconciled, return review/conflict or `FAILED_RETRYABLE` — never silently reuse or overwrite. No hashing is introduced. | P |
| FR-012 | Originals stored separately by `fec_emi` under `Facturas/YYYY/MM/{pdf,json}/`, shared identifier (provisional: `codigoGeneracion`; exact convention open), JSON unmodified. | E `03`§3.8, `05`§2 |
| FR-013 | Completeness is derived from repository file records: complete only when both `pdf` and `json` records exist; missing record = not stored. | E `05`§3.3/§5.3–5.4 |
| FR-014 | Persistence guarantees by outcome (§I): stored-complete, incomplete (no-PDF-ref path), and duplicate outcomes require their applicable document persistence **and** source-email association to succeed; failure of `save_stored_document` or `associate_source_email` ⇒ `FAILED_RETRYABLE` with already-stored files preserved. `NOT_CCF` and `REVIEW_REQUIRED` require **no** document persistence and **no** source-email association. | P |
| FR-015 | Processing events are **best-effort** secondary audit for every outcome: recording failure never changes the business outcome, is surfaced via the result, and is not retried in-loop. No guaranteed audit persistence is claimed. | P |
| FR-016 | Domain is used only through Unit 1 pure types; application introduces no Gmail/SQLite/filesystem/Pydantic/JSON-parsing/AI dependency. Monthly draft remains a separate future use case. | E `02`§3–4, `08` Phase 1 |
| FR-017 | `EmailProviderPort.fetch_attachment()` must return **non-empty bytes** for a successfully retrieved PDF. Empty bytes are not a stored file and not a successful retrieval: they are treated exactly like an `EmailProviderError` fetch failure (FR-010) — JSON already stored is preserved, the incomplete record + association are persisted when possible, and the outcome is `FAILED_RETRYABLE`. No PDF parsing/content validation is introduced to make this distinction. | P |

## D. Use case: `ProcessCandidateFiscalDocument` (the only Unit 2 use case)

- **Responsibility:** classify one structured candidate, validate identifiers, resolve duplicates, conditionally retrieve/store the PDF, persist record + association (where the outcome requires it, §I), report one outcome. It does not retrieve/filter emails, inspect MIME, parse JSON, or create drafts.
- **Trigger:** invoked by the future collection use case; in Unit 2, invoked directly by tests.
- **Inputs:** `CandidateProcessingInput(source: SourceEmailContext, fiscal_info: StructuredFiscalInfo, original_json_bytes: bytes, pdf_attachment: AttachmentRef | None)`.
- **Outputs:** `CandidateProcessingResult(outcome, document_ref: str | None, stored_file_refs: tuple[StoredFileRef, ...], detail: str | None, event_recording_failed: bool)`. On `FAILED_RETRYABLE` after partial progress the result **may carry** a persisted document ref and already-stored file refs. `document_ref` semantics: whenever a document record was successfully persisted, `document_ref` **always contains that document's normalized `codigo_generacion`** — the stable application-level reference to the fiscal document — including when `internal_ref` is `None`; it must **never** contain `StoredFiscalDocument.internal_ref` (the use case must not depend on database-generated identifiers to identify a fiscal document). `document_ref` is `None` only when no document record was successfully persisted.
- **Processing steps (exact):**
  1. Input-contract guard, then classify: if `original_json_bytes` is empty, return `REVIEW_REQUIRED` immediately (this guard precedes classification, including for `raw_tipo_dte="01"`). Otherwise `classify_dte(fiscal_info.raw_tipo_dte)` → `NOT_CCF` ⇒ return `NOT_CCF` outcome (event recording best-effort only; **no document record, no association**). `REVIEW_REQUIRED` (unknown incl. credit/debit-shaped codes pending their rules) ⇒ review outcome, likewise no record/association.
  2. CCF identified: require `fec_emi` present and build `FiscalIdentifiers` — failure ⇒ review outcome, no record/association/storage.
  3. `find_by_codigo_generacion`: **exists** → consistency checks (FR-006) before anything else; conflict ⇒ review outcome, **no association, no store, no PDF fetch**. **Complete** ⇒ associate source email (required, FR-014), event, `DUPLICATE_COMPLETE_ASSOCIATED`. **Incomplete** ⇒ determine missing types from the record's file references and process them JSON first, then PDF, storing/fetching only missing types and never overwriting: JSON already referenced ⇒ never fetch or store it again; JSON missing ⇒ recover via `find_stored_file` when possible, otherwise store the incoming `original_json_bytes`. PDF missing with no attachment reference ⇒ preserve the incomplete outcome (save updated record + associate, both required). PDF missing with a reference whose fetch raises `EmailProviderError` **or returns empty bytes** ⇒ preserve all previously stored files and any JSON stored during this invocation, persist/update the incomplete record and associate the incoming source email when possible (both required to report the incomplete state; failure of either ⇒ `FAILED_RETRYABLE`), and return `FAILED_RETRYABLE` carrying the existing document ref and all available stored file refs — a retry fetches only the missing PDF. PDF fetch succeeds ⇒ store it using the existing recovery/conflict-reconciliation rules, then save the updated record + associate (both required); outcome stored-complete iff the persisted record now contains both references, else incomplete.
  4. **New:** store JSON (recovery-aware: if `find_stored_file(codigo, JSON)` already returns a ref from a prior failed save, reuse it and do not store again; if `store_original` raises conflict, reconcile via `find_stored_file` — ref ⇒ reuse, no ref ⇒ `FAILED_RETRYABLE`). PDF: no ref ⇒ save incomplete record (JSON ref) + associate ⇒ `CCF_IDENTIFIED_INCOMPLETE`. Ref present but fetch raises `EmailProviderError` **or returns empty bytes** ⇒ save incomplete record (JSON ref) + associate when possible ⇒ `FAILED_RETRYABLE` carrying document + JSON refs. Fetch succeeds with non-empty bytes ⇒ store PDF (same find/conflict reconciliation), save record + associate ⇒ `CCF_IDENTIFIED_STORED`.
  5. Record the processing event (best-effort, FR-015) and return the result. Event failure sets `event_recording_failed` only. For `NOT_CCF`/`REVIEW_REQUIRED` outcomes this event is the *only* persistence the use case attempts.
- **Domain interactions:** `classify_dte`, `DteType`, `IdentificationOutcome`, `FiscalIdentifiers` only.
- **External dependencies:** the three ports in §E — nothing else.
- **Expected business outcomes:** `NOT_CCF`, `REVIEW_REQUIRED`, `CCF_IDENTIFIED_STORED`, `CCF_IDENTIFIED_INCOMPLETE`, `DUPLICATE_COMPLETE_ASSOCIATED`, `FAILED_RETRYABLE` (descriptive application outcomes, not persisted state names — `docs/05` §5 names remain open).
- **Technical failure behavior:** per §I; already-stored files are preserved and recovered per §E/§H.

## E. Ports and application models

**EmailProviderPort** — one method: `fetch_attachment(attachment: AttachmentRef) -> bytes` (conditional PDF retrieval). **Contract: a successful retrieval returns non-empty bytes**; returning `b""` is a retrieval failure equivalent to raising `EmailProviderError` (FR-017). No listing/filtering/MIME methods. Failures: `EmailProviderError`.

**DocumentRepositoryPort** — the authoritative record of documents and their stored files (`docs/05` §3.3/§5.3):
- `find_by_codigo_generacion(codigo) -> StoredFiscalDocument | None`
- `save_stored_document(record) -> StoredFiscalDocument` — **creates or updates** the document and returns its persisted projection, **including file references** (and its internal ref once assigned by Phase 2 persistence).
- `associate_source_email(provider, provider_message_id, document) -> None` — idempotent.
- `record_processing_event(event) -> None` — best-effort (§I).
- Failures: `RepositoryError`.

**FileStoragePort** — bytes mechanics only; the repository stays authoritative for which files a document has:
- `find_stored_file(document_identifier, file_type) -> StoredFileRef | None` — returns a reference **only** for an original file that FiscalFlow itself manages and that is identified by the requested `(document_identifier, file_type)`; stored originals are immutable once stored. If the adapter cannot establish that identity reliably, it must return `None` (or raise) rather than a reusable reference — the use case must then **not** silently reuse the file and must **not** overwrite it (outcome per §H/§I). Used only for recovery reconciliation: (a) before storing a missing type when a previous save may have failed after storage (reuse ref, never re-store), and (b) after a `StorageConflictError` from `store_original`. It is *not* part of the normal duplicate path, where completeness is read from the repository record.
- `store_original(document_identifier, file_type, content: bytes) -> StoredFileRef` — refuses overwrite (`StorageConflictError`); other failures `StorageError`. Empty content is never a successful store under this contract either (the PDF-side emptiness rule is FR-017; a zero-byte original JSON is already excluded by FR-002).
- Failures: `StorageError` / `StorageConflictError`.

**Models** (`application/models.py`, frozen dataclasses / StrEnums):
- `SourceEmailContext(provider: str, provider_message_id: str, received_at: datetime)`.
- `StructuredFiscalInfo` — **structured fields only, never JSON bytes**: `raw_tipo_dte: str | None`, `codigo_generacion: str | None`, `numero_control: str | None`, `fec_emi: date | None`, `tipo_contingencia: str | None`, `motivo_contin: str | None`. *Domain-validated:* DTE classification; identifier presence/normalization. *Application-validated:* `fec_emi` presence before storage; consistency vs. existing record. *Parser-validated (deferred):* JSON syntax/structure, field extraction/type conversion, and the guarantee that these fields were extracted from the very `original_json_bytes` supplied alongside (FR-002) — Unit 2 does not parse and does not verify that correspondence beyond the non-emptiness guard.
- `CandidateProcessingInput(source, fiscal_info, original_json_bytes: bytes, pdf_attachment: AttachmentRef | None)` — JSON bytes live **here only**, passed separately and stored unmodified.
- `AttachmentRef(provider_message_id, attachment_id, declared_content_type, filename)` — opaque provider-neutral ids; declared type/filename are untrusted hints, never paths.
- `StoredFiscalDocument` — the repository's persisted projection (not an approved database schema):

  | Field | Type | Requirement |
  |---|---|---|
  | `internal_ref` | `str \| None` | Optional |
  | `codigo_generacion` | `str` | Required |
  | `numero_control` | `str \| None` | Optional |
  | `dte_type` | `DteType` | Required |
  | `fec_emi` | `date` | Required |
  | `tipo_contingencia` | `str \| None` | Optional |
  | `motivo_contin` | `str \| None` | Optional |
  | `file_refs` | `tuple[StoredFileRef, ...]` | Required |

  Invariants: `codigo_generacion` is the normalized primary fiscal identifier; `dte_type` must represent CCF for documents persisted by this use case; `fec_emi` is mandatory for persisted documents; contingency fields are preserved without treating contingency as rejection or invalidity; at most one reference per `FileType`; completeness is derived from the presence of both PDF and JSON references. No independent completeness status field is introduced. `internal_ref` remains optional and is reserved for internal repository/persistence use: it is never exposed as `CandidateProcessingResult.document_ref`, which always carries `codigo_generacion` for a persisted document (see §D).

- `StoredFileRef` — reference to one FiscalFlow-managed original:

  | Field | Type | Requirement |
  |---|---|---|
  | `document_identifier` | `str` | Required |
  | `file_type` | `FileType` | Required |
  | `storage_ref` | `str` | Required |

  `storage_ref` is an opaque reference identifying the FiscalFlow-managed original; the application must not construct, parse, or depend on filesystem paths — the storage adapter owns physical and relative path details. No hashing, file size, or other metadata is added.

- `ProcessingEventRecord` — best-effort secondary audit record (FR-015):

  | Field | Type | Requirement |
  |---|---|---|
  | `occurred_at` | `datetime` | Required |
  | `event_type` | `str` | Required |
  | `outcome` | `str` | Required |
  | `provider_message_id` | `str` | Required |
  | `codigo_generacion` | `str \| None` | Optional |
  | `detail` | `str \| None` | Optional |

  Timestamps are created by the application in UTC using `datetime.now(UTC)`; no injectable clock abstraction is introduced in Unit 2. Recording failure must not alter the business outcome. No `actor_kind`, polymorphic subject model, extensible event taxonomy, or additional audit abstraction is added.

- `FileType(PDF/JSON)`, `CandidateProcessingResult` as in §D.

## F. JSON parsing boundary

Unit 2 implements **no parser and no parser port**. The seam is explicit instead of faked-in-production:

- UC-2 consumes `StructuredFiscalInfo` + `original_json_bytes` as *separate* inputs. Whoever produces `StructuredFiscalInfo` from bytes in production is the **future parser component (Phase 5)**, whose placement (application-internal component vs. infrastructure adapter vs. a port) is **not decided here** — `docs/02` only establishes “outside the domain, before domain rules.”
- In Unit 2 tests, fakes construct `StructuredFiscalInfo` directly; that simulates the future parser’s *output*, and the specification says so wherever the seam appears. No production code path pretends bytes arrived already structured, and no acceptance criterion claims bytes→classification end-to-end.
- The deferred collection unit will own fetching JSON bytes and invoking that future component; UC-2’s contract is designed so that wiring needs no change to UC-2 itself.

## G. Deterministic email filtering

**Deferred with the collection unit — not specified or implemented in Unit 2** beyond preserving the boundary UC-2 relies on: candidates reach UC-2 only after deterministic filtering + MIME inspection (`docs/03` §3.2–3.3; AI, when it exists in Phase 7, may only *recommend* inspection for ambiguous emails and is never required — `docs/04` §3/§6). Unit 2 tests therefore start from already-selected candidates; no filtering signals, thresholds, or AI behavior are defined or tested here, and nothing in UC-2 may discard an email.

## H. Completeness, idempotency, and recovery

- **New CCF:** §D step 4 order (validate → existence → JSON → PDF → save+associate → complete iff both records exist).
- **Existing complete:** associate only; no PDF download, no JSON re-store (incoming JSON bytes were used solely for identification, per the input contract).
- **Existing incomplete:** missing types are determined from the repository record and processed JSON first, then PDF; a type already referenced by the record is never re-fetched or re-stored, and a missing type with an orphaned stored file is recovered via `find_stored_file` (§E trust rule). If the missing PDF’s fetch raises `EmailProviderError` or returns empty bytes, all previously stored files and any JSON stored during this invocation are preserved, the incomplete record is persisted/updated and the incoming source email associated when possible, and the outcome is `FAILED_RETRYABLE` carrying the existing document ref and all available stored file refs — a retry fetches only the missing PDF. The PDF-only case (only JSON missing) is unchanged: store/recover only the incoming JSON and do not touch the existing PDF.
- **JSON-only stored** (new CCF whose PDF attachment is absent, or whose PDF fetch failed/was empty after JSON storage): JSON original preserved, incomplete record + association persisted when possible, outcome `CCF_IDENTIFIED_INCOMPLETE` (absent ref) or `FAILED_RETRYABLE` (fetch raised/empty); retry fetches/stores **only the PDF**.
- **PDF-only stored** (existing record has PDF, new email supplies the JSON): store only the incoming JSON; existing PDF untouched; complete when both records exist.
- **Attachment download failure** (raise **or empty bytes**, FR-017): if before any store ⇒ `FAILED_RETRYABLE`, nothing stored; if after JSON storage ⇒ JSON preserved, incomplete record persisted when possible, `FAILED_RETRYABLE` carrying document/JSON refs.
- **Storage failure:** conflict ⇒ reconcile via `find_stored_file` (reuse ref, or `FAILED_RETRYABLE` if no reliable ref); other storage errors ⇒ `FAILED_RETRYABLE`; no record is marked complete without both stored records (FR-013). A file whose identity the adapter cannot reliably establish is never silently reused or overwritten (§E).
- **Repository failure after storage:** files remain on disk; outcome `FAILED_RETRYABLE`; retry finds no/incomplete record and reconciles each needed file via `find_stored_file` before any store, so nothing is overwritten and no duplicate copy is made. The inverse divergence (record references a file storage cannot find during reconciliation) is surfaced as review/conflict or `FAILED_RETRYABLE` — never silently repaired by overwriting.

## I. Error handling and guarantees

| Outcome class | Members | Persistence guarantee |
|---|---|---|
| Business outcomes requiring persistence | `CCF_IDENTIFIED_STORED`, `CCF_IDENTIFIED_INCOMPLETE`, `DUPLICATE_COMPLETE_ASSOCIATED` | **Required:** the applicable `save_stored_document` (create/update incl. file refs) **and** `associate_source_email` must succeed before the outcome is reported; either failing converts the result to `FAILED_RETRYABLE` (FR-014). |
| Business/manual-review outcomes without document persistence | `NOT_CCF`, `REVIEW_REQUIRED` (unknown DTE, missing `codigoGeneracion`/`fec_emi`, conflicting identifiers, empty JSON bytes) | **No** document record and **no** source-email association are created or required; nothing is stored. Only the best-effort event (below) may be recorded. |
| Retryable technical failures (returned) | `FAILED_RETRYABLE` — `EmailProviderError`/empty-PDF fetch (FR-017), `StorageError` (non-conflict), `RepositoryError` on find/save/associate | Partial progress (stored files, any persisted incomplete record + new association when persistence succeeded, and all available document/file refs) is preserved and carried in the result; never represented as successful completion. For a PDF fetch failure on an existing incomplete document this includes the updated incomplete record and retained refs (§H, AC-016). |
| Propagating errors | Programming errors, caller contract violations beyond FR-002’s emptiness guard, unexpected exceptions outside the port taxonomy | **Propagate.** Only the defined port exceptions are caught, and only around their port calls. No broad `except Exception`. |

**Event guarantee (explicit):** events are **best-effort secondary audit for every outcome class**. Recording failure never changes, delays into a retry loop, or invalidates the business outcome (including `NOT_CCF`/`REVIEW_REQUIRED`, where the event is the only persistence attempted); it is surfaced via `event_recording_failed`. Guaranteed audit persistence is **not** claimed. The authoritative trace for stored/duplicate/incomplete outcomes is the required document record + association; for non-CCF/review outcomes there is intentionally no document trace beyond the best-effort event.

## J. Acceptance criteria

| ID | Criterion |
|---|---|
| AC-001 | New CCF success: JSON+PDF stored, record+association saved, outcome `CCF_IDENTIFIED_STORED`. |
| AC-002 | `tipoDte="01"` → `NOT_CCF`; zero storage calls, zero document saves/associations (event attempt only). |
| AC-003 | Unknown/empty/`None` tipoDte, or CCF with missing `fec_emi` → review outcome; nothing stored or associated. |
| AC-004 | Missing/blank `codigoGeneracion` → review outcome; no acceptance/storage/fabrication. |
| AC-005 | Existing complete duplicate → association recorded; PDF **never fetched**, JSON never re-stored, no duplicate record. |
| AC-006 | Existing incomplete (JSON only) → only PDF fetched/stored; complete; stored JSON bytes untouched. |
| AC-007 | Existing incomplete (PDF only) → only incoming JSON stored; complete; stored PDF untouched. |
| AC-008 | New CCF without PDF reference → JSON stored, incomplete record persisted, outcome `CCF_IDENTIFIED_INCOMPLETE`. |
| AC-009 | PDF fetch raises `EmailProviderError` after JSON storage → JSON preserved, incomplete record persisted, outcome `FAILED_RETRYABLE` with document/JSON refs; retry stores only the PDF without overwriting JSON. |
| AC-010 | Storage conflict/failure → reconciled via `find_stored_file` ref reuse or `FAILED_RETRYABLE`; never overwrites, never complete without both records. |
| AC-011 | Repository save/association failure after storage → `FAILED_RETRYABLE`; retry reconciles existing files via `StoredFileRef` and completes the record without re-storing. |
| AC-012 | Conflicting identifiers (`numero_control`/`fec_emi`/DTE vs. existing) → review outcome; **no** new storage, PDF fetch, or association. |
| AC-013 | Empty `original_json_bytes` → review outcome, nothing stored (input contract; no parsing attempted) — including when `raw_tipo_dte="01"` (the guard precedes classification, so the outcome is `REVIEW_REQUIRED`, not `NOT_CCF`). |
| AC-014 | Event-recording failure → business outcome unchanged with `event_recording_failed`; domain imports stdlib only and no runtime dependencies added. |
| AC-015 | PDF fetch returns empty bytes (`b""`) → treated as retrieval failure: JSON preserved, incomplete record persisted when possible, outcome `FAILED_RETRYABLE`; retry fetches only the PDF and never overwrites the JSON. |
| AC-016 | Existing incomplete document with JSON already stored and missing PDF: when PDF fetching raises `EmailProviderError` or returns empty bytes, preserve the JSON unchanged, persist/update the incomplete record and source-email association when possible, return `FAILED_RETRYABLE` with available document/file references, and ensure a retry fetches only the missing PDF without overwriting JSON. |
| AC-017 | Existing complete duplicate where `associate_source_email` fails: return `FAILED_RETRYABLE`; do not fetch the PDF, store files, or create a duplicate document record. A retry must associate the source email without reprocessing the existing files. |

## K. Test strategy

In-file fakes only: `FakeEmailProvider` (scripted fetch bytes — including an empty-bytes case — failures, call counters proving AC-005’s no-fetch), `FakeDocumentRepository` (dict by `codigoGeneracion`, association/event logs, injectable failures), `FakeFileStorage` (dict by `(identifier, FileType)`, refuses overwrite, implements `find_stored_file` incl. the unidentifiable-file case, injectable failures). One test group per AC above, parametrized where natural; all values synthetic. No network, disk, real mailbox, or real fiscal data.

## L. Implementation sequence (upon approval)

1. `application/__init__.py` + `models.py` (incl. `StructuredFiscalInfo`, input contract documented) — imports + ruff clean.
2. `ports.py` (3 Protocols with the §E methods only + minimal exceptions) — fakes implement them.
3. UC-2 classify/identifier branches — AC-002–004, AC-013 green.
4. UC-2 new-document path incl. no-PDF-ref and fetch-failure/empty-bytes branches — AC-001, AC-008, AC-009, AC-015 green.
5. UC-2 duplicate/recovery branches (complete incl. association failure, both incomplete directions incl. existing-incomplete PDF fetch failure, conflict, storage/repository failure reconciliation) — AC-005–007, AC-010–012, AC-016, AC-017 green.
6. Event-failure + boundary cases (AC-014), full `pytest`/`ruff check`/`ruff format --check` green. No commit/push/PR actions inside the implementation step.

## M. Traceability matrix

| Requirement | Source | Acceptance | Status |
|---|---|---|---|
| FR-001/002 input contract, no parsing | `03`§3.4, `02`§3.1 | AC-001–004, AC-013 | Covered (parser deferred) |
| FR-003/004 classification, no validity claim | `03`§3.4, Unit 1 | AC-001–003 | Covered |
| FR-005–007 duplicates/identity by state | `03`§3.6, `05`§5–6 | AC-004–007, AC-012, AC-017 | Covered |
| FR-008/009/011/013 storage order, completeness, recovery | `03`§3.8, `05`§3.3/§5.3 | AC-001, AC-006–011, AC-016 | Covered |
| FR-010/017 missing-PDF vs fetch-failure (incl. empty bytes) | `03`§3.6 + `05`§5.3–5.4 + this specification §C FR-010/FR-017, §H | AC-008, AC-009, AC-015, AC-016 | Covered |
| FR-012/014 storage structure, required persistence ops | `03`§3.8, `05`§2 | AC-001, AC-005–011, AC-017 | Covered |
| FR-015 best-effort events | `05`§3.5 + this specification §C FR-015, §I | AC-014 | Covered |
| FR-016 no AI/infra in domain path | `02`§3–4, `08` Phase 1 | AC-014 | Covered |
| Filtering/collection orchestration, MIME, AI hook | `03`§3.1–3.3/§3.5, `04` | — | **Deferred** (collection unit / Phase 7) |
| JSON parser production | `03`§3.4 | — | **Deferred** (Phase 5) |
| Monthly draft | `03`§4, `08` Phase 8 | — | **Deferred** (Phase 8) |

Deferred items above are explicitly **not** claimed as implemented by Unit 2.

### Remaining design issue (no resolution invented)

The one genuinely open architectural point this specification deliberately leaves undecided — because deciding it needs your input, not another abstraction — is **where the future parser lives** (application-internal component fed by fetched JSON bytes, vs. a fourth port, vs. parser logic inside a later infrastructure adapter). Unit 2 is designed so all three options remain implementable without changing `ProcessCandidateFiscalDocument`’s contract; the choice should be made when the Phase 5 fiscal-processing unit is specified, informed by the real JSON structures then in hand.
