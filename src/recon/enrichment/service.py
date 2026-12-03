from sqlalchemy.orm import Session

from recon.enrichment import repository
from recon.enrichment.models import IcpRuleRow
from recon.enrichment.schemas import NewIcpRule


def create_rule(session: Session, new: NewIcpRule) -> IcpRuleRow:
    if repository.find_rule(session, new.field, new.value) is not None:
        raise ValueError(f"A rule for {new.field} = {new.value} already exists")
    rule = IcpRuleRow(**new.model_dump())
    return repository.add_rule(session, rule)


def list_rules(session: Session) -> list[IcpRuleRow]:
    return repository.list_rules(session)
