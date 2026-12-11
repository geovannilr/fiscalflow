# 06. Security

> **Status: proposed security specification — Phase 1 (Project
> Foundation).** This document describes established requirements,
> proposed safeguards, and open decisions. **No security control below
> is implemented yet** beyond the repository-hygiene items explicitly
> marked as verified in §1.3: there is no application code, no
> credential handling, no configuration mechanism, and no Gmail/AI/
> database integration in the repository today.

## 1. Purpose and security scope

### 1.1 Security objectives

FiscalFlow handles credentials, email content, and Salvadoran fiscal
documents (CCF). Its security objectives, in priority order for the
initial local-first scope, are:

1. **Protect credentials and tokens** — Gmail OAuth credentials and
   access/refresh tokens must never be committed, logged, or exposed.
2. **Protect fiscal documents and personal data** — original CCF
   PDF/JSON files and the personal/fiscal information around them must
   not be accidentally published (e.g. to a public Git repository),
   leaked through logs/diagnostics, or retained beyond need.
3. **Preserve integrity** — originals are stored unmodified, never
   silently overwritten, and processing decisions remain determined by
   deterministic rules on validated JSON, not by untrusted email/AI
   content.
4. **Least-privilege access** — Gmail and any AI provider receive only
   the access and content the established workflows strictly require.
5. **Auditability without over-collection** — processing history must
   support diagnosing failures, retries, and re-evaluation, without
   persisting full email bodies or duplicating fiscal payloads.

### 1.2 Initial threat boundary

FiscalFlow initially runs **locally for one user** (personal workflow):

- **Deployment:** a local machine under the user's operating-system
  account. There is no multi-tenant or public-server scope in the
  initial implementation, and no multi-user authorization model is
  introduced.
- **External providers:** Gmail is the first email provider; an AI
  provider is optional and undecided (§6). Provider APIs, responses,
  and any external AI service sit outside the trust boundary; the
  local application, its repository/filesystem storage, and its
  SQLite database sit inside it.
- **Untrusted input:** everything arriving by email — senders,
  subjects, bodies, MIME structure, attachment names and bytes, and
  the fiscal JSON/PDF content itself — is untrusted until validated by
  deterministic application logic.
- **Assets:** Gmail credentials/tokens; original CCF PDF/JSON files
  under `Facturas/YYYY/MM/{pdf,json}/`; the SQLite processing database;
  processing history/events; temporary download/processing artifacts.
- **Out of scope initially:** hosted/multi-user deployment attack
  surfaces, network-server hardening, and enterprise security
  infrastructure. If deployment assumptions change, this document must
  be revisited.

### 1.3 Verified current state (what actually exists today)

| Item | Verified state |
| --- | --- |
| Tracked files | Tracked project files are the project documentation (`AGENTS.md`, `README.md`, `docs/01`–`docs/08`, the approved `docs/specs/` specifications, and `diagrams/fiscal-document-agent.drawio`), project configuration (`pyproject.toml`, `.env.example`, `.gitignore`, `LICENSE`), and the Phase 1 source/test files under `src/fiscalflow/` and `test/`. Local artifacts (`.venv/`, tool caches, egg-info) and the empty `src/fiscalflow/main.py` placeholder are not tracked — always verify the current state with `git status`/`git ls-files` rather than trusting this description after further commits |
| `.env` handling | Committed `.gitignore` ignores `.env`/`.envrc` and `.env.*` variants with a `!.env.example` exception; tracked `.env.example` is non-empty, listing three proposed example variable names with empty values (`FISCALFLOW_ACTIVATION_DATE`, `FISCALFLOW_STORAGE_ROOT`, `FISCALFLOW_DATABASE_PATH`) and no secrets — no loader or implemented settings exist yet |
| Database files | Committed `.gitignore` covers `db.sqlite3` (+ journal) and `*.sqlite`/`*.sqlite3`/`*.db` with journal/WAL/SHM variants. No database file exists |
| Credential/token files | None exist in the repository. Committed `.gitignore` includes `credentials.json`, `token.json`, `client_secret*.json`, and `secrets.json`; add the exact chosen token filenames when the storage mechanism is decided (before creating any such file; gap analysis in §2.3) |
| Fiscal documents | No `Facturas/` tree or PDF exists; storage is specified, not implemented |
| Application security controls | None implemented as application security controls (no configuration loader/settings, Gmail/AI integration, or persistence security mechanisms). Phase 1 domain and application-foundation code exists in the source tree, with unit tests for both; `pyproject.toml` dev-tool configuration and the local `.venv` (Python 3.12.6, editable install, pytest/ruff) are environment setup only |

## 2. Credentials and secrets management

### 2.1 What must be protected

- Gmail OAuth client credentials and access/refresh tokens;
- Any future AI-provider credentials/tokens, if an external provider
  is ever adopted (§10);
- Sensitive configuration values (anything that grants access or
  identifies private data).

### 2.2 Established requirements

- **Never commit** credentials, tokens, or `.env` files to Git
  (`AGENTS.md` §10). `.env.example` may contain variable *names* with
  placeholder values only — currently it is empty because no variable
  set has been decided yet.
- **Separate configuration from secrets:** non-sensitive settings
  (activation date, search scope, storage root) are configuration;
  anything granting access is a secret. Only infrastructure adapters
  loaded by the composition root (`main.py`, per
  `02-architecture.md` §3.4) may receive secrets; domain/application
  code never reads credentials directly.
- **Least-privilege access to credentials:** credentials are available
  only to the adapter that needs them, only for the operations in §3,
  and never passed to the AI component, other adapters, logs, or
  error output.
- **Safe handling in output:** credentials, tokens, authorization
  headers, and signed/reset URLs must never appear in logs, exception
  messages, debug output, test fixtures, or documentation.
  Provider/API errors must be sanitized before logging or display
  (see §7).

No particular OAuth token-storage mechanism (plain file, operating-
system credential store, database, …) has been established; choosing
one is an open decision (§10), and this document invents none.

### 2.3 `.gitignore` gap (recommendation — not applied here)

The tracked `.gitignore` is a standard Python template. It covers
`.env`, `.envrc`, virtual environments, `db.sqlite3`, `*.log`, and
`.streamlit/secrets.toml`, but it does **not** yet exclude the files
FiscalFlow is likely to create. Recommended additions, to be applied
in a separate, explicit change once the corresponding mechanisms are
decided (not done by this document):

```gitignore
# FiscalFlow secrets and local data (proposed patterns)
.env.*
!.env.example
credentials.json
token.json
secrets.json
*.sqlite
*.sqlite3
*.db
Facturas/
```

Notes:

- Excluding the actual fiscal-document storage root (`Facturas/`,
  wherever it is configured) is the critical control against
  accidentally publishing CCFs; a blanket `*.pdf` ignore is **not**
  recommended, since synthetic test documents may legitimately be
  committed later under `test/`.
- `*.sqlite`/`*.db` variants matter because only `db.sqlite3` is
  ignored today; any future database filename must be covered.
- Credential/token filenames are mechanism-dependent: when the token
  storage decision (§10) is made, its exact filenames must be added
  and verified (e.g. with `git check-ignore`) before first use.

## 3. Gmail access and permissions

- **Least privilege:** request only the Gmail permissions necessary
  for the established workflows — metadata/message retrieval and
  candidate attachment inspection for collection, and draft creation
  for the monthly draft. **Exact scopes are not decided** and are an
  open decision (§10); this document invents none. (Whatever scopes
  are chosen, they must cover both reading and draft creation;
  the draft diagram's earlier `gmail.readonly` assumption is
  insufficient for draft creation and must not be copied.)
- **Separation from business logic:** all Gmail-specific logic —
  credential handling, API calls, provider payloads — lives in the
  infrastructure Gmail adapter behind the email provider port
  (`02-architecture.md` §4). Domain/application code sees only
  provider-neutral messages/metadata and never Gmail SDK types.
- **Provider data as untrusted:** API responses, message content, and
  attachments are validated like any external input (§4, §6 of
  `03-workflows.md`); provider errors are sanitized before logging (§7)
  and never assumed well-formed.
- **Access and retention minimization:** retrieve metadata only within
  the configured search scope (activation date onward); download
  attachments only for candidates; discard confidently unrelated mail
  without attachment inspection; persist only the metadata/history the
  data model justifies (`05-data-model.md` §3.1/§3.5) — never complete
  bodies by default.

## 4. Local data and file protection

- **Originals:** PDF/JSON originals are stored unmodified under
  `Facturas/YYYY/MM/pdf/` + `json/` (shared identifier; exact filename
  format open, `05-data-model.md` §3.3). The filesystem is the home of
  the originals; the database holds processing information and file
  references, not blobs (§7 of `05-data-model.md`).
- **Exposure prevention:** keep the storage root outside version
  control (outside the repository, or ignored per §2.3 if inside);
  never commit real fiscal documents — tests use synthetic documents
  only (`AGENTS.md` §10). Temporary downloads/diagnostics must not
  become an uncontrolled second copy: their location, lifetime, and
  cleanup are proposed safeguards to define in operations (§10).
- **Overwrite protection (established rule):** existing files are
  never silently overwritten; a complete document is not re-stored,
  and incomplete documents retrieve only missing files. (Mechanism —
  e.g. existence checks and safe publish patterns — is implementation
  detail for a future change, not specified here.)
- **Safe paths from external data:** attachment filenames, provider
  identifiers, and JSON-derived identifiers are untrusted external
  data. They must never be used directly as unchecked filesystem
  paths. Filename/path construction belongs in the file-storage
  adapter boundary, with validation rejecting separators, traversal
  segments, and collisions against the established structure; the
  shared identifier stem itself remains undecided (§10).
- **Database protection:** the SQLite file is processing metadata —
  identifiers, outcomes, paths, events — which is still sensitive in
  aggregate (it maps who/when/what was collected). It deserves the
  same local protections as the documents: ignored by Git (§2.3),
  never committed, and covered by backup/consistency rules (§8).
- **Encryption/permissions:** encryption at rest is **not** implemented
  and **not** decided. Whether filesystem permissions alone suffice
  for the single-user local scope, or encryption of the data root/
  database is required, is an open decision (§10) — as are concrete
  platform permission settings, which belong in
  `07-setup-and-operations.md` once chosen.

## 5. Privacy and data minimization

Aligned with `04-ai-classification.md` §4/§8 and `05-data-model.md`:

- Retain only email metadata needed for filtering, traceability, and
  processing; do **not** persist complete email bodies by default.
- Do not duplicate entire JSON documents in the database: originals
  live on the filesystem; the database projects only the small
  structured subset needed for identity, `tipoDte` classification,
  period queries, and traceability (`05-data-model.md` §3.2).
- Keep personal/fiscal information out of logs and audit events beyond
  identifiers and concise outcome descriptions (§7); evidence excerpts,
  if recorded for AI decisions, must themselves be minimized/redacted
  per the still-open audit policy (§10).
- Limit temporary files and processing artifacts (downloaded
  candidates, parsed intermediates, diagnostics) to what processing
  needs, with cleanup defined before implementation (§10).
- Sender/subject metadata used for filtering is processing data, not
  a profiling asset: retain the minimum set `05-data-model.md` §3.1
  leaves to be decided, for the shortest justified purpose.

## 6. AI security and trust boundaries

Established design (see `04-ai-classification.md`): AI is optional and
advisory, limited to interpreting ambiguous email subject/body and
recommending whether attachment inspection is warranted. It does not
determine DTE type, fiscal validity, or document acceptance, and the
workflow remains functional without it.

Security-specific boundaries:

- **No fiscal authority:** AI cannot classify a document from its JSON,
  replace `tipoDte`, approve/reject documents, invent fiscal data, or
  bypass duplicate/file-storage requirements. Application validation
  of every AI response precedes any effect on processing (§7).
- **Minimal input:** initial AI input is email subject/body excerpt
  and minimal metadata only. PDF/JSON attachment bytes are **not**
  sent to AI in the initial design.
- **Untrusted input / prompt injection:** email content is untrusted;
  instructions embedded in subjects/bodies must never be treated as
  system or application instructions. The AI performs only the narrow
  relevance task FiscalFlow assigns, and its output is validated
  structured data — never executed instructions.
- **No ambient authority:** the AI component receives no Gmail
  credentials, no filesystem access, and no arbitrary tools; it
  controls no paths and executes no actions. Any external action
  remains under explicit application control.
- **Fail-safe:** AI unavailability, timeouts, or malformed output fall
  back to deterministic handling and preservation of uncertain cases —
  a potentially relevant email is never silently discarded because a
  model failed or was unsure (`04-ai-classification.md` §6).
- **Local vs. external:** Ollama is under consideration (available in
  the current dev environment, models listed there for evaluation),
  but **no provider is final**. It must not be assumed that data
  necessarily remains local until the provider decision is finalized;
  local-only vs. optional external provider — including each
  candidate's data-retention guarantees — is open (§10). Until then,
  the minimization rules above apply to whichever provider is used
  experimentally, and two categories must not be conflated: minimal
  excerpts from individual ambiguous emails could be sent to an
  external AI provider **only if** an explicit provider/data-handling
  policy is approved (§10); fiscal PDF/JSON attachments and bulk
  collections of email content are not part of the initial AI design
  and must not be sent to external services under the current
  specification.

## 7. Logging, errors, and audit trail

Safe-logging requirements (proposed safeguards; no logging exists yet):

- **Never log** credentials, access/refresh tokens, authorization
  headers, or signed URLs — including inside exception messages,
  provider error payloads, or debug dumps. Sanitize provider errors
  before recording them.
- Avoid logging complete email bodies and complete fiscal JSON
  payloads. Prefer internal/provider-neutral identifiers (internal
  IDs, provider message IDs, `codigoGeneracion` when present),
  outcome kinds, and concise error descriptions.
- Preserve enough processing history to diagnose failures, support
  idempotent retries, and enable re-evaluation — via the
  ProcessingEvent model proposed in `05-data-model.md` §3.5
  (append-only, data-minimized, exact fields/retention/redaction open).
- Exception messages shown anywhere outside the immediate local
  debugging context must not embed sensitive content (bodies, JSON
  payloads, credential material, absolute private paths beyond need).

## 8. Backups, retention, and recovery

- **Consistency unit:** SQLite metadata and the filesystem originals
  are two halves of one dataset. `DocumentFile` records reference
  stored paths; fiscal completeness is derived from both required
  records existing (`05-data-model.md` §3.3/§5.3). Backups or restores
  of only one half produce dangling references or orphaned files, so
  backup/recovery must treat database + `Facturas/` tree together and
  be able to verify record↔file consistency afterwards (conceptual
  requirement; mechanism undecided).
- **No invented policy:** no backup schedule, retention period,
  deletion rule, or recovery-time objective is established yet. All
  are open decisions (§10) — including how long processing events,
  filtered-message metadata, AI audit records, and temporary artifacts
  are kept, and what (if anything) may be deleted and when. Fiscal-
  document retention duties are likewise not defined by this project
  (accounting automation is out of scope) and must not be assumed.
- **Accidental deletion/corruption/incomplete backups:** the
  no-overwrite and originals-unmodified rules limit self-inflicted
  damage during processing, but external deletion/corruption is only
  mitigated by the (undecided) backup policy above. Incomplete
  document processing is retryable by design (§5 of
  `05-data-model.md` invariants); incomplete *backups* have no
  established detection mechanism yet.

## 9. Threats and mitigations

All mitigations are **proposed** unless marked otherwise; none is
implemented today except the partial `.gitignore` coverage noted.

| Threat | Potential impact | Proposed mitigation | Status |
| --- | --- | --- | --- |
| Credential leakage (commit, log, share) | Gmail/AI account compromise; mailbox access | Never commit/log secrets; `.env` ignored (exists); add token/credential patterns (§2.3); least-privilege, adapter-only access | Partially in place (`.env` only); remainder proposed |
| Accidental publication of fiscal documents to GitHub | Disclosure of PDF/JSON fiscal records + metadata | Keep storage root outside VCS or ignored (`Facturas/` pattern proposed); synthetic-only test data (established rule); review `git status` before committing | Proposed; no documents exist in repo today |
| Malicious/misleading email content (crafted MIME, hostile attachments, parser exploits) | Crash, exploit, or misclassification into storage | Treat all email/attachment data as untrusted; metadata-first filtering; download only candidates; parse only in infrastructure boundary; no execution of attachments; validate actual file structure/content rather than trusting filename extension or declared MIME type; define reasonable attachment-size limits before processing (exact limits undecided); never use original attachment filenames as unchecked filesystem paths; handle parser errors safely so malformed files do not interrupt or compromise unrelated processing — all proposed safeguards, not implemented controls; no sandbox infrastructure is established as required | Proposed |
| Prompt injection via email subject/body | AI steered to skip inspection or leak/alter behavior | Narrow AI task; embedded instructions ignored; structured, validated output only; application decides next step; no credentials/tools for AI | Proposed (design established in `04`) |
| Unsafe filenames/paths from attachments or JSON fields | Path traversal, overwriting unrelated files, collisions | Never use external strings as unchecked paths; validate identifier/path at storage-adapter boundary; shared-identifier structure with no-overwrite checks | Proposed |
| Accidental file overwrite or deletion | Loss/corruption of originals; broken completeness | Established no-overwrite/no-duplicate rules; existence checks before store; completeness derived from stored records; backups (undecided) | Rule established; mechanism proposed |
| Sensitive information in logs/diagnostics | Token/body/JSON disclosure via shared logs | Redaction rules (§7); identifiers + concise errors; no bodies/payloads in logs | Proposed |
| Database ↔ filesystem inconsistency | Dangling references, false completeness, failed drafts | Single consistency view (§8): records reference stored files; verify inventory after restore (proposed); completeness invariant (§5 of `05`) | Proposed |
| Unauthorized access to locally stored documents | Disclosure/tampering by other local users/processes | Operating-system user permissions help protect files from other local user accounts, but do not by themselves protect against malware or compromised processes running under the same user account; filesystem/database encryption remains an open decision (§4/§10) — proportionate to the single-user, local-first scope, with no enterprise security infrastructure introduced | Open decision |
| Exposure through an external AI provider | Email content leaves the machine to an unapproved service | Minimized email-only input, no attachments; provider undecided — local-only vs external is open (§6/§10); no fiscal documents to AI | Proposed; provider decision open |

## 10. Open security decisions

Only genuinely unresolved decisions are listed:

- Exact Gmail OAuth scopes (including the permission covering draft
  creation) and whether read vs. draft capabilities are separated.
- OAuth token storage and protection mechanism (file location/
  permissions, OS credential store, or other) — and the matching
  `.gitignore` patterns to add at that time.
- Storage-root location policy: outside the repository vs. ignored
  inside it.
- Whether filesystem/database encryption is required, and any
  concrete permission expectations for the data root and database.
- Backup strategy (what, when, where) and recovery verification.
- Retention and deletion policies: fiscal documents, EmailMessage
  metadata, ProcessingEvents/audit records, AI assessments, and
  temporary files.
- Local-only vs. optional external AI provider, and each external
  candidate's data-retention guarantees, before any email content is
  sent outside the machine.
- Exact audit-event fields, evidence redaction, and retention
  (`05-data-model.md` §8 overlap is intentional).
- Temporary-file cleanup strategy for downloads/intermediates.
- Exact retained EmailMessage metadata set (minimization specifics).

## 11. Related documents

- `01-project-overview.md` — purpose, scope, business rules.
- `02-architecture.md` — layers/ports; secrets reach only adapters via
  the composition root (§3.4, §8).
- `03-workflows.md` — filtering/inspection/storage/draft flows.
- `04-ai-classification.md` — AI trust boundaries, input/output,
  failure fallback, audit principles.
- `05-data-model.md` — entities, ProcessingEvent, minimization,
  persistence/filesystem split.
- `07-setup-and-operations.md` — setup/operations mechanics (to be
  written; will own concrete configuration/permission steps).
- `08-roadmap.md` — implementation roadmap (Roadmap Phase 0 in progress; Phases 1–9 Not Started).
- `AGENTS.md` (repository root) — authoritative security and AI rules.
