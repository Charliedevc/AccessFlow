from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import access, audit, dashboard, employees, governance, health, integrations, reviews
from app.seed import seed_database

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_database(db)
    yield


app = FastAPI(
    title="AccessFlow API",
    version="1.0.0",
    description=(
        "Enterprise identity-lifecycle and access-governance automation platform. "
        "Includes joiner/mover/leaver workflows, RBAC, manager approvals, temporary access, "
        "segregation-of-duties controls, quarterly reviews, mock integrations, and a tamper-evident audit trail."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(employees.router, prefix="/api/v1")
app.include_router(access.router, prefix="/api/v1")
app.include_router(reviews.router, prefix="/api/v1")
app.include_router(governance.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")
app.include_router(integrations.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")


@app.get("/")
def root() -> dict:
    return {
        "name": "AccessFlow",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }
