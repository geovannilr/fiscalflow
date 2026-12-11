"""Application ports and their minimal exception taxonomy.

Ports are synchronous Protocols owned by the application layer.
Infrastructure adapters implement them in later phases; no adapter,
parser, AI, or draft-creation port belongs to this unit.
"""

from typing import Protocol

from fiscalflow.application.models import (
    AttachmentRef,
    FileType,
    ProcessingEventRecord,
    StoredFileRef,
    StoredFiscalDocument,
)


class EmailProviderError(Exception):
    """An email-provider operation could not be completed."""


class RepositoryError(Exception):
    """A repository operation could not be completed."""


class StorageError(Exception):
    """A file-storage operation could not be completed."""


class StorageConflictError(StorageError):
    """The requested original file already exists in storage."""


class EmailProviderPort(Protocol):
    """Minimal email access needed to retrieve a candidate PDF."""

    def fetch_attachment(self, attachment: AttachmentRef) -> bytes:
        """Return the attachment's bytes; success means non-empty bytes.

        Raises:
            EmailProviderError: If the attachment cannot be retrieved.
        """
        ...


class DocumentRepositoryPort(Protocol):
    """Persistence queries and records for fiscal documents."""

    def find_by_codigo_generacion(
        self, codigo_generacion: str
    ) -> StoredFiscalDocument | None:
        """Return the persisted document for an identifier, if any."""
        ...

    def save_stored_document(
        self, record: StoredFiscalDocument
    ) -> StoredFiscalDocument:
        """Create or update a document and return its persisted projection."""
        ...

    def associate_source_email(
        self, provider: str, provider_message_id: str, document: StoredFiscalDocument
    ) -> None:
        """Idempotently associate a source email with a document."""
        ...

    def record_processing_event(self, event: ProcessingEventRecord) -> None:
        """Record one best-effort processing event."""
        ...


class FileStoragePort(Protocol):
    """Storage of FiscalFlow-managed original files."""

    def find_stored_file(
        self, document_identifier: str, file_type: FileType
    ) -> StoredFileRef | None:
        """Return the managed original's reference, if reliably identified."""
        ...

    def store_original(
        self, document_identifier: str, file_type: FileType, content: bytes
    ) -> StoredFileRef:
        """Store one original file without overwriting an existing one."""
        ...
