from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.enrichment.models import IcpRuleRow


def add_rule(session: Session, rule: IcpRuleRow) -> IcpRuleRow:
    session.add(rule)
    session.commit()
    session.refresh(rule)
    return rule


def find_rule(session: Session, field: str, value: str) -> IcpRuleRow | None:
    query = select(IcpRuleRow).where(
        IcpRuleRow.field == field, IcpRuleRow.value == value
    )
    return session.scalars(query).first()


def list_rules(session: Session) -> list[IcpRuleRow]:
    query = select(IcpRuleRow).order_by(IcpRuleRow.id)
    return list(session.scalars(query))
