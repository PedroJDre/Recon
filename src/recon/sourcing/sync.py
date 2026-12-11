from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.companies.schemas import NewCompany
from recon.contacts import service as contacts_service
from recon.contacts.schemas import NewContact
from recon.sourcing import repository
from recon.sourcing.models import DataSourceRow, SyncRunRow
from recon.sourcing.providers.base import Provider
from recon.sourcing.providers.mock import MockProvider

# Which provider class to use for each data source "kind".
PROVIDERS: dict[str, type[Provider]] = {"mock": MockProvider}


def clean(row: dict[str, str]) -> dict[str, str | None]:
    """Trims spaces and turns empty values into None."""
    return {key: (value.strip() or None) for key, value in row.items()}


def run_sync(session: Session, source: DataSourceRow) -> SyncRunRow:
    """Fetches, cleans, removes duplicates and saves companies, then contacts.
    Running it twice adds nothing the second time."""
    run = SyncRunRow(
        source_id=source.id,
        status="success",
        companies_added=0,
        contacts_added=0,
        duplicates_skipped=0,
    )
    try:
        provider = PROVIDERS[source.kind]()
        company_ids = sync_companies(session, provider, run)
        sync_contacts(session, provider, run, company_ids)
    except Exception:
        # Any problem with the provider or its data marks the run as failed.
        session.rollback()
        run.status = "failed"
    return repository.add_run(session, run)


def sync_companies(
    session: Session, provider: Provider, run: SyncRunRow
) -> dict[str, int]:
    """Saves new companies. Returns the id of every company, by name."""
    known = {
        (company.name, company.country): company.id
        for company in companies_service.list_companies(session)
    }
    company_ids = {}
    for row in provider.fetch_companies():
        new = NewCompany(**clean(row))
        key = (new.name, new.country)
        if key in known:
            run.duplicates_skipped += 1
        else:
            known[key] = companies_service.create_company(session, new).id
            run.companies_added += 1
        company_ids[new.name] = known[key]
    return company_ids


def sync_contacts(
    session: Session, provider: Provider, run: SyncRunRow, company_ids: dict[str, int]
) -> None:
    """Saves new contacts, linked to their company. A contact is new if its
    email is not registered yet."""
    known_emails = {
        contact.email.lower()
        for contact in contacts_service.list_contacts(session)
        if contact.email
    }
    for row in provider.fetch_contacts():
        values = clean(row)
        company_id = company_ids[values.pop("company_name")]
        if values["email"] is None:
            # The email is how sync recognises a contact, so rows without one
            # are skipped instead of being imported again on every sync.
            run.duplicates_skipped += 1
            continue
        email = values["email"].lower()
        if email in known_emails or contacts_service.is_erased(session, email):
            run.duplicates_skipped += 1
            continue
        values["email"] = email
        new = NewContact(company_id=company_id, **values)
        contacts_service.create_contact(session, new)
        known_emails.add(email)
        run.contacts_added += 1
