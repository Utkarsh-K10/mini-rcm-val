import json
import re
from typing import Dict, Any, List
import os


class StaticRuleEngine:
    def __init__(self):
        self.technical_rules = self._load_rules("technical")
        self.medical_rules = self._load_rules("medical")    
    def _load_rules(self, rule_type: str) -> Dict:
        try:
            rules_path = os.path.join(os.path.dirname(__file__), f"../rules/default_{rule_type}.json")
            with open(rules_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
    
    def evaluate_technical_rules(self, claim_data: Dict[str, Any]) -> Dict[str, Any]:
        errors = []
        requires_approval = False
        
        # Required fields check
        required_fields = [
            'encounter_type', 'service_date', 'national_id', 
            'member_id', 'facility_id', 'unique_id', 
            'service_code', 'paid_amount_aed'
        ]
        
        missing_fields = []
        for field in required_fields:
            if not claim_data.get(field) or str(claim_data.get(field)).strip() == "":
                missing_fields.append(field)
        
        if missing_fields:
            errors.append({
                "rule_id": "TECH_001",
                "message": f"Missing required fields: {', '.join(missing_fields)}"
            })
        
        # Service approval check
        service_code = claim_data.get('service_code', '')
        if service_code in self.technical_rules.get('services_requiring_approval', {}):
            if self.technical_rules['services_requiring_approval'][service_code]:
                requires_approval = True
        
        # Diagnosis approval check
        diagnosis_codes = claim_data.get('diagnosis_codes', '')
        if diagnosis_codes:
            for diag_code in diagnosis_codes.split(';'):
                diag_code = diag_code.strip()
                if diag_code in self.technical_rules.get('diagnosis_requiring_approval', {}):
                    if self.technical_rules['diagnosis_requiring_approval'][diag_code]:
                        requires_approval = True
        
        # Amount threshold check
        paid_amount = float(claim_data.get('paid_amount_aed', 0))
        threshold = self.technical_rules.get('amount_threshold', 250)
        if paid_amount > threshold:
            requires_approval = True
        
        # Check approval presence
        approval_number = claim_data.get('approval_number', '')
        has_approval = approval_number and approval_number.strip() != ""
        
        if requires_approval and not has_approval:
            errors.append({
                "rule_id": "TECH_002",
                "message": "Prior approval required but not provided"
            })
        
        # ID formatting validation
        id_errors = self._validate_id_formatting(claim_data)
        errors.extend(id_errors)
        
        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "requires_approval": requires_approval,
            "has_approval": has_approval
        }
    
    def evaluate_medical_rules(self, claim_data: Dict[str, Any]) -> Dict[str, Any]:
        errors = []
        
        encounter_type = claim_data.get('encounter_type', '')
        service_code = claim_data.get('service_code', '')
        facility_id = claim_data.get('facility_id', '')
        diagnosis_codes = claim_data.get('diagnosis_codes', '')
        
        # Encounter type validation
        if encounter_type and service_code:
            allowed_services = self.medical_rules.get('encounter_type_services', {}).get(encounter_type, [])
            if service_code not in allowed_services:
                errors.append({
                    "rule_id": "MED_001",
                    "message": f"Service {service_code} not allowed for {encounter_type} encounters"
                })
        
        # Facility type validation
        if facility_id in self.medical_rules.get('facility_registry', {}):
            facility_type = self.medical_rules['facility_registry'][facility_id]
            allowed_services = self.medical_rules.get('facility_type_services', {}).get(facility_type, [])
            
            if service_code not in allowed_services:
                errors.append({
                    "rule_id": "MED_002",
                    "message": f"Service {service_code} not available at {facility_type}"
                })
        
        # Diagnosis-service requirements
        if diagnosis_codes:
            diag_list = [d.strip() for d in diagnosis_codes.split(';')]
            
            for diag_code, required_services in self.medical_rules.get('diagnosis_service_requirements', {}).items():
                if service_code in required_services and diag_code not in diag_list:
                    errors.append({
                        "rule_id": "MED_003",
                        "message": f"Service {service_code} requires diagnosis {diag_code}"
                    })
        
        # Mutually exclusive diagnoses
        if diagnosis_codes:
            diag_list = [d.strip() for d in diagnosis_codes.split(';')]
            
            for exclusive_pair in self.medical_rules.get('mutually_exclusive_diagnoses', []):
                if len(set(exclusive_pair) & set(diag_list)) > 1:
                    errors.append({
                        "rule_id": "MED_004",
                        "message": f"Mutually exclusive diagnoses present: {' and '.join(exclusive_pair)}"
                    })
        
        return {
            "is_valid": len(errors) == 0,
            "errors": errors
        }
    
    def _validate_id_formatting(self, claim_data: Dict[str, Any]) -> List[Dict[str, str]]:
        errors = []
        
        # Unique ID format check
        unique_id = claim_data.get('unique_id', '')
        if unique_id:
            pattern = r'^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$'
            if not re.match(pattern, unique_id.upper()):
                errors.append({
                    "rule_id": "TECH_003",
                    "message": f"Invalid unique_id format: {unique_id}"
                })
        
        # Case validation for IDs
        for id_field in ['national_id', 'member_id', 'facility_id']:
            id_value = claim_data.get(id_field, '')
            if id_value and not re.match('^[A-Z0-9]+$', id_value):
                errors.append({
                    "rule_id": "TECH_004",
                    "message": f"{id_field} must be uppercase alphanumeric: {id_value}"
                })
        
        return errors
