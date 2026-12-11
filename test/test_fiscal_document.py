"""Unit tests for deterministic domain fiscal-document identification."""

from dataclasses import FrozenInstanceError

import pytest

from fiscalflow.domain.fiscal_document import (
    DteClassification,
    DteType,
    FiscalIdentifiers,
    IdentificationOutcome,
    classify_dte,
)


@pytest.mark.parametrize(
    ("raw_code", "expected_type", "expected_outcome"),
    [
        ("03", DteType.CCF, IdentificationOutcome.CCF_IDENTIFIED),
        ("01", DteType.REGULAR_INVOICE, IdentificationOutcome.NOT_CCF),
        ("07", DteType.UNKNOWN, IdentificationOutcome.REVIEW_REQUIRED),
        ("UNKNOWN", DteType.UNKNOWN, IdentificationOutcome.REVIEW_REQUIRED),
        ("", DteType.UNKNOWN, IdentificationOutcome.REVIEW_REQUIRED),
        (None, DteType.UNKNOWN, IdentificationOutcome.REVIEW_REQUIRED),
        (" 03 ", DteType.CCF, IdentificationOutcome.CCF_IDENTIFIED),
        ("\t01\n", DteType.REGULAR_INVOICE, IdentificationOutcome.NOT_CCF),
        ("   ", DteType.UNKNOWN, IdentificationOutcome.REVIEW_REQUIRED),
    ],
)
def test_classify_dte(raw_code, expected_type, expected_outcome):
    result = classify_dte(raw_code)

    assert result.dte_type is expected_type
    assert result.outcome is expected_outcome


@pytest.mark.parametrize("raw_code", ["03", " 03 ", "01", " 99 ", "", "   ", None])
def test_classify_dte_preserves_original_input(raw_code):
    result = classify_dte(raw_code)

    assert result.original_code == raw_code
    assert result.original_code is raw_code or result.original_code == raw_code


def test_classify_dte_result_is_immutable():
    result = classify_dte("03")

    with pytest.raises(FrozenInstanceError):
        result.dte_type = DteType.REGULAR_INVOICE  # type: ignore[misc]


def test_fiscal_identifiers_with_numero_control():
    identifiers = FiscalIdentifiers(
        codigo_generacion="  SYNTHETIC-CODE-1  ",
        numero_control="  SYNTHETIC-NUM-1  ",
    )

    assert identifiers.codigo_generacion == "SYNTHETIC-CODE-1"
    assert identifiers.numero_control == "SYNTHETIC-NUM-1"


def test_fiscal_identifiers_without_numero_control():
    identifiers = FiscalIdentifiers(codigo_generacion="SYNTHETIC-CODE-2")

    assert identifiers.codigo_generacion == "SYNTHETIC-CODE-2"
    assert identifiers.numero_control is None


@pytest.mark.parametrize(
    "numero_control",
    ["", "   ", "\t\n", None],
    ids=["empty", "spaces", "tabs-newlines", "none"],
)
def test_fiscal_identifiers_blank_numero_control_becomes_none(numero_control):
    identifiers = FiscalIdentifiers(
        codigo_generacion="SYNTHETIC-CODE-3", numero_control=numero_control
    )

    assert identifiers.numero_control is None


@pytest.mark.parametrize(
    "codigo_generacion",
    ["", "   ", "\t\n", None],
    ids=["empty", "spaces", "tabs-newlines", "none"],
)
def test_fiscal_identifiers_missing_codigo_generacion_raises(codigo_generacion):
    with pytest.raises(ValueError, match="codigo_generacion must not be empty"):
        FiscalIdentifiers(codigo_generacion=codigo_generacion)  # type: ignore[arg-type]


def test_fiscal_identifiers_is_immutable():
    identifiers = FiscalIdentifiers(codigo_generacion="SYNTHETIC-CODE-4")

    with pytest.raises(FrozenInstanceError):
        identifiers.codigo_generacion = "OTHER"  # type: ignore[misc]


def test_classification_types_are_str_enum_values():
    result = classify_dte("03")

    assert isinstance(result, DteClassification)
    assert result.dte_type == "03"
    assert DteType.UNKNOWN == "UNKNOWN"
