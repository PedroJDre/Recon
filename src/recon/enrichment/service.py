from sqlalchemy.orm import Session

from recon.enrichment import repository
from recon.enrichment.models import IcpRuleRow
from recon.enrichment.schemas import NewIcpRule


def create_rule(session: Session, new: NewIcpRule) -> IcpRuleRow:
    if repository.find_rule(session, new.field, new.value) is not None:
        raise ValueError(f"A rule for {new.field} = {new.value} already exists")
    row = IcpRuleRow(field=new.field, value=new.value, points=new.points)
    return repository.add_rule(session, row)


def list_rules(session: Session) -> list[IcpRuleRow]:
    return repository.list_rules(session)


def get_rule(session: Session, rule_id: int) -> IcpRuleRow | None:
    return repository.get_rule(session, rule_id)


def update_rule(session: Session, rule_id: int, new: NewIcpRule) -> IcpRuleRow | None:
    row = repository.get_rule(session, rule_id)
    if row is None:
        return None
    other = repository.find_rule(session, new.field, new.value)
    if other is not None and other.id != rule_id:
        raise ValueError(f"A rule for {new.field} = {new.value} already exists")
    row.field = new.field
    row.value = new.value
    row.points = new.points
    return repository.save_rule(session, row)


def delete_rule(session: Session, rule_id: int) -> bool:
    row = repository.get_rule(session, rule_id)
    if row is None:
        return False
    repository.delete_rule(session, row)
    return True
