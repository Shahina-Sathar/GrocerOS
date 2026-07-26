from fastapi import APIRouter

from app.api.v1.router import router as v1_router

api_router = APIRouter()


@api_router.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


api_router.include_router(v1_router, prefix="/api/v1")
