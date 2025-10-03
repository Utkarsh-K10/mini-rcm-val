from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session
import pandas as pd
import uuid

from ..routes.auth import get_current_user
from ..database import get_db, Claim, ValidationJob
from ..models import JobStatus
from ..pipeline.processor import claims_processor

router = APIRouter(prefix="/upload", tags=["upload"])



# def parse_technical_rules_pdf(pdf_content: bytes) -> dict:
#     """Parse technical rules PDF and extract structured rules"""
#     pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_content))
#     text = ""
#     for page in pdf_reader.pages:
#         text += page.extract_text()
    
#     # Extract approval required services
#     approval_services = re.findall(r'(SRV\d{4})\s+.*?\s+YES', text, re.IGNORECASE)
    
#     # Extract diagnosis codes requiring approval
#     approval_diagnoses = re.findall(r'([A-Z]\d{2}\.\d+)\s+.*?\s+YES', text, re.IGNORECASE)
    
#     # Extract paid amount threshold
#     threshold_match = re.search(r'paid amount.*?(\d+)', text, re.IGNORECASE)
#     threshold = float(threshold_match.group(1)) if threshold_match else 250.0
    
#     return {
#         "approval_required_services": approval_services,
#         "approval_required_diagnoses": approval_diagnoses,
#         "paid_amount_threshold": threshold,
#         "id_formats": {
#             'national_id': r'^[A-Z0-9]{8}$',
#             'member_id': r'^[A-Z0-9]{8}$',
#             'facility_id': r'^[A-Z0-9]{8}$',
#             'unique_id': r'^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$'
#         }
#     }

# def parse_medical_rules_pdf(pdf_content: bytes) -> dict:
#     """Parse medical rules PDF and extract structured rules"""
#     pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_content))
#     text = ""
#     for page in pdf_reader.pages:
#         text += page.extract_text()
    
#     # Extract inpatient services
#     inpatient_services = re.findall(r'(SRV\d{4})\s+.*?(?:Major Surgery|ICU|Inpatient)', text)
    
#     # Extract outpatient services
#     outpatient_services = re.findall(r'(SRV\d{4})\s+(?:ECG|Flu|Lab|X-Ray|HbA1c|Ultrasono|Dialysis|Cardiac)', text)
    
#     # Extract mutually exclusive diagnoses
#     exclusive_pairs = [
#         ["R73.03", "E11.9"],
#         ["E66.9", "E66.3"],
#         ["R51", "G43.9"]
#     ]
    
#     return {
#         "allowed_encounter_types": ["INPATIENT", "OUTPATIENT", "EMERGENCY"],
#         "encounter_type_services": {
#             "INPATIENT": list(set(inpatient_services)) or ["SRV1001", "SRV1002", "SRV1003"],
#             "OUTPATIENT": list(set(outpatient_services)) or ["SRV2001", "SRV2002", "SRV2003", "SRV2004"]
#         },
#         "mutually_exclusive_diagnoses": exclusive_pairs
#     }
@router.post("/claims", response_model=JobStatus)
async def upload_claims(
    background_tasks: BackgroundTasks,
    claims_file: UploadFile = File(...),
    # technical_rules: UploadFile = File(None),
    # medical_rules: UploadFile = File(None),
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)  # ✅ Use SQLAlchemy session
):
    """
    Upload claims file and optional rule files, validate presence of claim ID,
    and start asynchronous processing pipeline
    """
    
    if not claims_file.filename.endswith(('.xlsx', '.csv')):
        raise HTTPException(status_code=400, detail="Claims file must be Excel or CSV")
    
    try:
        batch_id = str(uuid.uuid4())
        
        # Parse technical rules PDF if provided
        # tech_rules_data = None
        # if technical_rules and technical_rules.filename.endswith('.pdf'):
        #     tech_pdf_content = await technical_rules.read()
        #     tech_rules_data = parse_technical_rules_pdf(tech_pdf_content)
        
        # # Parse medical rules PDF if provided
        # med_rules_data = None
        # if medical_rules and medical_rules.filename.endswith('.pdf'):
        #     med_pdf_content = await medical_rules.read()
        #     med_rules_data = parse_medical_rules_pdf(med_pdf_content)
        
        
        # Read file into DataFrame
        if claims_file.filename.endswith('.xlsx'):
            df = pd.read_excel(claims_file.file)
        else:
            df = pd.read_csv(claims_file.file)
        
        # Detect claim ID column case-insensitively
        claim_id_column = None
        for col in df.columns:
            if col.strip().lower() in ['claimid', 'claim_id']:
                claim_id_column = col
                break
        
        if not claim_id_column:
            raise HTTPException(
                status_code=400,
                detail="No 'claimid' or 'claim_id' column found in claims file."
            )
        
        # Define required columns
        required_columns = [
            claim_id_column,
            'encounter_type',
            'service_date',
            'national_id',
            'member_id',
            'facility_id',
            'unique_id',
            'diagnosis_codes',
            'service_code',
            'paid_amount_aed',
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required columns: {', '.join(missing_columns)}"
            )
        
        # Create Claim objects using SQLAlchemy ORM
        claims_list = []
        for _, row in df.iterrows():
            claim = Claim(
                batch_id=batch_id,
                claim_id=str(row.get(claim_id_column, '')).strip(),
                encounter_type=str(row.get('encounter_type', '')).strip(),
                service_date=str(row.get('service_date', '')).strip(),
                national_id=str(row.get('national_id', '')).strip(),
                member_id=str(row.get('member_id', '')).strip(),
                facility_id=str(row.get('facility_id', '')).strip(),
                unique_id=str(row.get('unique_id', '')).strip(),
                diagnosis_codes=str(row.get('diagnosis_codes', '')).strip(),
                approval_number=str(row.get('approval_number', '') if pd.notna(row.get('approval_number')) else '').strip(),
                service_code=str(row.get('service_code', '')).strip(),
                paid_amount_aed=float(row.get('paid_amount_aed', 0)),
                status="pending",
                error_type="None",
                error_explanation="",
                recommended_action="",
                requires_approval=False,
                has_prior_approval=False
            )
            claims_list.append(claim)
        
        # Bulk insert claims
        db.bulk_save_objects(claims_list)
        db.commit()
        
        # Create validation job
        job = ValidationJob(
            batch_id=batch_id,
            status="pending",
            total_claims=len(claims_list),
            processed_claims=0
        )
        db.add(job)
        db.commit()
        
        # Start background processing
        background_tasks.add_task(claims_processor.process_claims_batch, batch_id)
        
        return JobStatus(
            batch_id=batch_id,
            status="pending",
            total_claims=len(claims_list),
            processed_claims=0,
            progress_percent=0.0
        )
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")
