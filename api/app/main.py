from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from api.app.core.database import engine, get_db
from api.app.paths import UPLOAD_DIR
from api.app.routers import (
    auth,
    materials,
    news,
    schedule,
    suggestions,
    teachers_router,
)


@asynccontextmanager
async def lifespan(application: FastAPI):
    if get_db not in application.dependency_overrides:
        try:
            suggestions.ensure_suggestions_table(engine)
        except Exception as error:
            print(f"Не удалось инициализировать таблицу suggestions: {error}")
    yield


app = FastAPI(lifespan=lifespan)

BASE_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = (BASE_DIR / "frontend").resolve()


app.include_router(auth.router)
app.include_router(auth.admin_router)
app.include_router(news.router)
app.include_router(teachers_router.router)
app.include_router(schedule.router)
app.include_router(materials.router)
app.include_router(suggestions.router)


app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.get("/api/check")
def check():
    return {"status": "ok"}


@app.get("/assets/{path:path}", include_in_schema=False)
async def assets(path: str):
    file_path = (FRONTEND_DIR / path).resolve()

    if not file_path.is_relative_to(FRONTEND_DIR):
        raise HTTPException(status_code=403, detail="Forbidden")

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(file_path)


@app.get("/{path:path}", include_in_schema=False)
async def frontend(request: Request, path: str = ""):
    if path in {"schedule.html", "schedule-edit.html"}:
        target = "/schedule/edit" if path == "schedule-edit.html" else "/schedule"
        return RedirectResponse(target + ("?" + request.url.query if request.url.query else ""))
    if not path:
        return FileResponse(FRONTEND_DIR / "index.html")

    file_path = (FRONTEND_DIR / path).resolve()

    if not file_path.is_relative_to(FRONTEND_DIR):
        raise HTTPException(status_code=403, detail="Forbidden")

    if file_path.is_file():
        return FileResponse(file_path)

    if path == "api" or path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")

    if Path(path).suffix:
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(FRONTEND_DIR / "index.html")
