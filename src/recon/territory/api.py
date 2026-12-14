from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from recon.cache import remember
from recon.db import get_session
from recon.territory import service
from recon.territory.schemas import (
    Audience,
    CompanyDetail,
    LocationOut,
    NewLocation,
    Overview,
    SearchResult,
    UnlocatedCompany,
)

router = APIRouter(prefix="/api/territory", tags=["territory"])

SessionDep = Annotated[Session, Depends(get_session)]


def overview_key(audience: Audience) -> str:
    return "overview" + audience.model_dump_json()


def lights_key(audience: Audience) -> str:
    return "lights" + audience.model_dump_json()


@router.get("/")
def get_overview(
    audience: Annotated[Audience, Query()], session: SessionDep
) -> Overview:
    return remember(overview_key(audience), lambda: service.overview(session, audience))


@router.get("/lights")
def get_lights(
    audience: Annotated[Audience, Query()], session: SessionDep
) -> list[tuple[float, float]]:
    """Longitude and latitude of every office of the audience."""
    return remember(lights_key(audience), lambda: service.lights(session, audience))


@router.get("/unlocated")
def list_unlocated(session: SessionDep) -> list[UnlocatedCompany]:
    return service.list_unlocated(session)


@router.get("/search")
def search(
    q: Annotated[str, Query(min_length=1, max_length=100)], session: SessionDep
) -> list[SearchResult]:
    return service.search(session, q)


@router.get("/companies/{company_id}")
def get_company_detail(company_id: int, session: SessionDep) -> CompanyDetail:
    try:
        return service.company_detail(session, company_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.put("/companies/{company_id}/location")
def set_location(company_id: int, new: NewLocation, session: SessionDep) -> LocationOut:
    try:
        return service.set_location(session, company_id, new)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.delete(
    "/companies/{company_id}/location", status_code=status.HTTP_204_NO_CONTENT
)
def delete_location(company_id: int, session: SessionDep) -> None:
    try:
        service.delete_location(session, company_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
