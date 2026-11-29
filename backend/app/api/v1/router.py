from fastapi import APIRouter
from app.api.v1.endpoints import (
    health, auth, reports, weather, analytics,
    admin_reports, stations, ai as ai_endpoints, ws as ws_endpoints
)

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(weather.router, prefix="/weather", tags=["weather"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(stations.router, prefix="/stations", tags=["stations"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(admin_reports.router, prefix="/admin", tags=["admin"])
api_router.include_router(ai_endpoints.router, prefix="/ai", tags=["ai"])
api_router.include_router(ws_endpoints.router, prefix="/ws", tags=["websocket"])
