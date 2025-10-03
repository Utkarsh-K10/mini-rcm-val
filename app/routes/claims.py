from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional

from ..routes.auth import get_current_user
from ..database import db_manager
from ..models import ClaimData

router = APIRouter(prefix="/claims", tags=["claims"])

@router.get("/batch/{batch_id}", response_model=List[ClaimData])
async def get_batch_claims(
    batch_id: str,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
    error_type: Optional[str] = Query(None),
    current_user: str = Depends(get_current_user)
):
    """Get claims for a specific batch"""
    
    try:
        query = db_manager.supabase.table("claims").select("*").eq("batch_id", batch_id)
        
        if status:
            query = query.eq("status", status)
        if error_type:
            query = query.eq("error_type", error_type)
        
        response = query.range(offset, offset + limit - 1).execute()
        
        return [ClaimData(**claim) for claim in response.data]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch claims: {str(e)}")

@router.get("/{claim_id}", response_model=ClaimData)
async def get_claim_details(
    claim_id: str,
    current_user: str = Depends(get_current_user)
):
    """Get specific claim details"""
    
    try:
        response = db_manager.supabase.table("claims").select("*").eq("claim_id", claim_id).execute()
        
        if not response.data:
            raise HTTPException(status_code=404, detail="Claim not found")

        return ClaimData(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch claim: {str(e)}")
