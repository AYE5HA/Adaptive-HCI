"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request

from app.config import get_settings
from app.api.routes import router

app = FastAPI(title="Adaptive Mixed-Initiative Interface", version="0.1.0")
app.include_router(router)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


@app.get("/health", response_model=dict[str, str])
async def health() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "provider": settings.provider}


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    settings = get_settings()
    mode = "DEMO / SIMULATED" if settings.mock_mode else "GEMINI / LIVE"
    return templates.TemplateResponse(request=request, name="index.html", context={"mode": mode, "is_mock": settings.mock_mode})


@app.get("/research", response_class=HTMLResponse)
async def research(request: Request):
    settings = get_settings()
    mode = "DEMO / SIMULATED" if settings.mock_mode else "GEMINI / LIVE"
    return templates.TemplateResponse(request=request, name="research.html", context={"mode": mode})