import pytest

from yedipy.x12 import RawTransaction, X12Delimiters, parse_x12
from yedipy.x12.transactions import parse_transaction
from yedipy.x12.transactions.v5010 import parse_271
from yedipy.x12.transactions.v5010.ts271 import TS271

_SOURCE = (
    b"ISA*00*          *00*          *ZZ*TESTSENDER     *ZZ*TESTRECEIVER   *"
    b"300101*1200*^*00501*000000001*0*T*:~"
    b"GS*HB*TESTSENDER*TESTRECEIVER*20300101*1200*1*X*005010X279A1~"
    b"ST*271*0010*005010X279A1~"
    b"BHT*0022*11*TESTONLY*20300101*1200~"
    b"HL*101**20*1~"
    b"NM1*PR*2*SYNTHETIC PAYER*****PI*TEST01~"
    b"HL*102*101*21*1~"
    b"NM1*1P*2*DEMO RECEIVER*****XX*1234567893~"
    b"HL*103*102*22*1~"
    b"NM1*IL*1*EXAMPLE*FIRST****MI*MEMBER01~"
    b"HL*104*103*23*0~"
    b"NM1*03*1*EXAMPLE*CHILD~"
    b"EB*1**30~"
    b"HL*105*102*22*1~"
    b"NM1*IL*1*EXAMPLE*SECOND****MI*MEMBER02~"
    b"HL*106*105*23*0~"
    b"NM1*03*1*EXAMPLE*DEPENDENT~"
    b"EB*1**30~"
    b"SE*17*0010~GE*1*1~IEA*1*000000001~"
)


def _raw(source: bytes) -> tuple[RawTransaction, X12Delimiters]:
    parsed = parse_x12(source)
    assert parsed.errors == ()
    assert parsed.interchange is not None
    (raw,) = parsed.interchange.transactions
    return raw, parsed.interchange.delimiters


def test_parses_271_with_two_subscriber_families() -> None:
    result = parse_271(*_raw(_SOURCE))

    assert result.diagnostics == ()
    assert isinstance(result.transaction, TS271)
    first, second = result.transaction.loop_2000a[0].loop_2000b[0].loop_2000c
    for subscriber, parent_id in ((first, "103"), (second, "105")):
        (dependent,) = subscriber.loop_2000d
        assert subscriber.hl_subscriber_level.hierarchical_id_number == parent_id
        assert dependent.hl_dependent_level.hierarchical_parent_id_number == parent_id


@pytest.mark.parametrize(
    ("dependent_hl", "code", "element"),
    [
        ("HL*105*105*23*0", "duplicate_id", 1),
        ("HL*106*999*23*0", "parent_missing", 2),
        ("HL*106*102*23*0", "parent_level_invalid", 2),
        ("HL*106*103*23*0", "parent_invalid", 2),
    ],
)
def test_271_hl_validation_is_opt_in(dependent_hl: str, code: str, element: int) -> None:
    segment = dependent_hl.encode("ascii")
    source = _SOURCE.replace(b"HL*106*105*23*0", segment)
    raw, delimiters = _raw(source)
    assert parse_transaction(raw, delimiters).errors == ()

    result = parse_271(raw, delimiters)

    assert result.transaction is None
    (error,) = result.errors
    assert error.code == f"x12.271.hl.{code}"
    assert (error.segment_id, error.segment_index, error.element_index) == ("HL", 15, element)
    assert error.offset == source.index(segment)
    assert dependent_hl.split("*")[element] not in error.message


def test_invalid_subscriber_level_does_not_mask_a_link_to_another_subscriber() -> None:
    source = _SOURCE.replace(b"HL*103*102*22*1", b"HL*103*102*99*1")
    source = source.replace(b"HL*104*103*23*0", b"HL*104*105*23*0")

    result = parse_271(*_raw(source))

    assert [(d.code, d.segment_index, d.element_index) for d in result.errors] == [
        ("x12.271.hl.level_invalid", 8, 3),
        ("x12.271.hl.parent_invalid", 10, 2),
    ]


def test_271_rejects_root_parent_and_preserves_unmatched_segments() -> None:
    source = _SOURCE.replace(b"HL*101**20", b"HL*101*999*20")
    raw, delimiters = _raw(source.replace(b"SE*17", b"ZZZ*TEST~SE*18"))

    result = parse_271(raw, delimiters)

    assert [d.code for d in result.diagnostics] == [
        "x12.271.segment.unexpected",
        "x12.271.hl.parent_invalid",
    ]
    (error,) = result.errors
    assert (error.segment_index, error.element_index) == (4, 2)
    assert result.unmatched_segments == (raw.segments[-2],)
