"""Application use case for processing one structured candidate."""

from dataclasses import replace
from datetime import UTC, datetime

from fiscalflow.application.models import (
    CandidateOutcome,
    CandidateProcessingInput,
    CandidateProcessingResult,
    FileType,
    ProcessingEventRecord,
    StoredFileRef,
    StoredFiscalDocument,
)
from fiscalflow.application.ports import (
    DocumentRepositoryPort,
    EmailProviderError,
    EmailProviderPort,
    FileStoragePort,
    RepositoryError,
    StorageConflictError,
    StorageError,
)
from fiscalflow.domain.fiscal_document import (
    DteType,
    FiscalIdentifiers,
    IdentificationOutcome,
    classify_dte,
)

__all__ = ["ProcessCandidateFiscalDocument"]


class ProcessCandidateFiscalDocument:
    """Process one already-structured fiscal-document candidate.

    Coordinates deterministic domain classification, fiscal identifier
    validation, duplicate detection, conditional PDF retrieval,
    original-file storage, and repository recording. It performs no
    JSON parsing, email retrieval/filtering, persistence, or AI work.
    """

    def __init__(
        self,
        *,
        email_provider: EmailProviderPort,
        document_repository: DocumentRepositoryPort,
        file_storage: FileStoragePort,
    ) -> None:
        self._email_provider = email_provider
        self._document_repository = document_repository
        self._file_storage = file_storage

    def execute(self, candidate: CandidateProcessingInput) -> CandidateProcessingResult:
        """Process one candidate and return its descriptive outcome."""
        if not candidate.original_json_bytes:
            return self._finish(
                candidate,
                CandidateOutcome.REVIEW_REQUIRED,
                document=None,
                refs=(),
                detail="empty original JSON bytes",
            )

        classification = classify_dte(candidate.fiscal_info.raw_tipo_dte)
        if classification.outcome is IdentificationOutcome.NOT_CCF:
            return self._finish(
                candidate,
                CandidateOutcome.NOT_CCF,
                document=None,
                refs=(),
                detail="regular invoice (tipoDte 01)",
            )
        if classification.outcome is IdentificationOutcome.REVIEW_REQUIRED:
            return self._finish(
                candidate,
                CandidateOutcome.REVIEW_REQUIRED,
                document=None,
                refs=(),
                detail="unknown or missing DTE type",
            )

        # CCF identified: fec_emi and identifiers gate everything else.
        if candidate.fiscal_info.fec_emi is None:
            return self._finish(
                candidate,
                CandidateOutcome.REVIEW_REQUIRED,
                document=None,
                refs=(),
                detail="missing fec_emi",
            )
        try:
            identifiers = FiscalIdentifiers(
                codigo_generacion=candidate.fiscal_info.codigo_generacion or "",
                numero_control=candidate.fiscal_info.numero_control,
            )
        except ValueError:
            return self._finish(
                candidate,
                CandidateOutcome.REVIEW_REQUIRED,
                document=None,
                refs=(),
                detail="missing codigo_generacion",
            )
        codigo = identifiers.codigo_generacion

        try:
            existing = self._document_repository.find_by_codigo_generacion(codigo)
        except RepositoryError:
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=None,
                refs=(),
                detail="repository lookup failed",
            )

        if existing is None:
            return self._process_new_document(
                candidate, classification.dte_type, identifiers
            )
        return self._process_existing_document(
            candidate, existing, classification.dte_type, identifiers
        )

    def _process_new_document(
        self, candidate, dte_type: DteType, identifiers: FiscalIdentifiers
    ) -> CandidateProcessingResult:
        codigo = identifiers.codigo_generacion
        refs: list[StoredFileRef] = []

        json_ref = self._store_missing(
            codigo, FileType.JSON, candidate.original_json_bytes
        )
        if json_ref is None:
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=None,
                refs=(),
                detail="JSON storage failed",
            )
        refs.append(json_ref)

        failed = False
        failure_detail: str | None = None
        if candidate.pdf_attachment is not None:
            pdf_ref = self._obtain_pdf(candidate, codigo)
            if pdf_ref is None:
                failed = True
                failure_detail = "PDF retrieval or storage failed"
            else:
                refs.append(pdf_ref)

        record = StoredFiscalDocument(
            codigo_generacion=codigo,
            numero_control=identifiers.numero_control,
            dte_type=dte_type,
            fec_emi=candidate.fiscal_info.fec_emi,
            tipo_contingencia=candidate.fiscal_info.tipo_contingencia,
            motivo_contin=candidate.fiscal_info.motivo_contin,
            file_refs=tuple(refs),
        )
        saved = self._try_save(record)
        if saved is None:
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=None,
                refs=tuple(refs),
                detail=failure_detail or "document save failed",
            )
        if not self._try_associate(candidate, saved):
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=saved,
                refs=saved.file_refs,
                detail=failure_detail or "source-email association failed",
            )
        if failed:
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=saved,
                refs=saved.file_refs,
                detail=failure_detail,
            )
        outcome = (
            CandidateOutcome.CCF_IDENTIFIED_STORED
            if {ref.file_type for ref in saved.file_refs}
            == {FileType.PDF, FileType.JSON}
            else CandidateOutcome.CCF_IDENTIFIED_INCOMPLETE
        )
        return self._finish(candidate, outcome, document=saved, refs=saved.file_refs)

    def _process_existing_document(
        self,
        candidate: CandidateProcessingInput,
        existing: StoredFiscalDocument,
        dte_type: DteType,
        identifiers: FiscalIdentifiers,
    ) -> CandidateProcessingResult:
        codigo = identifiers.codigo_generacion
        conflicting = (
            existing.dte_type is not dte_type
            or (
                existing.numero_control is not None
                and identifiers.numero_control is not None
                and existing.numero_control != identifiers.numero_control
            )
            or existing.fec_emi != candidate.fiscal_info.fec_emi
        )
        if conflicting:
            return self._finish(
                candidate,
                CandidateOutcome.REVIEW_REQUIRED,
                document=existing,
                refs=existing.file_refs,
                detail="conflicting identifiers or fiscal fields",
            )

        refs_by_type = {ref.file_type: ref for ref in existing.file_refs}
        if set(refs_by_type) == {FileType.PDF, FileType.JSON}:
            if not self._try_associate(candidate, existing):
                return self._finish(
                    candidate,
                    CandidateOutcome.FAILED_RETRYABLE,
                    document=existing,
                    refs=existing.file_refs,
                    detail="source-email association failed",
                )
            return self._finish(
                candidate,
                CandidateOutcome.DUPLICATE_COMPLETE_ASSOCIATED,
                document=existing,
                refs=existing.file_refs,
            )

        failed = False
        failure_detail: str | None = None
        if FileType.JSON not in refs_by_type:
            json_ref = self._store_missing(
                codigo, FileType.JSON, candidate.original_json_bytes
            )
            if json_ref is None:
                failed = True
                failure_detail = "JSON storage failed"
            else:
                refs_by_type[FileType.JSON] = json_ref

        if not failed and FileType.PDF not in refs_by_type:
            if candidate.pdf_attachment is not None:
                pdf_ref = self._obtain_pdf(candidate, codigo)
                if pdf_ref is None:
                    failed = True
                    failure_detail = "PDF retrieval or storage failed"
                else:
                    refs_by_type[FileType.PDF] = pdf_ref

        updated = replace(
            existing,
            numero_control=existing.numero_control or identifiers.numero_control,
            file_refs=tuple(refs_by_type.values()),
        )
        saved = self._try_save(updated)
        if saved is None:
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=existing,
                refs=tuple(refs_by_type.values()),
                detail=failure_detail or "document save failed",
            )
        if not self._try_associate(candidate, saved):
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=saved,
                refs=saved.file_refs,
                detail=failure_detail or "source-email association failed",
            )
        if failed:
            return self._finish(
                candidate,
                CandidateOutcome.FAILED_RETRYABLE,
                document=saved,
                refs=saved.file_refs,
                detail=failure_detail,
            )
        outcome = (
            CandidateOutcome.CCF_IDENTIFIED_STORED
            if {ref.file_type for ref in saved.file_refs}
            == {FileType.PDF, FileType.JSON}
            else CandidateOutcome.CCF_IDENTIFIED_INCOMPLETE
        )
        return self._finish(candidate, outcome, document=saved, refs=saved.file_refs)

    def _store_missing(
        self, document_identifier: str, file_type: FileType, content: bytes
    ) -> StoredFileRef | None:
        """Reuse an already-stored file or store it exactly once.

        Any storage failure (conflict or generic, either of which may
        have partially/fully written) is reconciled through
        `find_stored_file` before deciding; a trustworthy recovered
        reference is reused and nothing is overwritten. Returns `None`
        when no trustworthy reference can be established.
        """
        recovered = self._find_stored(document_identifier, file_type)
        if recovered is not None:
            return recovered
        try:
            return self._file_storage.store_original(
                document_identifier, file_type, content
            )
        except StorageConflictError:
            return self._find_stored(document_identifier, file_type)
        except StorageError:
            return self._find_stored(document_identifier, file_type)

    def _find_stored(
        self, document_identifier: str, file_type: FileType
    ) -> StoredFileRef | None:
        try:
            return self._file_storage.find_stored_file(document_identifier, file_type)
        except StorageError:
            return None

    def _obtain_pdf(
        self, candidate: CandidateProcessingInput, document_identifier: str
    ) -> StoredFileRef | None:
        """Reuse an already-stored PDF if present, else fetch and store it."""
        existing_ref = self._find_stored(document_identifier, FileType.PDF)
        if existing_ref is not None:
            return existing_ref
        pdf_bytes = self._fetch_pdf(candidate)
        if pdf_bytes is None:
            return None
        return self._store_missing(document_identifier, FileType.PDF, pdf_bytes)

    def _fetch_pdf(self, candidate: CandidateProcessingInput) -> bytes | None:
        """Return fetched PDF bytes, or None on any retrieval failure."""
        if candidate.pdf_attachment is None:
            return None
        try:
            content = self._email_provider.fetch_attachment(candidate.pdf_attachment)
        except EmailProviderError:
            return None
        return content or None

    def _try_save(
        self,
        record: StoredFiscalDocument,
    ) -> StoredFiscalDocument | None:
        try:
            return self._document_repository.save_stored_document(record)
        except RepositoryError:
            return None

    def _try_associate(
        self, candidate: CandidateProcessingInput, document: StoredFiscalDocument
    ) -> bool:
        try:
            self._document_repository.associate_source_email(
                candidate.source.provider,
                candidate.source.provider_message_id,
                document,
            )
        except RepositoryError:
            return False
        return True

    def _finish(
        self,
        candidate: CandidateProcessingInput,
        outcome: CandidateOutcome,
        *,
        document: StoredFiscalDocument | None,
        refs: tuple[StoredFileRef, ...],
        detail: str | None = None,
    ) -> CandidateProcessingResult:
        event_failed = False
        event = ProcessingEventRecord(
            occurred_at=datetime.now(UTC),
            event_type="candidate_processed",
            outcome=outcome.value,
            provider_message_id=candidate.source.provider_message_id,
            codigo_generacion=(
                document.codigo_generacion
                if document is not None
                else _cleaned(candidate.fiscal_info.codigo_generacion)
            ),
            detail=detail,
        )
        try:
            self._document_repository.record_processing_event(event)
        except RepositoryError:
            event_failed = True
        return CandidateProcessingResult(
            outcome=outcome,
            document_ref=document.codigo_generacion if document is not None else None,
            stored_file_refs=refs,
            detail=detail,
            event_recording_failed=event_failed,
        )


def _cleaned(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None
