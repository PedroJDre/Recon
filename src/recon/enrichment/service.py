from sqlalchemy import Float, Select, case, cast, func, literal_column, select
from sqlalchemy.orm import Session

from recon.companies.models import CompanyRow
from recon.contacts import service as contacts_service
from recon.contacts.models import ContactRow
from recon.enrichment import repository
from recon.enrichment.models import IcpRuleRow
from recon.enrichment.schemas import NewIcpRule, RankedContact, ScoreSummary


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


def apply_rules(
    rules: list[IcpRuleRow], contact: ContactRow, company: CompanyRow | None
) -> dict:
    values = {"job_title": contact.job_title}
    if company is not None:
        values["industry"] = company.industry
        values["country"] = company.country
        values["size_range"] = company.size_range

    total = 0
    reasons = []
    for rule in rules:
        if rule.field in values and values[rule.field].lower() == rule.value.lower():
            total = total + rule.points
            reasons.append(f"{rule.field} is {rule.value} (+{rule.points})")

    return {"contact_id": contact.id, "score": min(total, 100), "reasons": reasons}


def score_contact(session: Session, contact_id: int) -> dict | None:
    try:
        contact = contacts_service.get_contact(session, contact_id)
    except ValueError:
        return None
    company = session.get(CompanyRow, contact.company_id)
    return apply_rules(repository.list_rules(session), contact, company)


def score_column(rules: list[IcpRuleRow]):
    """The same score as apply_rules, worked out by the database, so thousands
    of contacts are ranked without loading them."""
    columns = {
        "job_title": ContactRow.job_title,
        "industry": CompanyRow.industry,
        "country": CompanyRow.country,
        "size_range": CompanyRow.size_range,
    }
    # Whole numbers go into the SQL as text, which every database accepts.
    total = literal_column("0")
    for rule in rules:
        if rule.field in columns:
            matches = func.lower(columns[rule.field]) == rule.value.lower()
            points = literal_column(str(int(rule.points)))
            total = total + case((matches, points), else_=literal_column("0"))
    top = literal_column("100")
    return case((total > top, top), else_=total)


def rank(
    session: Session, limit: int, where: list | None = None
) -> list[tuple[int, ContactRow, CompanyRow]]:
    """The best contacts, best first, among the ones that meet the conditions."""
    score = score_column(repository.list_rules(session)).label("score")
    query: Select = (
        select(score, ContactRow, CompanyRow)
        .join(CompanyRow, CompanyRow.id == ContactRow.company_id)
        .where(*(where or []))
        .order_by(score.desc(), ContactRow.id)
        .limit(limit)
    )
    return [tuple(row) for row in session.execute(query)]


def score_all(session: Session, limit: int) -> ScoreSummary:
    """Scores every contact reading the database once, and returns the best."""
    rules = repository.list_rules(session)
    score = score_column(rules)
    count, average = session.execute(
        select(func.count(), func.avg(cast(score, Float)))
        .select_from(ContactRow)
        .join(CompanyRow, CompanyRow.id == ContactRow.company_id)
    ).one()
    scores = [
        (score, contact, company, apply_rules(rules, contact, company)["reasons"])
        for score, contact, company in rank(session, limit)
    ]
    return ScoreSummary(
        contacts=count,
        average=round(average, 1) if count else None,
        best=[
            RankedContact(
                contact_id=contact.id,
                name=f"{contact.first_name} {contact.last_name}",
                job_title=contact.job_title,
                company=company.name if company else "Unknown company",
                score=score,
                reasons=reasons,
            )
            for score, contact, company, reasons in scores
        ],
    )
