import json
from typing import Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from ..database import SessionLocal, Claim, ClaimRefined, ClaimMetrics
from .static_eval import StaticRuleEngine


class ClaimsProcessor:
    def __init__(self):
        self.static_engine = StaticRuleEngine()
    
    async def process_claims_batch(self, batch_id: str):
        db = SessionLocal()
        try:
            # Update job status
            from ..database import ValidationJob
            job = db.query(ValidationJob).filter(ValidationJob.batch_id == batch_id).first()
            if job:
                job.status = "processing"
                db.commit()
            
            # Fetch claims batch using SQLAlchemy
            claims = db.query(Claim).filter(Claim.batch_id == batch_id).all()
            
            if not claims:
                if job:
                    job.status = "completed"
                    db.commit()
                return
            
            processed_count = 0
            
            for claim in claims:
                # Convert SQLAlchemy object to dict
                claim_dict = {
                    "claim_id": claim.claim_id,
                    "encounter_type": claim.encounter_type,
                    "service_date": claim.service_date,
                    "national_id": claim.national_id,
                    "member_id": claim.member_id,
                    "facility_id": claim.facility_id,
                    "unique_id": claim.unique_id,
                    "diagnosis_codes": claim.diagnosis_codes,
                    "approval_number": claim.approval_number,
                    "service_code": claim.service_code,
                    "paid_amount_aed": float(claim.paid_amount_aed) if claim.paid_amount_aed else 0.0
                }
                
                result = await self._process_single_claim(claim_dict)
                
                # Update claim in master table using SQLAlchemy
                claim.status = result["status"]
                claim.error_type = result["error_type"]
                claim.error_explanation = result["error_explanation"]
                claim.recommended_action = result["recommended_action"]
                claim.requires_approval = result.get("requires_approval", False)
                claim.has_prior_approval = result.get("has_prior_approval", False)
                
                # ✅ Check if refined claim already exists (UPSERT logic)
                existing_refined = db.query(ClaimRefined).filter(
                    ClaimRefined.claim_id == claim.claim_id
                ).first()
                
                if existing_refined:
                    # Update existing refined claim
                    existing_refined.batch_id = batch_id
                    existing_refined.encounter_type = claim.encounter_type
                    existing_refined.service_date = claim.service_date
                    existing_refined.national_id = claim.national_id
                    existing_refined.member_id = claim.member_id
                    existing_refined.facility_id = claim.facility_id
                    existing_refined.unique_id = claim.unique_id
                    existing_refined.diagnosis_codes = claim.diagnosis_codes
                    existing_refined.approval_number = claim.approval_number
                    existing_refined.service_code = claim.service_code
                    existing_refined.paid_amount_aed = claim.paid_amount_aed
                    existing_refined.status = result["status"]
                    existing_refined.error_type = result["error_type"]
                    existing_refined.error_explanation = result["error_explanation"]
                    existing_refined.recommended_action = result["recommended_action"]
                    existing_refined.reviewed_at = datetime.utcnow()
                else:
                    # Create new refined claim
                    refined_claim = ClaimRefined(
                        claim_id=claim.claim_id,
                        batch_id=batch_id,
                        encounter_type=claim.encounter_type,
                        service_date=claim.service_date,
                        national_id=claim.national_id,
                        member_id=claim.member_id,
                        facility_id=claim.facility_id,
                        unique_id=claim.unique_id,
                        diagnosis_codes=claim.diagnosis_codes,
                        approval_number=claim.approval_number,
                        service_code=claim.service_code,
                        paid_amount_aed=claim.paid_amount_aed,
                        status=result["status"],
                        error_type=result["error_type"],
                        error_explanation=result["error_explanation"],
                        recommended_action=result["recommended_action"]
                    )
                    db.add(refined_claim)
                
                processed_count += 1
                if job:
                    job.processed_claims = processed_count
                
                # Commit after each claim to avoid transaction issues
                db.commit()
            
            # Calculate and store metrics
            await self.calculate_metrics_for_batch(batch_id, db)
            
            if job:
                job.status = "completed"
                job.completed_at = datetime.utcnow()
                db.commit()
        
        except Exception as e:
            print(f"Error processing claims batch: {e}")
            db.rollback()
            from ..database import ValidationJob
            job = db.query(ValidationJob).filter(ValidationJob.batch_id == batch_id).first()
            if job:
                job.status = "failed"
                db.commit()
        finally:
            db.close()

    async def _process_single_claim(self, claim: Dict[str, Any]) -> Dict[str, Any]:
        tech_result = self.static_engine.evaluate_technical_rules(claim)
        med_result = self.static_engine.evaluate_medical_rules(claim)
        
        tech_valid = tech_result["is_valid"]
        med_valid = med_result["is_valid"]
        
        if tech_valid and med_valid:
            status = "Validated"
            error_type = "None"
            error_explanation = "All validations passed successfully"
            recommended_action = "Claim approved for payment"
        else:
            status = "Not Validated"
            
            if not tech_valid and not med_valid:
                error_type = "Both"
            elif not tech_valid:
                error_type = "Technical"
            else:
                error_type = "Medical"
            
            all_errors = []
            if tech_result.get("errors"):
                all_errors.extend([e["message"] for e in tech_result["errors"]])
            if med_result.get("errors"):
                all_errors.extend([e["message"] for e in med_result["errors"]])
            
            error_explanation = "; ".join(all_errors)
            recommended_action = self._generate_recommended_action(tech_result, med_result)
        
        return {
            "status": status,
            "error_type": error_type,
            "error_explanation": error_explanation,
            "recommended_action": recommended_action,
            "requires_approval": bool(tech_result.get("requires_approval", False)),
            "has_prior_approval": bool(tech_result.get("has_approval", False))
        }
    
    def _generate_recommended_action(self, tech_result: Dict, med_result: Dict) -> str:
        actions = []
        
        if tech_result.get("requires_approval") and not tech_result.get("has_approval"):
            actions.append("Obtain prior approval")
        
        if tech_result.get("errors"):
            for error in tech_result["errors"]:
                if "Missing required fields" in error.get("message", ""):
                    actions.append("Complete missing fields")
                elif "Invalid" in error.get("message", ""):
                    actions.append("Correct format issues")
        
        if med_result.get("errors"):
            for error in med_result["errors"]:
                if "not allowed for" in error.get("message", ""):
                    actions.append("Verify service appropriateness")
                elif "not available at" in error.get("message", ""):
                    actions.append("Transfer to appropriate facility")
        
        if not actions:
            actions.append("Manual review required")
        
        return "; ".join(actions)
    
    async def calculate_metrics_for_batch(self, batch_id: str, db: Session):
        refined_claims = db.query(ClaimRefined).filter(ClaimRefined.batch_id == batch_id).all()
        
        if not refined_claims:
            return
        
        total_claims = len(refined_claims)
        validated_claims = sum(1 for c in refined_claims if c.status == "Validated")
        error_claims = total_claims - validated_claims
        total_amount = sum(float(c.paid_amount_aed or 0) for c in refined_claims)
        error_amount = sum(float(c.paid_amount_aed or 0) for c in refined_claims if c.status != "Validated")
        
        error_breakdown = {}
        amount_breakdown = {}
        
        for claim in refined_claims:
            etype = claim.error_type or "None"
            amount = float(claim.paid_amount_aed or 0)
            error_breakdown[etype] = error_breakdown.get(etype, 0) + 1
            amount_breakdown[etype] = amount_breakdown.get(etype, 0) + amount
        
        # Check if metrics exist (UPSERT logic)
        existing_metrics = db.query(ClaimMetrics).filter(ClaimMetrics.batch_id == batch_id).first()
        
        if existing_metrics:
            # Update existing metrics
            existing_metrics.total_claims = total_claims
            existing_metrics.validated_claims = validated_claims
            existing_metrics.error_claims = error_claims
            existing_metrics.total_amount = total_amount
            existing_metrics.error_amount = error_amount
            existing_metrics.error_breakdown = json.dumps(error_breakdown)
            existing_metrics.amount_breakdown = json.dumps(amount_breakdown)
            existing_metrics.calculated_at = datetime.utcnow()
        else:
            # Create new metrics
            metrics = ClaimMetrics(
                batch_id=batch_id,
                total_claims=total_claims,
                validated_claims=validated_claims,
                error_claims=error_claims,
                total_amount=total_amount,
                error_amount=error_amount,
                error_breakdown=json.dumps(error_breakdown),
                amount_breakdown=json.dumps(amount_breakdown)
            )
            db.add(metrics)
        
        db.commit()


claims_processor = ClaimsProcessor()
