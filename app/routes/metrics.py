from fastapi import APIRouter, Depends, HTTPException
import json

from ..routes.auth import get_current_user
from ..database import db_manager, ValidationJob
from ..models import MetricsResponse

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/batch/{batch_id}", response_model=MetricsResponse)
async def get_batch_metrics(
    batch_id: str,
    current_user: str = Depends(get_current_user),
):
    try:
        response = db_manager.supabase.table("claim_metrics").select("*").eq("batch_id", batch_id).execute()
        
        if not response.data:
            raise HTTPException(status_code=404, detail="Metrics not found")
        
        metrics = response.data[0]
        error_breakdown = json.loads(metrics.get("error_breakdown", "{}"))
        amount_breakdown = json.loads(metrics.get("amount_breakdown", "{}"))
        
        return MetricsResponse(
            total_claims=metrics.get("total_claims", 0),
            validated_claims=metrics.get("validated_claims", 0),
            error_claims=metrics.get("error_claims", 0),
            total_amount=metrics.get("total_amount", 0.0),
            error_amount=metrics.get("error_amount", 0.0),
            error_breakdown=error_breakdown,
            amount_breakdown=amount_breakdown,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch metrics: {str(e)}")
