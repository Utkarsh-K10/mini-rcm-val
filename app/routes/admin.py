from fastapi import APIRouter, Depends
from ..routes.auth import get_current_user
from ..models import HealthCheck
from datetime import datetime

router = APIRouter(prefix="/admin", tags=["admin"])

@router.get("/health", response_model=HealthCheck)
async def health_check():
    """Health check endpoint"""
    return HealthCheck(
        status="healthy",
        timestamp=datetime.now(),
        version="1.0.0",
        database="connected"
    )

@router.get("/protected")
async def protected_endpoint(current_user: str = Depends(get_current_user)):
    """Protected admin endpoint"""
    return {"message": f"Hello {current_user}, admin access granted"}
