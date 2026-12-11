# 07. Setup and Operations

> **Status: proposed operational design — Phase 1 (Project Foundation).**
> FiscalFlow is still in the documentation/foundation phase. **No
> installation, configuration, OAuth, database initialization, or
> application execution currently works**, because no application code
> exists yet. This guide therefore distinguishes verified current state
> from planned procedures and open decisions throughout. It must be
> updated as implementation progresses; nothing here should be read as
> an executable runbook today.

## 1. Purpose and current implementation status

This guide explains how FiscalFlow is expected to be prepared,
configured, executed, monitored, and maintained once implemented,
following the decisions in `AGENTS.md` and `docs/01`–`08`.

Verified repository state (inspected for this document):

| Area | Verified state |
| --- | --- |
| Tracked in Git | Only `.gitignore` and `LICENSE` (HEAD: initial commit). Everything else is untracked. |
| Documentation | `README.md` and `docs/01`–`docs/08` contain specifications (proposed designs, not implemented functionality); `docs/adr/` is empty |
| Code | None implemented: `src/fiscalflow/{domain,application,infrastructure}/` are empty, `main.py` is empty, no modules/tests |
| Packaging/config | `pyproject.toml` contains the initial configuration (Python `>=3.12,<3.13`; no runtime dependencies; pytest/ruff declared as dev extras); `.env.example` lists three proposed example names (no loader or implemented settings yet); no entry points implemented; `config/` is empty |
| Runtime artifacts | No database, `Facturas/` tree, virtual environment, scripts/CLI, scheduler, or Docker files exist |

Documentation content is a specification to implement against — it is
not evidence that any setup, integration, or workflow works.

## 2. Prerequisites

Expected prerequisites **once implemented** (statuses are explicit):

| Prerequisite | Status |
| --- | --- |
| Python | Required eventually as the implementation language; **supported version undecided** (nothing is declared in `pyproject.toml`). The current development machine happens to run Python 3.12.6 — that is an observation about this machine, **not** a project requirement. |
| Git | Needed to obtain and version the sources (present in the dev environment) |
| Operating system | Current development environment is Windows; the architecture makes no Windows-specific assumptions. Supported OS(s) are **undecided**. |
| Gmail account | Required for the future initial Gmail integration; not needed for anything that exists today |
| Ollama (optional) | Only if the optional AI component is enabled (§6); installed in the current dev environment for evaluation, **not** a finalized or mandatory project dependency |
| Disk space | Needed for originals, the SQLite database, temporaries, and (future) backups; no amount is specified — it scales with collected volume, which is currently unmeasured |

No dependency manager, package, or tool beyond the above is approved
yet; do not invent one (§14).

## 3. Development environment setup

A verified Python development environment already exists in the current
working tree (`.venv`, Python 3.12.6, editable installation, pytest/ruff
— see §1); steps 2–4 below distinguish that environment from the
application setup, which is **not implemented yet** (no loader,
settings, database, or integrations). They are not verified
application-setup instructions.

1. **Clone the repository** (available now):

   ```bash
   git clone https://github.com/geovannilr/fiscalflow.git
   cd fiscalflow
   ```

   Current limitation: as verified in §1, the committed files are
   `.gitignore`, `LICENSE`, `AGENTS.md`, `README.md`, `docs/01`–`docs/08`,
   and the diagram file. `.env.example`, `pyproject.toml`, and `src/`
   are still untracked, and several tracked files carry uncommitted
   working-tree modifications. Cloning the repository therefore
   retrieves only the committed files — it does not retrieve those
   untracked files or uncommitted changes from the current development
   working tree.

2. **Create and activate a virtual environment** *(already exists and
   verified in the current tree — recreate only if unusable)*:

   ```powershell
   # Windows PowerShell (current dev environment)
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   ```bash
   # POSIX shells (equivalent intent, unverified for this project)
   python -m venv .venv
   . .venv/bin/activate
   ```

3. **Install project dependencies** — `pyproject.toml` declares only
   development extras (pytest/ruff) and **no runtime dependencies**.
   The existing `.venv` already contains an editable installation of
   this project plus those tools (verified in the Phase 0 environment
   validation; the venv is git-ignored environment setup, not
   application setup). No configuration loader, settings, database, or
   integrations exist yet, so there is no application setup to perform
   or verify here.
4. **Configure development tools** — pytest and ruff are configured in
   `pyproject.toml` (testpaths/pythonpath; ruff target-version, line
   length, and rule selection) and are present in the existing `.venv`.
   No type checker is configured yet (deferred until typed skeleton
   code exists, §14). There is also nothing to run: `src/fiscalflow/main.py`
   is an empty file and no entry point exists.

## 4. Application configuration

Intended model (per `02-architecture.md` §8 and `06-security.md` §2):
configuration is supplied to infrastructure adapters at composition
time; domain/application code never reads environment variables or
credentials directly. A local `.env` file (already ignored by Git) is
the expected carrier for environment-specific values. `.env.example`
now lists three **proposed example names** —
`FISCALFLOW_ACTIVATION_DATE`, `FISCALFLOW_STORAGE_ROOT`, and
`FISCALFLOW_DATABASE_PATH` — for the established settings below. These
are examples only: **no configuration loader or implemented settings
exist yet**, and their exact mechanisms, defaults, and semantics
remain open (§14). No further variable names are proposed here:

| Setting | Purpose | Sensitive? | Status |
| --- | --- | --- | --- |
| Activation date | Earliest eligible email reception date for collection | No | Proposed example name `FISCALFLOW_ACTIVATION_DATE` only; intended seed-then-persist behavior below; format/mechanism and env-vs-persisted conflict behavior open |
| Email search scope | Which messages are retrieved (independent of fiscal issue dates) | No | Concept established; exact representation/defaults open |
| Storage root | Base of the `Facturas/YYYY/MM/{pdf,json}/` tree | No (its *contents* are sensitive) | Proposed example name `FISCALFLOW_STORAGE_ROOT` only; exact semantics/default and location policy open (outside repo vs. ignored inside; §6) |
| Database location | SQLite database file path | No (the file's contents are sensitive) | Proposed example name `FISCALFLOW_DATABASE_PATH` only; filename/location and initialization strategy open |
| Gmail credentials | OAuth client credentials for the Gmail adapter | **Yes — secret** | Mechanism open; never committed/logged |
| Gmail tokens | Access/refresh tokens for authorized mailbox access | **Yes — secret** | Storage mechanism open (§5) |
| Gmail account/provider selection | Which mailbox the initial adapter reads | Potentially sensitive | Initial provider is Gmail; account-selection mechanics open |
| AI provider & model selection | Optional adapter endpoint/model for ambiguous emails | Endpoint/model: No; credentials (if any): **Yes** | Open (§6); Ollama under consideration only |
| Monthly draft fields | Recipient/subject/body minimal fields | Recipient: potentially sensitive | Open (§9) |
| Logging configuration | Destination/verbosity/redaction mechanics | Settings: No (output must be sanitized per §10) | Open |

**Activation-date persistence (intended behavior, not implemented):**
on first initialization, the activation-date value (proposed example:
`FISCALFLOW_ACTIVATION_DATE`) is used as the initial activation date
and persisted in the application's database. On subsequent executions
the persisted activation date is authoritative, and changing the
environment variable must not silently reset or replace it. The exact
behavior when the environment value conflicts with an existing
persisted value remains an open decision (§14) — no resolution (ignore,
warn, require explicit action, …) is established here. Gmail OAuth
credentials/tokens remain separate files outside environment variables
and Git in all cases (`06-security.md` §2).

## 5. Gmail authorization setup *(planned — no Gmail adapter exists)*

When the Gmail integration is implemented, the intended initial setup
is:

1. Create/configure Google API credentials for the project and enable
   the Gmail API usage the workflows need.
2. Authorize the application with **only the scopes the established
   workflows require** — exact scopes are an open decision (§14); no
   scope names are prescribed here. (Read-only access alone would not
   cover monthly draft creation.)
3. Handle access/refresh tokens through the (still undecided) secure
   storage mechanism (§4/§10): load them only in the Gmail adapter,
   never commit them, never log them or embed them in error messages.
4. Support revocation: if authorization is revoked or a token expires,
   the adapter must fail safely without discarding potentially
   relevant mail, and re-authorization must be an explicit user action.

None of this can be performed today: there are no credentials, no
token code, and no Gmail client in the repository.

## 6. Optional AI provider setup

AI is **optional**. The collection workflow must function without it;
when AI is unavailable, deterministic handling and preservation of
uncertain cases apply (`04-ai-classification.md` §6).

- **Ollama** is a candidate local provider, available in the current
  dev environment for evaluation (`granite3.1-dense:latest`,
  `glm-5.3-flash:cloud`, `qwen3.5:4b` — candidates only, per
  `docs/04` §7). It is **not** a finalized or mandatory dependency of
  the domain or application core.
- Configuration reaches the AI component only through the
  application-level AI port and its infrastructure adapter
  (`02-architecture.md` §4) — never into domain code.
- Model selection/configuration and evaluation criteria/dataset are
  open decisions (§14), as is whether evaluation must remain
  local-only or may optionally use an external provider. Until an
  explicit provider/data-handling policy is approved, minimal
  ambiguous-email excerpts are the only content contemplated, and
  fiscal PDF/JSON attachments or bulk email content must not be sent
  to external services (`06-security.md` §6).
- No setup commands are provided: there is no integration to configure.
  Running FiscalFlow must never require starting a model service.

## 7. Database and filesystem initialization *(planned)*

Intended local data layout:

```text
Facturas/
└── YYYY/
    └── MM/
        ├── pdf/
        │   └── <document_identifier>.pdf
        └── json/
            └── <document_identifier>.json
```

- **SQLite** (initial direction, via SQLAlchemy in the persistence
  adapter) stores processing metadata and references — messages,
  projected fiscal fields, associations, outcomes/events, file
  references, draft records (`05-data-model.md`). Originals remain
  files on disk, never database blobs.
- **Originals are unmodified**; PDF and JSON are stored separately
  under one shared identifier (exact filename format open), organized
  by fiscal issue date (`fecEmi`, year/month), never by reception date.
- A CCF is complete only when **both** originals are stored.
- Database + `Facturas/` tree form **one operational dataset** (§11):
  file records reference stored paths, and completeness is derived
  from both required records existing.
- The storage root must not be accidentally committed (location policy
  and `.gitignore` patterns are open actions, §14; see
  `06-security.md` §2.3).
- Creating the database, directories, and schema is a future
  implementation responsibility. This guide defines no schema,
  SQLAlchemy models, or migrations (see `05-data-model.md` §8).

## 8. Running document collection *(planned procedure)*

No CLI, script, or scheduler exists yet, and none is invented here.
When implemented, operationally:

- **Triggers:** manual execution and future scheduled execution invoke
  the **same** collection use case. Execution frequency and scheduling
  mechanics are open (§14).
- **Scope:** messages are retrieved by configured email search scope
  from the activation date onward. The email *reception* date governs
  retrieval only; the fiscal *issue* date (`fecEmi`) governs storage
  organization and monthly reporting. Late-arrival retrieval strategy
  remains open — no fixed lookback is assumed.
- **Filtering/inspection:** metadata-first deterministic filtering
  (clearly unrelated excluded without attachment download; never
  subject/sender-only rejection), then MIME inspection of candidates.
  Optional AI assists only ambiguous emails (§6).
- **Classification:** deterministic JSON parsing/validation outside the
  domain, then `tipoDte` rules (03 = CCF, 01 = regular invoice in
  inspected examples; JSON version unused; identification ≠ complete
  fiscal validity). Unknown/malformed/incomplete/inconsistent →
  review/exception, never automatic acceptance.
- **Duplicates/idempotency:** identifiers validated first
  (`codigoGeneracion` primary — absence blocks automatic acceptance;
  `numeroControl` consistency when present); existing complete
  documents are associated without PDF re-download or JSON re-storage;
  existing incomplete documents retrieve only missing files; files are
  never overwritten.
- **Retries/manual review:** incomplete (e.g. CCF JSON without PDF) and
  failed processing are recorded for retry; ambiguous/incomplete/
  unsupported fiscal documents route to manual review. Retry counts
  and timeouts are not defined here.

## 9. Monthly Gmail draft workflow *(planned procedure)*

- Intended trigger: **first day of each month** (trigger mechanics
  open, §14).
- Reporting period: the previous **fiscal month by `fecEmi`**. The
  first report is partial — activation date through the end of that
  month; later reports cover complete previous calendar months.
- Source: documents **already collected and stored locally**
  (repository + filesystem). The workflow must not rescan Gmail to
  recollect documents.
- Eligibility: complete CCFs only, attaching their stored **PDFs
  only** (no JSON, no incomplete/unverified documents, no summaries).
- **At most one draft per fiscal period**; repeated runs must not
  duplicate drafts, and failures must retain enough information for a
  safe retry.
- The draft is **never sent automatically** — the user reviews and
  sends it manually. Recipient/subject/body details are open (§14);
  no Gmail API implementation is specified here.

## 10. Monitoring and operational review

No dashboard or monitoring UI exists (or is planned in the documents).
During future operation, the user should be able to review, via the
ProcessingEvent history (`05-data-model.md` §3.5) and current-state
projections:

- Emails excluded by deterministic filtering (with recorded reasons);
- Emails/candidates requiring attachment inspection;
- Optional AI recommendations for ambiguous emails, when AI is enabled;
- Documents identified as CCF vs. not-a-CCF, and review/exception cases;
- Missing PDF/JSON files (incomplete documents) and retry outcomes;
- Processing errors and their retry results;
- Duplicate documents and their additional source emails;
- Monthly draft creation outcomes per fiscal period.

Presentation mechanics (log files, reports, queries) are undecided;
only the *information* requirements above are established.

## 11. Backup, restore, and recovery *(planned requirements)*

- Back up the **SQLite database and the `Facturas/` tree together**:
  neither half alone is sufficient — database-only loses the originals;
  filesystem-only loses identity, outcomes, associations, and draft
  control. Restore must preserve record↔file consistency.
- **Restore verification (conceptual requirement):** after any restore,
  compare database references against actual files — records pointing
  to missing files and files with no record (orphans) must both be
  detectable before trusting the dataset. The verification procedure
  itself is an open decision (§14).
- **Orphaned/missing files:** reconciliation must be explicit and
  non-destructive — recovery must never silently overwrite, delete, or
  “repair” by fabrication; unresolved discrepancies stay visible for
  manual handling.
- **Incomplete operations:** collection retries (§8) recover
  incomplete documents by retrieving only missing files; draft
  creation retries must respect at-most-one-per-period (§9).
- Schedule, destination, retention, retention of backups, and any
  automation are **open decisions** (§14). No backup currently exists
  because no data exists yet.

## 12. Troubleshooting

Planned diagnostic directions only — there are no implemented commands
or recovery tools today.

| Situation | Expected behavior / diagnostic direction |
| --- | --- |
| Gmail authorization failure | Collection's Gmail-dependent steps cannot proceed; fix authorization (§5) before expecting retrieval. No mail is discarded because authorization failed. |
| Expired/revoked token | Re-authorize explicitly (future procedure); preserve already-collected local data untouched. |
| Gmail API unavailable | Treat as a transient provider failure: preserve state, retry later; do not fabricate results. |
| Email has no relevant attachments (after reaching MIME/attachment inspection) | Nothing to store from that message; record the inspection outcome (no fiscal files found) rather than treating it as a fiscal rejection. Distinct from clearly unrelated emails excluded earlier by deterministic filtering without any attachment inspection. |
| JSON malformed or lacking required identifiers | Never auto-accept: route to review/exception; `codigoGeneracion` absence blocks automatic acceptance. |
| JSON identifies a CCF but PDF is missing | Document stays **incomplete** (not complete, not “not a CCF”): retry retrieval or manual review. |
| Duplicate document in another email | Associate the new source email with the existing document; no duplicate record/files; complete documents are not re-downloaded/re-stored. |
| AI provider unavailable | Continue deterministically (§6); uncertain emails are preserved for inspection/manual review, never discarded on AI failure. |
| SQLite database unavailable/corrupted | Stop persistence-dependent processing rather than guessing; protect the existing `Facturas/` originals, restore DB+tree consistently (§11) once backups exist. Do not delete data to force a fresh start. |
| Stored file missing from filesystem | Completeness becomes false (record exists, file absent): re-retrieve the missing file if the source is still available, else manual handling; never overwrite other files to compensate. |
| Monthly draft outcome uncertain | Do **not** blindly create another draft (it may already exist provider-side): reconcile per the future approved mechanism (§14) before any retry, preserving at-most-one-per-period. |

## 13. Operational security checklist *(future operation)*

For use once the application exists — a checklist of intended
practice, **not** evidence that any item is implemented today:

- [ ] No secrets, tokens, or `.env` files committed; `.gitignore`
      patterns verified after the token-storage decision.
- [ ] No real fiscal documents (PDF/JSON) committed; tests synthetic only.
- [ ] Storage root (`Facturas/`) protected: outside VCS or ignored,
      access limited to the local user.
- [ ] OAuth credentials/tokens handled only by the Gmail adapter;
      never logged or displayed.
- [ ] Logs/events contain no credentials, full bodies, or full JSON
      payloads (§7 of `06-security.md`).
- [ ] Backups include **both** SQLite and `Facturas/`, taken consistently.
- [ ] External AI use (if ever approved) follows the explicit
      provider/data-handling policy; attachments never sent initially.
- [ ] Every monthly draft reviewed by the user before sending; nothing
      is ever sent automatically.
- [ ] Untrusted email instructions never treated as application
      instructions (§6 of `06-security.md`).

## 14. Open operational decisions

Only genuinely unresolved items:

- Runtime dependency set and dependency-installation verification
  (Python `>=3.12,<3.13` and pytest/ruff tooling are now configured in
  `pyproject.toml`).
- Configuration loader mechanism and defaults; activation-date
  env-vs-persisted conflict behavior (intended seed-then-persist
  behavior is in §4; conflict resolution is not decided).
- Gmail OAuth scopes and token-storage/protection mechanism.
- Storage-root location policy (outside repo vs. ignored inside).
- Database initialization strategy (schema creation/migrations).
- CLI or other execution interface; scheduler and execution frequency.
- Logging destination, verbosity, and redaction mechanics.
- Backup strategy, destination, retention, and recovery-verification
  procedure.
- AI provider/model selection and configuration, and the external-
  provider data-handling policy.
- Monthly draft recipient/subject/body details and uncertain-outcome
  reconciliation mechanism.

## 15. Related documents

- `01-project-overview.md` — purpose, scope, business rules.
- `02-architecture.md` — layers, ports, composition root, persistence.
- `03-workflows.md` — collection and monthly-draft workflows.
- `04-ai-classification.md` — optional AI boundaries and fallbacks.
- `05-data-model.md` — entities, states, ProcessingEvent, invariants.
- `06-security.md` — credentials, privacy, threats, checklist basis.
- `08-roadmap.md` — implementation roadmap (Roadmap Phase 0 in progress; Phases 1–9 Not Started).
- `AGENTS.md` — authoritative project decisions and workflow rules.
