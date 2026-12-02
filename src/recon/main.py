from fastapi import FastAPI

app = FastAPI(title="Recon")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
