import pytest
from sqlalchemy.exc import IntegrityError

from recon.companies import service as companies_service
from recon.companies.schemas import NewCompany
from recon.contacts import service
from recon.contacts.schemas import NewContact


def create_company(session, name):
    return companies_service.create_company(
        session,
        NewCompany(
            name=name,
            industry="Technology",
            country="Spain",
            size_range="11-50",
        ),
    )


def create_contact(session, company_id, email):
    return service.create_contact(
        session,
        NewContact(
            company_id=company_id,
            first_name="Alice",
            last_name="Smith",
            email=email,
            job_title="Manager",
        ),
    )


def test_reachability(session):
    company = create_company(session, "Company A")

    create_contact(session, company.id, "alice@example.com")
    create_contact(session, company.id, None)

    opted_out = create_contact(session, company.id, "other@example.com")
    service.opt_out_contact(session, opted_out.id)

    stats = service.contact_stats(session)

    assert stats.total_contacts == 3
    assert stats.reachable_contacts == 1
    assert stats.reachability_percentage == 33.33


def test_reachability_per_company(session):
    first = create_company(session, "Company A")
    second = create_company(session, "Company B")

    create_contact(session, first.id, "alice@example.com")
    create_contact(session, first.id, None)
    create_contact(session, second.id, "bob@example.com")

    stats = service.contact_stats(session, first.id)

    assert stats.total_contacts == 2
    assert stats.reachable_contacts == 1
    assert stats.reachability_percentage == 50.0


def test_empty_reachability(session):
    stats = service.contact_stats(session)

    assert stats.total_contacts == 0
    assert stats.reachable_contacts == 0
    assert stats.reachability_percentage == 0.0


def test_deleted_contact_is_suppressed(session):
    company = create_company(session, "Company A")
    contact = create_contact(session, company.id, "Alice@example.com")

    assert not service.is_erased(session, "alice@example.com")

    service.delete_contact(session, contact.id)

    assert service.is_erased(session, "alice@example.com")
    assert service.is_erased(session, " ALICE@EXAMPLE.COM ")
    assert not service.is_erased(session, "other@example.com")
    assert service.list_contacts(session) == []


def test_delete_without_email(session):
    company = create_company(session, "Company A")
    contact = create_contact(session, company.id, None)

    service.delete_contact(session, contact.id)

    assert not service.is_erased(session, None)
    assert not service.is_erased(session, "")
    assert service.list_contacts(session) == []


def test_suppression_is_idempotent(session):
    company = create_company(session, "Company A")
    first = create_contact(session, company.id, "alice@example.com")
    second = create_contact(session, company.id, "alice@example.com")

    service.delete_contact(session, first.id)
    service.delete_contact(session, second.id)

    assert service.is_erased(session, "alice@example.com")
    assert service.list_contacts(session) == []


def test_opt_out_does_not_erase_contact(session):
    company = create_company(session, "Company A")
    contact = create_contact(session, company.id, "alice@example.com")

    service.opt_out_contact(session, contact.id)

    assert not service.is_erased(session, "alice@example.com")
    assert service.get_contact(session, contact.id).opted_out


def test_failed_delete_rolls_back_suppression(session, monkeypatch):
    company = create_company(session, "Company A")
    contact = create_contact(session, company.id, "alice@example.com")
    contact_id = contact.id

    def fail_commit():
        session.flush()
        raise IntegrityError("delete", {}, Exception("Test failure"))

    monkeypatch.setattr(session, "commit", fail_commit)

    with pytest.raises(service.ContactInUseError):
        service.delete_contact(session, contact_id)

    assert not service.is_erased(session, "alice@example.com")
    assert service.get_contact(session, contact_id).id == contact_id
