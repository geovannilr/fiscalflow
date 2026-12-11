"""Unit tests for ProcessCandidateFiscalDocument using in-file fakes."""

import ast
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

import fiscalflow
from fiscalflow.application.models import (
    AttachmentRef,
    CandidateOutcome,
    CandidateProcessingInput,
    FileType,
    SourceEmailContext,
    StoredFileRef,
    StoredFiscalDocument,
    StructuredFiscalInfo,
)
from fiscalflow.application.ports import (
    EmailProviderError,
    RepositoryError,
    StorageConflictError,
    StorageError,
)
from fiscalflow.application.process_candidate import ProcessCandidateFiscalDocument
from fiscalflow.domain.fiscal_document import DteType

CODE = "SYNTHETIC-CODE"
NUM = "SYNTHETIC-NUM"
JSON_BYTES = b'{"synthetic":true}'
PDF_BYTES = b"%PDF-synthetic"
FEC = date(2026, 1, 15)
RECEIVED = datetime(2026, 1, 16, 10, 30, tzinfo=UTC)


class FakeEmailProvider:
    def __init__(self):
        self.attachments = {}
        self.failing_ids = set()
        self.empty_ids = set()
        self.fetch_calls = []

    def fetch_attachment(self, attachment):
        self.fetch_calls.append(attachment.attachment_id)
        if attachment.attachment_id in self.failing_ids:
            raise EmailProviderError("synthetic provider failure")
        if attachment.attachment_id in self.empty_ids:
            return b""
        return self.attachments[attachment.attachment_id]


class FakeDocumentRepository:
    def __init__(self):
        self.documents = {}
        self.associations = []
        self.events = []
        self.find_calls = []
        self.save_calls = []
        self.associate_calls = []
        self.fail_find = False
        self.fail_save_once = False
        self.fail_associate_once = False
        self.fail_record_event = False

    def find_by_codigo_generacion(self, codigo_generacion):
        self.find_calls.append(codigo_generacion)
        if self.fail_find:
            raise RepositoryError("synthetic lookup failure")
        return self.documents.get(codigo_generacion)

    def save_stored_document(self, record):
        self.save_calls.append(record.codigo_generacion)
        if self.fail_save_once:
            self.fail_save_once = False
            raise RepositoryError("synthetic save failure")
        stored = replace(
            record,
            internal_ref=record.internal_ref or f"internal-{record.codigo_generacion}",
        )
        self.documents[stored.codigo_generacion] = stored
        return stored

    def associate_source_email(self, provider, provider_message_id, document):
        self.associate_calls.append(
            (provider, provider_message_id, document.codigo_generacion)
        )
        if self.fail_associate_once:
            self.fail_associate_once = False
            raise RepositoryError("synthetic association failure")
        entry = (provider, provider_message_id, document.codigo_generacion)
        if entry not in self.associations:
            self.associations.append(entry)

    def record_processing_event(self, event):
        if self.fail_record_event:
            raise RepositoryError("synthetic event failure")
        self.events.append(event)


class FakeFileStorage:
    def __init__(self):
        self.files = {}
        self.store_calls = []
        self.find_calls = []
        self.fail_next_store = None
        self.unidentifiable_keys = set()
        self.hide_on_first_find = set()

    def seed(self, ref, content):
        self.files[(ref.document_identifier, ref.file_type)] = (ref, content)

    def find_stored_file(self, document_identifier, file_type):
        self.find_calls.append((document_identifier, file_type))
        key = (document_identifier, file_type)
        if key in self.hide_on_first_find:
            self.hide_on_first_find.discard(key)
            return None
        if key in self.unidentifiable_keys:
            return None
        entry = self.files.get(key)
        return entry[0] if entry is not None else None

    def store_original(self, document_identifier, file_type, content):
        self.store_calls.append((document_identifier, file_type))
        key = (document_identifier, file_type)
        ref = StoredFileRef(
            document_identifier,
            file_type,
            f"fake://{document_identifier}/{file_type.value}",
        )
        if key in self.files:
            raise StorageConflictError("already stored")
        mode, self.fail_next_store = self.fail_next_store, None
        if mode == "error_no_write":
            raise StorageError("synthetic storage failure (no write)")
        self.files[key] = (ref, content)
        if mode == "error_after_write":
            raise StorageError("synthetic storage failure (after write)")
        return ref


def make_source(message_id="msg-1"):
    return SourceEmailContext("prov-synthetic", message_id, RECEIVED)


def make_info(tipo="03", codigo=CODE, numero=NUM, fec=FEC):
    return StructuredFiscalInfo(
        raw_tipo_dte=tipo,
        codigo_generacion=codigo,
        numero_control=numero,
        fec_emi=fec,
        tipo_contingencia=None,
        motivo_contin=None,
    )


def pdf_ref(message_id="msg-1", attachment_id="pdf-1"):
    return AttachmentRef(message_id, attachment_id, "application/pdf", "document.pdf")


def make_input(
    *,
    tipo="03",
    codigo=CODE,
    numero=NUM,
    fec=FEC,
    json_bytes=JSON_BYTES,
    with_pdf=True,
    message_id="msg-1",
):
    return CandidateProcessingInput(
        source=make_source(message_id),
        fiscal_info=make_info(tipo, codigo, numero, fec),
        original_json_bytes=json_bytes,
        pdf_attachment=pdf_ref(message_id) if with_pdf else None,
    )


def make_uc(email=None, repo=None, storage=None):
    email = email or FakeEmailProvider()
    repo = repo or FakeDocumentRepository()
    storage = storage or FakeFileStorage()
    uc = ProcessCandidateFiscalDocument(
        email_provider=email, document_repository=repo, file_storage=storage
    )
    return uc, email, repo, storage


def stored_ref(file_type, identifier=CODE):
    return StoredFileRef(
        identifier, file_type, f"fake://{identifier}/{file_type.value}"
    )


def seed_document(
    repo, storage, *, with_json=True, with_pdf=True, internal_ref="internal-seed"
):
    refs = []
    if with_json:
        refs.append(stored_ref(FileType.JSON))
        storage.seed(refs[-1], JSON_BYTES)
    if with_pdf:
        refs.append(stored_ref(FileType.PDF))
        storage.seed(refs[-1], PDF_BYTES)
    doc = StoredFiscalDocument(
        codigo_generacion=CODE,
        numero_control=NUM,
        dte_type=DteType.CCF,
        fec_emi=FEC,
        file_refs=tuple(refs),
        internal_ref=internal_ref,
    )
    repo.documents[CODE] = doc
    return doc


def test_ac001_new_ccf_stores_both_and_persists():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert result.document_ref == CODE
    assert result.document_ref != "internal-SYNTHETIC-CODE"
    assert {r.file_type for r in result.stored_file_refs} == {
        FileType.JSON,
        FileType.PDF,
    }
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES
    assert storage.files[(CODE, FileType.PDF)][1] == PDF_BYTES
    assert repo.documents[CODE].internal_ref == f"internal-{CODE}"
    assert repo.associations == [("prov-synthetic", "msg-1", CODE)]
    assert len(repo.events) == 1 and repo.events[0].outcome == "ccf_identified_stored"
    assert result.event_recording_failed is False


def test_ac002_regular_invoice_not_ccf():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES

    result = uc.execute(make_input(tipo="01"))

    assert result.outcome is CandidateOutcome.NOT_CCF
    assert result.document_ref is None
    assert email.fetch_calls == [] and storage.store_calls == []
    assert (
        repo.save_calls == []
        and repo.associate_calls == []
        and CODE not in repo.documents
    )


@pytest.mark.parametrize("tipo", ["07", "", None, "UNKNOWN"])
def test_ac003_unknown_dte_review(tipo):
    uc, email, repo, storage = make_uc()

    result = uc.execute(make_input(tipo=tipo))

    assert result.outcome is CandidateOutcome.REVIEW_REQUIRED
    assert result.document_ref is None
    assert storage.store_calls == [] and repo.save_calls == []


def test_ac003_ccf_missing_fec_emi_review():
    uc, email, repo, storage = make_uc()

    result = uc.execute(make_input(fec=None))

    assert result.outcome is CandidateOutcome.REVIEW_REQUIRED
    assert repo.find_calls == [] and storage.store_calls == []


@pytest.mark.parametrize("codigo", ["", "   ", None])
def test_ac004_missing_codigo_generacion_review(codigo):
    uc, email, repo, storage = make_uc()

    result = uc.execute(make_input(codigo=codigo))

    assert result.outcome is CandidateOutcome.REVIEW_REQUIRED
    assert storage.store_calls == [] and repo.save_calls == []


def test_ac005_existing_complete_duplicate_associates_only():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    seed_document(repo, storage)

    result = uc.execute(make_input(message_id="msg-2"))

    assert result.outcome is CandidateOutcome.DUPLICATE_COMPLETE_ASSOCIATED
    assert result.document_ref == CODE and result.document_ref != "internal-seed"
    assert email.fetch_calls == [] and storage.store_calls == []
    assert repo.associations == [("prov-synthetic", "msg-2", CODE)]


def test_ac006_existing_json_only_completes_with_pdf_only():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    seed_document(repo, storage, with_pdf=False)

    result = uc.execute(make_input(message_id="msg-2"))

    assert result.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert email.fetch_calls == ["pdf-1"]
    assert [(i, t) for i, t in storage.store_calls] == [(CODE, FileType.PDF)]
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES


def test_ac007_existing_pdf_only_completes_with_json_only():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = b"REPLACEMENT-MUST-NOT-BE-STORED"
    seed_document(repo, storage, with_json=False)

    result = uc.execute(make_input(message_id="msg-2"))

    assert result.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert email.fetch_calls == []
    assert [(i, t) for i, t in storage.store_calls] == [(CODE, FileType.JSON)]
    assert storage.files[(CODE, FileType.PDF)][1] == PDF_BYTES


def test_ac008_new_ccf_without_pdf_reference_incomplete():
    uc, email, repo, storage = make_uc()

    result = uc.execute(make_input(with_pdf=False))

    assert result.outcome is CandidateOutcome.CCF_IDENTIFIED_INCOMPLETE
    assert result.document_ref == CODE
    assert CODE in repo.documents
    assert [r.file_type for r in repo.documents[CODE].file_refs] == [FileType.JSON]
    assert repo.associations == [("prov-synthetic", "msg-1", CODE)]


@pytest.mark.parametrize("mode", ["raise", "empty"])
def test_ac009_new_ccf_pdf_fetch_failure_then_retry(mode):
    uc, email, repo, storage = make_uc()
    if mode == "raise":
        email.failing_ids.add("pdf-1")
    else:
        email.empty_ids.add("pdf-1")

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref == CODE
    assert [r.file_type for r in result.stored_file_refs] == [FileType.JSON]
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES
    assert (CODE, FileType.PDF) not in storage.files
    assert repo.documents[CODE].internal_ref is not None

    email.failing_ids.clear()
    email.empty_ids.clear()
    email.attachments["pdf-1"] = PDF_BYTES
    retry = uc.execute(make_input(message_id="msg-2"))

    assert retry.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES
    assert storage.files[(CODE, FileType.PDF)][1] == PDF_BYTES


def test_ac010a_storage_error_after_write_reconciles():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    storage.fail_next_store = "error_after_write"

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    json_stores = [c for c in storage.store_calls if c == (CODE, FileType.JSON)]
    assert len(json_stores) == 1
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES


def test_ac010b_storage_error_without_write_then_retry():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    storage.fail_next_store = "error_no_write"

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert (CODE, FileType.JSON) not in storage.files
    assert CODE not in repo.documents

    retry = uc.execute(make_input())
    assert retry.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED


def test_ac010c_conflict_reused_and_unidentifiable_not_reused():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    orphan = stored_ref(FileType.JSON)
    storage.seed(orphan, JSON_BYTES)
    storage.hide_on_first_find.add((CODE, FileType.JSON))

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    # Exactly one store attempt, which conflicted and was reconciled by
    # reusing the recovered reference (no duplicate write).
    assert [c for c in storage.store_calls if c == (CODE, FileType.JSON)] == [
        (CODE, FileType.JSON)
    ]

    uc2, email2, repo2, storage2 = make_uc()
    email2.attachments["pdf-1"] = PDF_BYTES
    poisoned = stored_ref(FileType.JSON)
    storage2.seed(poisoned, b"UNTRUSTED-BYTES")
    storage2.unidentifiable_keys.add((CODE, FileType.JSON))

    result2 = uc2.execute(make_input())

    assert result2.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result2.document_ref is None
    assert storage2.files[(CODE, FileType.JSON)][1] == b"UNTRUSTED-BYTES"
    assert CODE not in repo2.documents


def test_ac011_save_failure_after_storage_then_retry_reuses_files():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    repo.fail_save_once = True

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref is None
    assert {r.file_type for r in result.stored_file_refs} == {
        FileType.JSON,
        FileType.PDF,
    }
    assert CODE not in repo.documents

    retry = uc.execute(make_input())

    assert retry.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert retry.document_ref == CODE
    assert len(storage.store_calls) == 2
    assert email.fetch_calls == ["pdf-1"]


def test_ac011_association_failure_after_save_then_retry_associates_only():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    repo.fail_associate_once = True

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref == CODE
    assert CODE in repo.documents and repo.associations == []

    fetches_before = list(email.fetch_calls)
    stores_before = list(storage.store_calls)
    retry = uc.execute(make_input(message_id="msg-2"))

    assert retry.outcome is CandidateOutcome.DUPLICATE_COMPLETE_ASSOCIATED
    assert email.fetch_calls == fetches_before
    assert storage.store_calls == stores_before
    assert repo.associations == [("prov-synthetic", "msg-2", CODE)]


def test_ac011_lookup_failure_aborts_dependent_operations():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    repo.fail_find = True

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref is None
    assert email.fetch_calls == [] and storage.store_calls == []
    assert repo.save_calls == [] and repo.associate_calls == []


@pytest.mark.parametrize(
    "override",
    [
        {"numero": "OTHER-NUM"},
        {"fec": date(2026, 2, 20)},
    ],
)
def test_ac012_conflicting_identifiers_review_no_side_effects(override):
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    existing = seed_document(repo, storage, with_pdf=False)

    result = uc.execute(make_input(message_id="msg-2", **override))

    assert result.outcome is CandidateOutcome.REVIEW_REQUIRED
    assert result.document_ref == CODE
    assert result.document_ref != "internal-seed"
    assert result.stored_file_refs == existing.file_refs
    assert email.fetch_calls == [] and storage.store_calls == []
    assert repo.save_calls == [] and repo.associate_calls == []
    assert repo.documents[CODE].numero_control == NUM


def test_ac013_empty_json_bytes_review():
    uc, email, repo, storage = make_uc()

    result = uc.execute(make_input(json_bytes=b""))

    assert result.outcome is CandidateOutcome.REVIEW_REQUIRED
    assert storage.store_calls == [] and repo.save_calls == []


def test_ac013_empty_bytes_with_regular_invoice_is_review_not_not_ccf():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES

    result = uc.execute(make_input(tipo="01", json_bytes=b""))

    assert result.outcome is CandidateOutcome.REVIEW_REQUIRED
    assert email.fetch_calls == [] and storage.store_calls == []
    assert repo.save_calls == [] and repo.associate_calls == []


def test_ac010_existing_pdf_only_json_storage_failure_then_retry():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = b"REPLACEMENT-MUST-NOT-BE-STORED"
    existing = seed_document(repo, storage, with_json=False)
    storage.fail_next_store = "error_no_write"

    result = uc.execute(make_input(message_id="msg-2"))

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref == CODE
    assert result.stored_file_refs == existing.file_refs
    assert email.fetch_calls == []
    assert storage.files[(CODE, FileType.PDF)][1] == PDF_BYTES
    assert repo.documents[CODE].file_refs == existing.file_refs
    stores_before_retry = list(storage.store_calls)

    retry = uc.execute(make_input(message_id="msg-2"))

    assert retry.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert storage.store_calls[len(stores_before_retry) :] == [(CODE, FileType.JSON)]
    assert email.fetch_calls == []
    assert storage.files[(CODE, FileType.PDF)][1] == PDF_BYTES
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES


def test_ac011_existing_incomplete_association_failure_then_retry():
    uc, email, repo, storage = make_uc()
    existing = seed_document(repo, storage, with_pdf=False)
    repo.fail_associate_once = True

    result = uc.execute(make_input(message_id="msg-2", with_pdf=False))

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref == CODE
    assert result.stored_file_refs == existing.file_refs
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES
    assert repo.documents[CODE].file_refs == existing.file_refs
    assert repo.associations == []
    fetches_before_retry = list(email.fetch_calls)
    stores_before_retry = list(storage.store_calls)

    retry = uc.execute(make_input(message_id="msg-2", with_pdf=False))

    assert retry.outcome is CandidateOutcome.CCF_IDENTIFIED_INCOMPLETE
    assert email.fetch_calls == fetches_before_retry
    assert storage.store_calls == stores_before_retry
    assert repo.associations == [("prov-synthetic", "msg-2", CODE)]


def test_ac014_event_failure_does_not_change_outcome():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    repo.fail_record_event = True

    result = uc.execute(make_input())

    assert result.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert result.event_recording_failed is True


def test_ac014_domain_and_application_imports_are_stdlib_only():
    root = Path(fiscalflow.__path__[0])
    allowed_roots = set(__import__("sys").stdlib_module_names) | {"fiscalflow"}
    checked = 0
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            module = None
            if isinstance(node, ast.Import):
                module = node.names[0].name
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                module = node.module
            if module is not None:
                checked += 1
                assert module.split(".")[0] in allowed_roots, f"{path}: {module}"
    assert checked > 0


@pytest.mark.parametrize("mode", ["raise", "empty"])
def test_ac016_existing_incomplete_pdf_fetch_failure_then_retry(mode):
    uc, email, repo, storage = make_uc()
    seed_document(repo, storage, with_pdf=False)
    if mode == "raise":
        email.failing_ids.add("pdf-1")
    else:
        email.empty_ids.add("pdf-1")

    result = uc.execute(make_input(message_id="msg-2"))

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref == CODE
    assert [r.file_type for r in result.stored_file_refs] == [FileType.JSON]
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES
    assert [r.file_type for r in repo.documents[CODE].file_refs] == [FileType.JSON]
    assert ("prov-synthetic", "msg-2", CODE) in repo.associations

    email.failing_ids.clear()
    email.empty_ids.clear()
    email.attachments["pdf-1"] = PDF_BYTES
    retry = uc.execute(make_input(message_id="msg-3"))

    assert retry.outcome is CandidateOutcome.CCF_IDENTIFIED_STORED
    assert storage.files[(CODE, FileType.JSON)][1] == JSON_BYTES
    assert storage.files[(CODE, FileType.PDF)][1] == PDF_BYTES


def test_ac017_complete_duplicate_association_failure_then_retry():
    uc, email, repo, storage = make_uc()
    email.attachments["pdf-1"] = PDF_BYTES
    seed_document(repo, storage)
    repo.fail_associate_once = True

    result = uc.execute(make_input(message_id="msg-2"))

    assert result.outcome is CandidateOutcome.FAILED_RETRYABLE
    assert result.document_ref == CODE
    assert email.fetch_calls == [] and storage.store_calls == []
    assert repo.associations == []

    retry = uc.execute(make_input(message_id="msg-2"))

    assert retry.outcome is CandidateOutcome.DUPLICATE_COMPLETE_ASSOCIATED
    assert email.fetch_calls == [] and storage.store_calls == []
    assert repo.associations == [("prov-synthetic", "msg-2", CODE)]
    assert len(repo.documents) == 1
