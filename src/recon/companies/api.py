from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.companies import service
from recon.companies.schemas import CompanyOut, NewCompany
from recon.db import get_session

router = APIRouter(prefix="/api/companies", tags=["companies"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_company(new: NewCompany, session: SessionDep) -> CompanyOut:
    try:
        return service.create_company(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


@router.get("/")
def list_companies(session: SessionDep) -> list[CompanyOut]:
    return service.list_companies(session)
