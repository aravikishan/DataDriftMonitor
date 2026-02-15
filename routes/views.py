"""View routes for serving the React SPA frontend."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()


@router.get("/", include_in_schema=False)
async def serve_spa():
    """Serve the main SPA index.html."""
    return FileResponse("frontend/index.html", media_type="text/html")
