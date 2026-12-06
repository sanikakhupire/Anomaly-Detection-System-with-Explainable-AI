"""
File synchronization endpoints for multi-container deployments (e.g., Render)
where backend and ML service do not share a local filesystem.
"""
import base64
import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/ml/files", tags=["files"])

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def _validate_target_path(file_path: str) -> str:
    if not file_path or ".." in os.path.normpath(file_path).split(os.sep):
        raise HTTPException(status_code=400, detail="Invalid file path")
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension: {ext}")
    return os.path.abspath(file_path)


class FileExistsRequest(BaseModel):
    file_path: str = Field(..., description="Target file path on ML service disk")


class FileSyncRequest(BaseModel):
    file_path: str = Field(..., description="Target file path on ML service disk")
    content_base64: str = Field(..., description="Base64-encoded file contents")


@router.post("/exists")
def check_file_exists(req: FileExistsRequest):
    safe_path = _validate_target_path(req.file_path)
    return {
        "status": "success",
        "exists": os.path.isfile(safe_path),
        "file_path": safe_path,
    }


@router.post("/sync")
def sync_file(req: FileSyncRequest):
    safe_path = _validate_target_path(req.file_path)
    try:
        raw_bytes = base64.b64decode(req.content_base64, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid base64 payload: {exc}")

    parent_dir = os.path.dirname(safe_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    with open(safe_path, "wb") as f:
        f.write(raw_bytes)

    return {
        "status": "success",
        "file_path": safe_path,
        "size": len(raw_bytes),
    }
