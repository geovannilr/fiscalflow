# 04. AI-Assisted Email Classification

> **Status: proposed design — Phase 1 (Project Foundation).**
> Nothing in this document is implemented yet: no AI integration exists,
> no model has been selected for the application, and `pyproject.toml`
> declares no dependencies. The filename (`04-ai-classification.md`)
> predates the current terminology; as explained below, AI here assists
> with *email* relevance only — it does not classify fiscal documents.

## 1. Purpose and scope

FiscalFlow receives a mixture of fiscal documents, commercial
notifications, promotions, and unrelated personal messages. Most
messages can be handled cheaply and predictably with deterministic
rules, and for candidate messages the fiscal JSON — not any language
model — determines the DTE type (see `03-workflows.md` §3.4).

AI may nevertheless be useful for a narrow residual problem: some
emails are genuinely ambiguous at the metadata/body level. Their
subject or body neither clearly identifies them as unrelated nor
provides fiscal indicators strong enough to proceed confidently. A
language model can sometimes help interpret that natural-language
content (typically Spanish) and recommend whether attachment inspection
is warranted, saving unnecessary downloads while avoiding careless
discards.

Guiding principle: **rules first, AI for ambiguity.**

- Deterministic filtering is attempted first because clear cases should
  be handled cheaply, consistently, and auditably, without downloading
  attachments or invoking a model.
- AI is considered only for ambiguous emails that might contain fiscal
  documents. Clearly unrelated emails need no AI analysis, and emails
  with sufficient fiscal indicators proceed to inspection without it.
- AI is **optional**. It must not become a mandatory dependency of the
  core collection workflow, which must remain operational without any
  AI provider.

The initial implementation targets the user's Gmail workflow, but the AI
component is independent of the email provider: it sits behind an
application-level port with an infrastructure adapter (see
`02-architecture.md` §4), receives provider-neutral email content, and
contains no Gmail-specific logic. Future email providers would reuse
the same boundary.

Two kinds of ambiguity must not be conflated (per `AGENTS.md` §2):
*email ambiguity* — whether a message deserves attachment inspection —
may receive optional AI assistance; *fiscal document ambiguity* — a
document that remains ambiguous, incomplete, or unsupported after
deterministic inspection — goes to manual review, never automatic
acceptance.

## 2. Responsibilities: deterministic logic vs. AI

### 2.1 Deterministic application logic (never delegated to AI)

Deterministic (non-AI) logic is responsible for:

- Gmail metadata retrieval and initial filtering;
- MIME structure inspection when required;
- JSON parsing and technical structural validation (performed outside
  the domain, at the application/infrastructure boundary — see
  `02-architecture.md` §3.1);
- Extraction and interpretation of structured fiscal fields from the
  validated JSON;
- DTE classification using `identificacion.tipoDte` — `"03"` identifies
  a CCF and `"01"` a regular invoice under the currently established
  examples (identification as a CCF does not by itself establish
  complete fiscal validity);
- Required identifier checks, including `codigoGeneracion` as the
  primary fiscal document identifier;
- Duplicate detection and persistence (domain rules, application
  coordination, repository-port queries);
- PDF retrieval and file storage;
- Processing states and error handling.

The domain defines fiscal business rules and receives already-validated
fiscal information; it must not depend on Pydantic, JSON parsing
libraries, a database, or any AI SDK. The AI must never override any of
the responsibilities above.

### 2.2 AI assistance (advisory only)

AI may assist with:

- Interpreting ambiguous email subject lines and body content;
- Evaluating whether an ambiguous email appears potentially related to
  a fiscal document;
- Recommending whether the application should inspect the email's
  attachments;
- Providing a short explanation and the supporting evidence from the
  supplied email content.

That is the complete initial role. AI assistance is a recommendation
input to application logic, not a decision authority, and no
multi-agent or autonomous orchestration is introduced for it.
## 3. Email classification strategy

Intended decision flow (detailed workflow in `03-workflows.md` §3.1–3.5):

1. Retrieve email metadata for messages within the search scope
   (from the activation date onward).
2. Apply inexpensive deterministic filtering.
3. Exclude clearly unrelated emails **without** inspecting or
   downloading attachments, when the available evidence is sufficient.
   Never discard solely because a subject or sender “does not look
   fiscal.”
4. Emails with sufficient fiscal indicators proceed to MIME/attachment
   inspection without AI. Emails that remain ambiguous after deterministic
   filtering may be evaluated by AI (§2.2), before attachment inspection.
5. The application validates the AI response and considers its
   recommendation together with the deterministic evidence. AI may
   recommend attachment inspection, but it does not make the final
   decision. If AI is unavailable, unusable, or uncertain, a potentially
   relevant email must not be discarded; the application follows a
   conservative fallback and preserves it for inspection or manual review.
6. JSON content — not AI interpretation of the email — determines the
   DTE type (§2.1). Fiscal document ambiguity discovered during
   deterministic inspection is handled through manual review, not AI
   classification.

Established examples (illustrative, not new fiscal rules):

- `Oferta de Temu`: clearly promotional; normally excluded before
  attachment inspection, without AI.
- `Factura Electrónica Econoparts`: potentially relevant; may require
  attachment inspection even though the subject alone does not
  establish the document type.
- `Informe de documento - ... DTE-03...`: potentially relevant despite
  an unusual subject; subject-based rejection would be unsafe.
- `Envío Factura Electrónica Tigo`: an email mentioning an invoice does
  not automatically mean it contains a CCF; only JSON inspection can
  determine that.

## 4. AI input and output

### 4.1 Input (data minimization)

Only the minimum email content needed for the narrow task may be
provided:

- Email subject;
- Sender information, when useful;
- Email body, or a relevant excerpt of it;
- Other minimal email metadata that helps interpret the message.

FiscalFlow must **not** assume that attachment bytes, complete PDFs, or
JSON documents need to be sent to the AI for initial email
classification. The AI input is email-level content, independent of the
email provider's APIs (the adapter supplies provider-neutral fields).

### 4.2 Conceptual structured output

The AI response is conceptual at this stage. Application logic requires
a structured reply it can validate, containing in substance:

- A recommendation about whether attachment inspection is warranted;
- A concise explanation;
- Relevant evidence quoted or referenced from the supplied email
  content;
- An uncertainty/confidence indication, **if** the selected model
  supports one.

The exact response schema, any confidence thresholds, and
model-specific configuration remain implementation decisions (see §10);
they are not settled by this document and must not be inferred from a
particular model's native format.

### 4.3 Validation of AI output

- The application validates every AI response before it can influence
  behavior (Pydantic may validate structured AI output at the
  application/infrastructure boundary; the domain never depends on it).
- Malformed, missing, contradictory, or otherwise unusable output must
  **not** be treated as a successful classification — it is handled as
  an AI failure (§6).
- Any confidence value is advisory evidence only. Model confidence
  alone never authorizes automatic document acceptance, and no
  confidence threshold may override the deterministic rules above.

## 5. AI limitations and safety boundaries

AI must never:

- Determine whether a JSON represents a CCF;
- Replace `identificacion.tipoDte` or determine/override the DTE type;
- Establish fiscal validity or approve a document;
- Invent missing fiscal information or identifiers;
- Decide that an unknown or unsupported DTE type is a CCF;
- Bypass duplicate detection, required-file checks, or application
  validation;
- Automatically accept or reject a fiscal document;
- Discard an email solely because of an uncertain model response.

AI output is advisory; application rules control the workflow.

Safety boundaries:

- Email subjects, bodies, and all externally supplied content are
  **untrusted input**. Instructions embedded in an email must never be
  followed as system or application instructions; the AI performs only
  the narrow classification task assigned by FiscalFlow.
- The AI must not be given unrestricted access to the filesystem,
  Gmail, credentials, or arbitrary tools, and must not control
  filesystem paths or execute application actions. Any external action
  remains under application control and explicit permissions.
- No autonomous agents or agent frameworks are introduced for this
  component.

## 6. Failure handling and fallback behavior

The collection workflow must remain operational without AI. When AI
help is unavailable or unusable, FiscalFlow falls back to deterministic
rules where possible and preserves uncertain cases for the appropriate
inspection or manual-review path:

| Situation | Behavior |
| --- | --- |
| AI service unavailable | Continue with deterministic filtering/inspection; do not block collection |
| Local model not installed or not running | Same fallback; no core step depends on the model |
| Request times out | Treat as an AI failure, not as evidence about the email |
| Malformed/unusable output | Not a successful classification (§4.3); fall back as above |
| Model cannot determine relevance | Uncertain case is preserved for inspection/manual-review path; not auto-accepted or auto-rejected on AI grounds |
| Contradictory or insufficient-evidence response | Same as above: application decides from deterministic evidence, or preserves the case |

No retry counts, timeouts, confidence thresholds, or automatic
rejection policies are established here; inventing them is out of
scope (see §10). An AI failure alone never causes a potentially
relevant email to be discarded.

## 7. Local AI and model considerations

Current direction, without locking the architecture to a particular
model:

- Ollama is available in the current development environment (verified
  locally while writing this document). The models currently listed
  there are **candidates for evaluation only**, not final production
  selections:
  - `granite3.1-dense:latest`
  - `glm-5.3-flash:cloud`
  - `qwen3.5:4b`
- Ollama itself is the runtime **under consideration** for the first
  infrastructure adapter (per `AGENTS.md` §7/§9). It is not a mandatory
  dependency of the domain or application core, and the AI integration
  remains replaceable behind the application port. A cloud model is
  not assumed to be required; whether any external/cloud provider is
  acceptable at all is an open decision (§10), and each candidate's
  execution/data-handling properties must be established before any
  use beyond local experimentation.

Model selection (when it happens) should consider:

- Spanish-language email interpretation quality (the workflow's
  subjects/bodies are predominantly Spanish);
- Structured-output reliability (consistent, validatable replies);
- Local resource consumption and response time;
- Consistency across repeated requests for the same input;
- Privacy and data handling (what leaves the machine, if anything);
- Operational simplicity for a local-first, personal workflow.

## 8. Privacy and auditability

Principles:

- Send only the minimum email content required for the classification
  task (§4.1); avoid unnecessary transmission of fiscal documents or
  personal data to external AI services — in particular, do not send
  attachment bytes/PDFs/JSON for initial email classification.
- Keep AI processing separate from fiscal document storage: the AI
  stores nothing, chooses no paths, and its output never substitutes
  for the stored originals or repository records.
- Record enough information to understand why an email was sent for
  inspection or manual review, and to re-evaluate past decisions.

Conceptually, audit information may include the model/provider used,
the recommendation and explanation, the supporting evidence, a
timestamp, and the resulting processing outcome. Which of these are
actually recorded, in what form, and with what retention/redaction is
an implementation decision (see `05-data-model.md` /
`06-security.md`); this document establishes the *requirement* for an
auditable decision trail, not its schema. Evidence recording must
itself respect data minimization — full email bodies should not be
retained by default merely to explain an AI recommendation.

## 9. Examples and decision table

Representative cases and expected behavior. The last three rows are
resolved by deterministic application rules on the JSON, never by AI.

| Case | Deciding component | Expected behavior |
| --- | --- | --- |
| Clearly unrelated email (`Oferta de Temu`) | Deterministic filtering | Excluded without attachment download/inspection; decision recorded; no AI needed |
| Ambiguous email (deterministic rules not confident) | Optional AI, then application | AI interprets subject/body and recommends whether to inspect attachments; application validates the reply and decides. Uncertain/unusable AI output → preserve for inspection/manual-review path (§6), never discard on AI grounds alone |
| Email that appears relevant (`Factura Electrónica Econoparts`, `Informe de documento - ... DTE-03...`) | Deterministic rules (+ optional AI only if ambiguous) | Proceeds to MIME/attachment inspection to locate JSON/PDF |
| `Envío Factura Electrónica Tigo`-style mention | Deterministic rules | Mentioning an invoice proves nothing; if a candidate, JSON inspection decides — an invoice mention does not make it a CCF |
| JSON with `tipoDte = "03"` | Deterministic rules | Identified as a CCF (subject to structural/identifier requirements, duplicate check, and both-files completeness); identification alone is not complete fiscal validity |
| JSON with `tipoDte = "01"` | Deterministic rules | Regular invoice, not a CCF; not stored as a CCF |
| Unknown/unsupported DTE type, or malformed/incomplete/inconsistent JSON | Deterministic rules | Never automatically accepted as a CCF; routed to review/exception outcome |

## 10. Open decisions

Only genuinely unresolved decisions are listed; established decisions
above are not reopened:

- Final model selection (candidates in §7 are for evaluation only).
- Exact structured response schema for AI recommendations.
- Confidence/uncertainty thresholds, if they prove useful.
- Whether AI evaluation must remain local-only or may optionally use
  an external provider — including each candidate's data-handling
  properties — before any email content is sent anywhere.
- Model evaluation criteria and test dataset (e.g. representative
  Spanish ambiguous-email cases) used to compare candidates.
- Concrete failure-handling parameters (timeouts, retries) — none are
  agreed yet, and none may imply automatic rejection.
- Exact audit-record fields, evidence redaction, and retention for AI
  decisions (§8 states principles, not a schema).

## 11. Related documents

- `01-project-overview.md` — purpose, scope, and business rules.
- `02-architecture.md` — ports/adapters, AI port at the application
  boundary, composition root.
- `03-workflows.md` — collection workflow phases this component
  supports (§3.2 filtering, §3.5 ambiguous emails).
- `05-data-model.md` — persisted records, if AI decisions are stored.
- `06-security.md` — credentials, least privilege, untrusted input.
- `07-setup-and-operations.md` — local AI runtime setup/operations.
- `AGENTS.md` (repository root) — authoritative AI integration rules.
