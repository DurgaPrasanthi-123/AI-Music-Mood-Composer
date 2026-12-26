"""Aggregates all API v1 routers."""

from fastapi import APIRouter

from app.api.routes import audio, auth, compose, health, history, library, projects

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(compose.router)
api_router.include_router(projects.router)
api_router.include_router(audio.router)
api_router.include_router(library.router)
api_router.include_router(history.router)
