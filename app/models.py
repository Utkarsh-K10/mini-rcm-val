from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Dict

class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class ClaimData(BaseModel):
    batch_id: str
    claim_id: str
    encounter_type: str
    service_date: str
    national_id: str
    member_id: str
    facility_id: str
    unique_id: str
    diagnosis_codes: str
    approval_number: Optional[str] = ""
    service_code: str
    paid_amount_aed: float
    status: Optional[str] = "pending"
    error_type: Optional[str] = "None"
    error_explanation: Optional[str] = ""
    recommended_action: Optional[str] = ""

class JobStatus(BaseModel):
    batch_id: str
    status: str
    total_claims: int
    processed_claims: int
    progress_percent: float

class MetricsResponse(BaseModel):
    total_claims: int
    validated_claims: int
    error_claims: int
    total_amount: float
    error_amount: float
    error_breakdown: Dict[str, int]
    amount_breakdown: Dict[str, float]

class HealthCheck(BaseModel):
    status: str
    timestamp: datetime
    version: str
    database: str
