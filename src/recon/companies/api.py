from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from recon.companies import service
from recon.companies.schemas import CompanyOut, MarketSummary, NewCompany
from recon.db import get_session

router = APIRouter(prefix="/api/companies", tags=["companies"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_company(new: NewCompany, session: SessionDep) -> CompanyOut:
    try:
        return service.create_company(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.get("/")
def list_companies(
    session: SessionDep,
    response: Response,
    q: Annotated[str | None, Query(max_length=100)] = None,
    industry: Annotated[str | None, Query(max_length=100)] = None,
    country: Annotated[str | None, Query(max_length=100)] = None,
    ids: Annotated[str | None, Query(pattern=r"^\d+(,\d+){0,199}$")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int | None, Query(ge=1, le=1000)] = None,
) -> list[CompanyOut]:
    """Without limit it returns every company. The total that match the
    filters goes in the X-Total-Count header, for pages."""
    filters = {
        "text": q,
        "industry": industry,
        "country": country,
        "ids": [int(i) for i in ids.split(",")] if ids else None,
    }
    response.headers["X-Total-Count"] = str(service.count_companies(session, **filters))
    return service.list_companies(session, skip, limit, **filters)


@router.get("/summary")
def market_summary(session: SessionDep) -> MarketSummary:
    return service.market_summary(session)


@router.get("/{company_id}")
def get_company(company_id: int, session: SessionDep) -> CompanyOut:
    try:
        return service.get_company(session, company_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.put("/{company_id}")
def update_company(company_id: int, new: NewCompany, session: SessionDep) -> CompanyOut:
    try:
        return service.update_company(session, company_id, new)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_company(company_id: int, session: SessionDep) -> None:
    try:
        service.delete_company(session, company_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
