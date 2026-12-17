from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from app.database import init_db, get_theme, save_theme
from app.modules.schedules import router as schedules_router, init_schedules_db
from app.watcher import start_watcher, send_win11_toast

app = FastAPI(title="Usha's Bot Friend")
templates = Jinja2Templates(directory="app/templates")

@app.on_event("startup")
def startup_event():
    init_db()
    init_schedules_db()
    start_watcher()

app.include_router(schedules_router)

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    theme = get_theme()
    return templates.TemplateResponse(request, "home.html", {"theme": theme})

@app.post("/api/theme")
async def update_theme(payload: dict):
    updated = save_theme(payload)
    return {"status": "ok", "theme": updated}

@app.post("/api/test-notification")
async def test_notification():
    send_win11_toast(
        "🧪 Usha's Bot Friend // Signal Verified",
        "Windows 11 alert engine and 16:00 daily briefing are armed and operational!",
        "http://127.0.0"
    )
    return {"status": "sent"}
