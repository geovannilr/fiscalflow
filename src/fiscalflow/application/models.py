"""Application-layer models for candidate fiscal-document processing."""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum

from fiscalflow.domain.fiscal_document import DteType, IdentificationOutcome


class FileType(StrEnum):
    """Kind of an original fiscal-document file."""

    PDF = "pdf"
    JSON = "json"


class CandidateOutcome(StrEnum):
    """Descriptive outcome of processing one fiscal-document candidate.

    These are application results, not persisted state names.
    """

    NOT_CCF = "not_ccf"
    REVIEW_REQUIRED = "review_required"
    CCF_IDENTIFIED_STORED = "ccf_identified_stored"
    CCF_IDENTIFIED_INCOMPLETE = "ccf_identified_incomplete"
    DUPLICATE_COMPLETE_ASSOCIATED = "duplicate_complete_associated"
    FAILED_RETRYABLE = "failed_retryable"


@dataclass(frozen=True)
class SourceEmailContext:
    """Provider-neutral context of the email that delivered a candidate."""

    provider: str
    provider_message_id: str
    received_at: datetime


@dataclass(frozen=True)
class StructuredFiscalInfo:
    """Structured fiscal fields extracted from a candidate JSON.

    Produced by the future parser component (deferred); the fields
    describe the same original JSON bytes passed separately in
    `CandidateProcessingInput`.
    """

    raw_tipo_dte: str | None
    codigo_generacion: str | None
    numero_control: str | None
    fec_emi: date | None
    tipo_contingencia: str | None
    motivo_contin: str | None


@dataclass(frozen=True)
class AttachmentRef:
    """Provider-neutral reference to one email attachment."""

    provider_message_id: str
    attachment_id: str
    declared_content_type: str | None
    filename: str | None


@dataclass(frozen=True)
class CandidateProcessingInput:
    """Everything needed to process one structured fiscal candidate."""

    source: SourceEmailContext
    fiscal_info: StructuredFiscalInfo
    original_json_bytes: bytes
    pdf_attachment: AttachmentRef | None


@dataclass(frozen=True)
class StoredFileRef:
    """Reference to one FiscalFlow-managed stored original file."""

    document_identifier: str
    file_type: FileType
    storage_ref: str


@dataclass(frozen=True)
class StoredFiscalDocument:
    """Repository projection of a persisted fiscal document."""

    codigo_generacion: str
    dte_type: DteType
    fec_emi: date
    numero_control: str | None = None
    tipo_contingencia: str | None = None
    motivo_contin: str | None = None
    file_refs: tuple[StoredFileRef, ...] = field(default_factory=tuple)
    internal_ref: str | None = None


# Re-exported for callers that need the classification outcome type
# alongside the application result model.
__all__ = [
    "AttachmentRef",
    "CandidateOutcome",
    "CandidateProcessingInput",
    "CandidateProcessingResult",
    "FileType",
    "IdentificationOutcome",
    "ProcessingEventRecord",
    "SourceEmailContext",
    "StoredFileRef",
    "StoredFiscalDocument",
    "StructuredFiscalInfo",
]


@dataclass(frozen=True)
class ProcessingEventRecord:
    """Best-effort secondary audit record for one candidate outcome."""

    occurred_at: datetime
    event_type: str
    outcome: str
    provider_message_id: str
    codigo_generacion: str | None = None
    detail: str | None = None


@dataclass(frozen=True)
class CandidateProcessingResult:
    """Result of processing one fiscal-document candidate."""

    outcome: CandidateOutcome
    document_ref: str | None
    stored_file_refs: tuple[StoredFileRef, ...] = ()
    detail: str | None = None
    event_recording_failed: bool = False
