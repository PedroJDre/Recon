from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.contacts import service as contacts_service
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


def score_contact(session: Session, contact_id: int) -> dict | None:
    contact = None
    for row in contacts_service.list_contacts(session):
        if row.id == contact_id:
            contact = row
    if contact is None:
        return None

    company = None
    for row in companies_service.list_companies(session):
        if row.id == contact.company_id:
            company = row

    values = {"job_title": contact.job_title}
    if company is not None:
        values["industry"] = company.industry
        values["country"] = company.country
        values["size_range"] = company.size_range

    total = 0
    reasons = []
    for rule in repository.list_rules(session):
        if rule.field in values and values[rule.field].lower() == rule.value.lower():
            total = total + rule.points
            reasons.append(f"{rule.field} is {rule.value} (+{rule.points})")

    return {"contact_id": contact_id, "score": min(total, 100), "reasons": reasons}
