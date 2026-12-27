import pytest

from invoice_desk.tax_id import is_valid_spanish_tax_id, normalize_tax_id


# Made-up numbers with a correct control character.
@pytest.mark.parametrize(
    "tax_id",
    [
        "12345678Z",  # DNI
        "00000000T",
        "X1234567L",  # NIE
        "Y1234567X",
        "Z1234567R",
        "B12345674",  # limited company: digit
        "A00000000",
        "Q0000000J",  # public body: letter
    ],
)
def test_valid(tax_id: str) -> None:
    assert is_valid_spanish_tax_id(tax_id)


@pytest.mark.parametrize(
    "tax_id",
    [
        "12345678A",
        "X1234567A",
        "B12345678",
        "B1234567D",  # right control value, but a limited company needs the digit
        "Q00000000",  # right control value, but a public body needs the letter
        "B1234567",
        "FR12345678901",
        "",
    ],
)
def test_invalid(tax_id: str) -> None:
    assert not is_valid_spanish_tax_id(tax_id)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("B-12345674", "B12345674"),
        ("ES B12345674", "B12345674"),
        ("12.345.678-z", "12345678Z"),
        ("FR 12 345678901", "FR12345678901"),
        ("ESTUDIO", "ESTUDIO"),
    ],
)
def test_normalize(text: str, expected: str) -> None:
    assert normalize_tax_id(text) == expected
