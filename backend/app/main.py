"""FastAPI application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import admin, auth, company, lab, misc, seeker
from .config import Settings, get_settings
from .database import SessionLocal, init_db
from .security import LoginLimiter
from .services.seeding import ensure_admin
from .state import build_state, taxonomy_data_from_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("jobmatch")

DEFAULT_SECRET = Settings.model_fields["secret_key"].default


def create_app(settings: Settings | None = None, session_factory=SessionLocal) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(session_factory.kw["bind"])
        with session_factory() as db:
            services = build_state(settings, taxonomy_data_from_db(settings, db))
            ensure_admin(db, settings)
            services.catalog.load_engine(db)
        if settings.secret_key == DEFAULT_SECRET and settings.environment != "development":
            log.warning("SECRET_KEY is the development default; set a private key in .env")
        app.state.services = services
        app.state.login_limiter = LoginLimiter()
        yield

    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        description=(
            "Job matching and candidate ranking built on course algorithms, with three roles "
            "(job seeker, company, admin), an Algorithm Simulation Lab and benchmark experiments."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for router in (misc.router, auth.router, auth.me_router, seeker.router, company.router, admin.router, lab.router, lab.bench):
        app.include_router(router)
    return app


app = create_app()
