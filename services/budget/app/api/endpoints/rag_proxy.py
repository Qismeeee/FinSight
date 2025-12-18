"""
RAG Admin Proxy - Secure proxy for RAG admin operations
All requests go through Budget service with role-based auth
"""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from typing import List, Optional
import httpx
import os
import logging

from ...core.auth import require_admin

router = APIRouter(prefix="/admin/rag", tags=["Admin RAG Proxy"])
logger = logging.getLogger(__name__)

# Server-side config (NOT exposed to frontend)
FIN_ED_SERVICE_URL = os.getenv("FIN_ED_SERVICE_URL", "http://fin-ed-service:8004")
RAG_ADMIN_API_KEY = os.getenv("RAG_ADMIN_API_KEY", os.getenv("ADMIN_API_KEY", ""))


async def _proxy_request(method: str, endpoint: str, **kwargs) -> dict:
    """Make authenticated request to Fin-Ed service"""
    url = f"{FIN_ED_SERVICE_URL}{endpoint}"
    headers = {"Authorization": f"Bearer {RAG_ADMIN_API_KEY}"}

    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            if method == "GET":
                response = await client.get(url, headers=headers, **kwargs)
            elif method == "POST":
                response = await client.post(url, headers=headers, **kwargs)
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"RAG proxy error: {e.response.status_code} - {e.response.text}")
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"RAG service error: {e.response.text}"
            )
        except httpx.RequestError as e:
            logger.error(f"RAG proxy connection error: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAG service unavailable"
            )


@router.get("/stats")
async def get_rag_stats(user_id: str = Depends(require_admin)):
    """Get RAG system statistics (admin only)"""
    return await _proxy_request("GET", "/api/v1/education/admin/rag-stats")


@router.post("/ingest-directory")
async def ingest_directory(
    directory: str = Query(..., description="Server directory path to ingest"),
    user_id: str = Depends(require_admin)
):
    """Ingest documents from server directory (admin only)"""
    return await _proxy_request(
        "POST",
        f"/api/v1/education/admin/ingest-directory?directory={directory}"
    )


@router.post("/upload-documents")
async def upload_documents(
    files: List[UploadFile] = File(...),
    user_id: str = Depends(require_admin)
):
    """Upload and ingest documents (admin only)"""
    form_data = []
    for file in files:
        content = await file.read()
        form_data.append(("files", (file.filename, content, file.content_type)))

    async with httpx.AsyncClient(timeout=300.0) as client:
        response = await client.post(
            f"{FIN_ED_SERVICE_URL}/api/v1/education/admin/upload-documents",
            files=form_data,
            headers={"Authorization": f"Bearer {RAG_ADMIN_API_KEY}"}
        )
        response.raise_for_status()
        return response.json()


@router.post("/clear-rag")
async def clear_rag(user_id: str = Depends(require_admin)):
    """Clear all RAG data - DESTRUCTIVE (admin only)"""
    logger.warning(f"Admin {user_id} initiated RAG clear operation")
    return await _proxy_request("POST", "/api/v1/education/admin/clear-rag")
