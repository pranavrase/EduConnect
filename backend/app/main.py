from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.deps import DbSession
from app.routers import (
    attendance,
    auth,
    bonafide,
    calendar,
    classes,
    dashboard,
    exams,
    feedback,
    fees,
    homework,
    leave,
    notes,
    notices,
    people,
    registration,
    results,
    structure,
    timetable,
)

app = FastAPI(title="EduConnect API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(structure.router)
app.include_router(registration.router)
app.include_router(people.router)
app.include_router(classes.router)
app.include_router(attendance.router)
app.include_router(results.router)
app.include_router(fees.router)
app.include_router(notices.router)
app.include_router(timetable.router)
app.include_router(notes.router)
app.include_router(homework.router)
app.include_router(exams.router)
app.include_router(leave.router)
app.include_router(bonafide.router)
app.include_router(feedback.router)
app.include_router(calendar.router)


@app.get("/health", tags=["System"])
def health(db: DbSession):
    """Check that the API is running and can reach the database."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database is not reachable")
    return {"status": "ok", "database": "connected"}
