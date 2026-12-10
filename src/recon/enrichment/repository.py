from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.enrichment.models import IcpRuleRow


def add_rule(session: Session, row: IcpRuleRow) -> IcpRuleRow:
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def find_rule(session: Session, field: str, value: str) -> IcpRuleRow | None:
    query = select(IcpRuleRow).where(
        IcpRuleRow.field == field, IcpRuleRow.value == value
    )
    return session.scalars(query).first()


def get_rule(session: Session, rule_id: int) -> IcpRuleRow | None:
    return session.get(IcpRuleRow, rule_id)


def list_rules(session: Session) -> list[IcpRuleRow]:
    query = select(IcpRuleRow).order_by(IcpRuleRow.id)
    return list(session.scalars(query))


def save_rule(session: Session, row: IcpRuleRow) -> IcpRuleRow:
    session.commit()
    session.refresh(row)
    return row


def delete_rule(session: Session, row: IcpRuleRow) -> None:
    session.delete(row)
    session.commit()
