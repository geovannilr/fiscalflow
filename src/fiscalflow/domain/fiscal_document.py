"""Deterministic fiscal-document identification rules for the domain.

This module operates only on values that have already been extracted
from validated fiscal information. It never parses JSON, inspects
documents, or infers fiscal validity from a DTE type.
"""

from dataclasses import dataclass
from enum import StrEnum


class DteType(StrEnum):
    """Known DTE types established from inspected examples.

    ``UNKNOWN`` is an internal classification sentinel, not a real
    DTE code. The known values do not exhaust the DTE types that may
    exist.
    """

    CCF = "03"
    REGULAR_INVOICE = "01"
    UNKNOWN = "UNKNOWN"


class IdentificationOutcome(StrEnum):
    """Outcome of DTE classification only.

    These outcomes describe classification under the established
    examples; they do not represent fiscal validity or any document
    processing status.
    """

    CCF_IDENTIFIED = "ccf_identified"
    NOT_CCF = "not_ccf"
    REVIEW_REQUIRED = "review_required"


@dataclass(frozen=True)
class DteClassification:
    """Immutable result of classifying one raw DTE code.

    Attributes:
        original_code: The input value, preserved exactly as received
            (including ``None``).
        dte_type: The identified DTE type, or ``DteType.UNKNOWN``.
        outcome: The classification outcome for the normalized code.
    """

    original_code: str | None
    dte_type: DteType
    outcome: IdentificationOutcome


def classify_dte(raw_code: str | None) -> DteClassification:
    """Classify one raw DTE code deterministically.

    Leading and trailing whitespace is ignored when comparing the
    code. ``"03"`` identifies a CCF and ``"01"`` a regular invoice
    under the currently established examples; any other, empty, or
    missing code requires review. The original input is preserved in
    the result. This function never infers fiscal validity and never
    parses JSON or inspects documents.
    """
    normalized = raw_code.strip() if raw_code is not None else ""
    if normalized == DteType.CCF.value:
        return DteClassification(
            raw_code, DteType.CCF, IdentificationOutcome.CCF_IDENTIFIED
        )
    if normalized == DteType.REGULAR_INVOICE.value:
        return DteClassification(
            raw_code, DteType.REGULAR_INVOICE, IdentificationOutcome.NOT_CCF
        )
    return DteClassification(
        raw_code, DteType.UNKNOWN, IdentificationOutcome.REVIEW_REQUIRED
    )


@dataclass(frozen=True)
class FiscalIdentifiers:
    """Immutable fiscal document identifiers.

    Attributes:
        codigo_generacion: Primary fiscal document identifier.
            Required; must not be empty or whitespace-only.
        numero_control: Additional identifier, normalized to ``None``
            when empty or whitespace-only.
    """

    codigo_generacion: str
    numero_control: str | None = None

    def __post_init__(self) -> None:
        cleaned_codigo = (self.codigo_generacion or "").strip()
        if not cleaned_codigo:
            raise ValueError("codigo_generacion must not be empty or whitespace-only")
        object.__setattr__(self, "codigo_generacion", cleaned_codigo)

        cleaned_numero = (self.numero_control or "").strip() or None
        object.__setattr__(self, "numero_control", cleaned_numero)
