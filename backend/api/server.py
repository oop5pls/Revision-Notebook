from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.api import files_router, query_router
from backend.services.rag import create_provider

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

@asynccontextmanager
async def lifespan(app: FastAPI):
    provider = create_provider()
    app.state.llm_provider = provider
    try:
        yield
    finally:
        if provider is not None:
            await provider.close()


app = FastAPI(lifespan=lifespan)

app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")
app.include_router(files_router.router)
app.include_router(query_router.router)


@app.get("/")
async def home():
    return FileResponse(FRONTEND_DIR / "index.html")
