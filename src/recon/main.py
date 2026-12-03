from contextlib import asynccontextmanager

from fastapi import FastAPI

from recon.companies.api import router as companies_router
from recon.contacts.api import router as contacts_router
from recon.db import create_tables
from recon.outreach.api import router as outreach_router
from recon.pipeline.api import router as pipeline_router
from recon.sourcing.api import router as sourcing_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="Recon", lifespan=lifespan)
app.include_router(sourcing_router)
app.include_router(companies_router)
app.include_router(contacts_router)
app.include_router(outreach_router)
app.include_router(pipeline_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
