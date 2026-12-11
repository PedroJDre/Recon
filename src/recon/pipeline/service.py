from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recon.pipeline import repository
from recon.pipeline.models import PipelineEntryRow, StageChangeRow
from recon.pipeline.schemas import (
    NewPipelineEntry,
    PipelineEntryUpdate,
    PipelineMetrics,
    StageSummary,
)

# Stages in the order a deal moves through them.
STAGES = ("new", "contacted", "replied", "meeting")

# Chance that a deal in each stage closes. Expected revenue = value x chance.
STAGE_PROBABILITY = {
    "new": Decimal("0.10"),
    "contacted": Decimal("0.20"),
    "replied": Decimal("0.40"),
    "meeting": Decimal("0.60"),
}

CENT = Decimal("0.01")


def create_entry(session: Session, new: NewPipelineEntry) -> PipelineEntryRow:
    entry = PipelineEntryRow(**new.model_dump())
    try:
        repository.add_entry(session, entry)
    except IntegrityError:
        raise LookupError(f"there is no contact with id {new.contact_id}") from None
    first_change = StageChangeRow(
        entry_id=entry.id, from_stage=None, to_stage=entry.stage
    )
    repository.add_stage_change(session, first_change)
    return repository.save_entry(session, entry)


def list_entries(session: Session) -> list[PipelineEntryRow]:
    return repository.list_entries(session)


def get_entry(session: Session, entry_id: int) -> PipelineEntryRow:
    entry = repository.get_entry(session, entry_id)
    if entry is None:
        raise LookupError(f"there is no pipeline entry with id {entry_id}")
    return entry


def update_entry(
    session: Session, entry_id: int, changes: PipelineEntryUpdate
) -> PipelineEntryRow:
    entry = get_entry(session, entry_id)
    values = changes.model_dump(exclude_none=True)
    new_stage = values.get("stage")
    if new_stage is not None and new_stage != entry.stage:
        change = StageChangeRow(
            entry_id=entry.id, from_stage=entry.stage, to_stage=new_stage
        )
        repository.add_stage_change(session, change)
    for field, value in values.items():
        setattr(entry, field, value)
    return repository.save_entry(session, entry)


def delete_entry(session: Session, entry_id: int) -> None:
    entry = get_entry(session, entry_id)
    repository.delete_entry(session, entry)


def get_history(session: Session, entry_id: int) -> list[StageChangeRow]:
    entry = get_entry(session, entry_id)
    return repository.list_stage_changes(session, entry.id)


def furthest_stages(changes: list[StageChangeRow]) -> dict[int, int]:
    """For each entry, the position in STAGES of the furthest stage it reached."""
    furthest: dict[int, int] = {}
    for change in changes:
        position = STAGES.index(change.to_stage)
        furthest[change.entry_id] = max(position, furthest.get(change.entry_id, -1))
    return furthest


def conversion_rates(changes: list[StageChangeRow]) -> dict[str, float | None]:
    """Percentage of deals that reached each stage and then reached the next one.
    A deal that skips a stage (new to replied) counts as having passed through it.
    None when no deal reached the first stage of the pair yet."""
    furthest = list(furthest_stages(changes).values())
    reached = [sum(1 for f in furthest if f >= i) for i in range(len(STAGES))]
    rates: dict[str, float | None] = {}
    for i in range(len(STAGES) - 1):
        name = f"{STAGES[i]}_to_{STAGES[i + 1]}"
        rates[name] = (
            round(reached[i + 1] / reached[i] * 100, 1) if reached[i] else None
        )
    return rates


def pipeline_metrics(session: Session) -> PipelineMetrics:
    entries = repository.list_entries(session)
    by_stage = {stage: StageSummary(count=0, value=Decimal("0.00")) for stage in STAGES}
    expected = Decimal("0")
    for entry in entries:
        by_stage[entry.stage].count += 1
        by_stage[entry.stage].value += entry.deal_value
        expected += entry.deal_value * STAGE_PROBABILITY[entry.stage]
    pipeline_value = sum((s.value for s in by_stage.values()), Decimal("0"))
    return PipelineMetrics(
        total_deals=len(entries),
        pipeline_value=pipeline_value.quantize(CENT),
        expected_revenue=expected.quantize(CENT),
        by_stage=by_stage,
        conversion_rates=conversion_rates(repository.list_all_stage_changes(session)),
    )
