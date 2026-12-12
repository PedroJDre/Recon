from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from recon.campaigns.api import router as campaigns_router
from recon.companies.api import router as companies_router
from recon.contacts.api import router as contacts_router
from recon.db import create_tables
from recon.enrichment.api import router as enrichment_router
from recon.outreach.api import router as outreach_router
from recon.pipeline.api import router as pipeline_router
from recon.sourcing.api import router as sourcing_router
from recon.territory.api import router as territory_router
from recon.users.api import router as users_router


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
app.include_router(enrichment_router)
app.include_router(users_router)
app.include_router(territory_router)
app.include_router(campaigns_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Serve the frontend after registering all API routes.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

app.mount(
    "/",
    StaticFiles(directory=FRONTEND_DIR, html=True),
    name="frontend",
)
