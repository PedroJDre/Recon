from abc import ABC, abstractmethod


class Provider(ABC):
    """What every data provider must be able to do.

    A provider returns plain rows (dictionaries). To add a real provider later,
    write a new class with these two methods; nothing else in Recon changes.
    """

    @abstractmethod
    def fetch_companies(self) -> list[dict[str, str]]:
        """Rows with name, website, industry, country and size_range."""

    @abstractmethod
    def fetch_contacts(self) -> list[dict[str, str]]:
        """Rows with company_name, first_name, last_name, email and job_title."""
