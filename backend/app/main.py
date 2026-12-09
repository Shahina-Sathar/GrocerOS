import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings


def configure_logging() -> None:
    """Give the application's own loggers somewhere to go.

    Without this the root logger keeps Python's default level of WARNING and no
    handler of its own, so every ``logger.info`` in the backend is dropped.
    Uvicorn configures *its* loggers, which is why access lines appeared in
    production while the application said nothing — including the line that
    records a WhatsApp alert being accepted, and the one that records its
    delivery. A failure was visible only because it was logged at WARNING.
    """
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,  # uvicorn may have installed handlers already.
    )
    # Chatter we do not want at INFO: these are libraries, not our code.
    for noisy in ("httpx", "httpcore", "sqlalchemy.engine", "multipart"):
        logging.getLogger(noisy).setLevel(max(level, logging.WARNING))


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title=settings.project_name)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    return app


app = create_app()
