"""Opt-in HL hierarchy validation for 005010X279A1 eligibility responses."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import TYPE_CHECKING

from ...model import Diagnostic, RawTransaction, X12Delimiters
from .. import ParseTransactionResult

if TYPE_CHECKING:
    from .ts271 import (
        TS271,
        HLDependentLevel,
        HLInformationReceiverLevel2,
        HLInformationSourceLevel,
        HLSubscriberHierarchicalLevel,
    )

    _HL = (
        HLInformationSourceLevel
        | HLInformationReceiverLevel2
        | HLSubscriberHierarchicalLevel
        | HLDependentLevel
    )

_EXPECTED_PARENT_LEVEL = {"20": None, "21": "20", "22": "21", "23": "22"}


def parse_271(
    transaction: RawTransaction, delimiters: X12Delimiters
) -> ParseTransactionResult[TS271]:
    """Parse a 271 and check that HL identifiers agree with the generated loop hierarchy."""

    from .ts271 import TS271

    result = TS271.parse(transaction, delimiters)
    if result.transaction is None:
        return result

    errors = tuple(_validate_hierarchy(transaction, result.transaction))
    if not errors:
        return result
    return replace(result, transaction=None, diagnostics=result.diagnostics + errors)


def _hierarchy(transaction: TS271) -> Iterator[tuple[_HL, str, _HL | None]]:
    """Yield each HL with its expected level and enclosing HL in source order."""

    for source in transaction.loop_2000a:
        source_hl = source.hl_information_source_level
        yield source_hl, "20", None
        for receiver in source.loop_2000b:
            receiver_hl = receiver.hl_information_receiver_level
            yield receiver_hl, "21", source_hl
            for subscriber in receiver.loop_2000c:
                subscriber_hl = subscriber.hl_subscriber_level
                yield subscriber_hl, "22", receiver_hl
                for dependent in subscriber.loop_2000d:
                    yield dependent.hl_dependent_level, "23", subscriber_hl


def _validate_hierarchy(raw: RawTransaction, transaction: TS271) -> Iterator[Diagnostic]:
    indices = {
        segment.start: index
        for index, segment in enumerate(raw.segments, raw.start_index)
        if segment.identifier == "HL"
    }
    by_id: dict[str, _HL] = {}
    for hl, _, _ in _hierarchy(transaction):
        by_id.setdefault(hl.hierarchical_id_number, hl)

    for hl, level, parent in _hierarchy(transaction):
        parent_id = hl.hierarchical_parent_id_number
        if by_id[hl.hierarchical_id_number] is not hl:
            code, position = "duplicate_id", 1
        elif hl.hierarchical_level_code != level:
            code, position = "level_invalid", 3
        elif parent is None and parent_id is not None:
            code, position = "parent_invalid", 2
        elif parent is not None and parent_id != parent.hierarchical_id_number:
            referenced = by_id.get(parent_id or "")
            if referenced is None:
                code, position = "parent_missing", 2
            elif referenced.hierarchical_level_code != _EXPECTED_PARENT_LEVEL[level]:
                code, position = "parent_level_invalid", 2
            else:
                code, position = "parent_invalid", 2
        else:
            continue

        segment = hl.raw_segment
        assert segment is not None
        yield Diagnostic(
            code=f"x12.271.hl.{code}",
            message=f"x12 271 hl {code.replace('_', ' ')}",
            offset=segment.start,
            segment_id=segment.identifier,
            segment_index=indices[segment.start],
            element_index=position,
        )
