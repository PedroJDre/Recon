import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Thread

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from recon.cache import forget, remember
from recon.campaigns.api import router as campaigns_router
from recon.companies.api import router as companies_router
from recon.contacts.api import router as contacts_router
from recon.db import create_tables, engine
from recon.enrichment import service as enrichment_service
from recon.enrichment.api import router as enrichment_router
from recon.outreach.api import router as outreach_router
from recon.pipeline.api import router as pipeline_router
from recon.sourcing.api import router as sourcing_router
from recon.territory import service as territory_service
from recon.territory.api import lights_key, overview_key
from recon.territory.api import router as territory_router
from recon.territory.schemas import Audience
from recon.users.api import router as users_router


def warm_up() -> None:
    """Works out the slowest first pages (the whole world on the map and the
    best leads) so the first visitor does not wait for them."""
    world = Audience()
    try:
        with Session(engine) as session:
            remember(
                overview_key(world), lambda: territory_service.overview(session, world)
            )
            remember(
                lights_key(world), lambda: territory_service.lights(session, world)
            )
            for limit in (5, 100):
                remember(
                    f"scores{limit}",
                    lambda limit=limit: enrichment_service.score_all(session, limit),
                )
    except Exception:
        logging.getLogger(__name__).exception("could not prepare the first pages")


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    forget()
    if os.getenv("RECON_WARM_UP", "yes") == "yes":
        Thread(target=warm_up, daemon=True).start()
    yield


app = FastAPI(title="Recon", lifespan=lifespan)
# Big answers, like the lights of the map, travel compressed.
app.add_middleware(GZipMiddleware, minimum_size=2000)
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
