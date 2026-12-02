from fastapi import FastAPI

from recon.companies.api import router as companies_router
from recon.db import create_tables

app = FastAPI(title="Recon")

create_tables()

app.include_router(companies_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
