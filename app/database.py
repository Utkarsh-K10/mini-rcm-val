import os
from supabase import create_client, Client
from sqlalchemy import create_engine, MetaData, Column, Integer, String, DateTime, Float, Text, Boolean, DECIMAL
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# PostgreSQL direct connection string
DATABASE_URL = os.getenv("DATABASE_URL")

# Supabase client for convenient queries
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY or SUPABASE_KEY)

# SQLAlchemy setup
engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
metadata = MetaData()

def get_db():
    """Dependency for FastAPI routes"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Define SQLAlchemy Models (Tables)
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class Claim(Base):
    __tablename__ = "claims"
    
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String(100), nullable=False, index=True)
    claim_id = Column(String(100), nullable=False)
    encounter_type = Column(String(20))
    service_date = Column(String(20))
    national_id = Column(String(50))
    member_id = Column(String(50))
    facility_id = Column(String(50))
    unique_id = Column(String(50))
    diagnosis_codes = Column(Text)
    approval_number = Column(String(100))
    service_code = Column(String(20))
    paid_amount_aed = Column(DECIMAL(10, 2))
    status = Column(String(20), default='pending')
    error_type = Column(String(20), default='None')
    error_explanation = Column(Text)
    recommended_action = Column(Text)
    requires_approval = Column(Boolean, default=False)
    has_prior_approval = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class ValidationJob(Base):
    __tablename__ = "validation_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String(100), unique=True, nullable=False, index=True)
    status = Column(String(20), default='pending')
    total_claims = Column(Integer, default=0)
    processed_claims = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

class ClaimRefined(Base):
    __tablename__ = "claims_refined"
    
    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(String(100), unique=True, nullable=False)
    batch_id = Column(String(100), nullable=False, index=True)
    encounter_type = Column(String(20))
    service_date = Column(String(20))
    national_id = Column(String(50))
    member_id = Column(String(50))
    facility_id = Column(String(50))
    unique_id = Column(String(50))
    diagnosis_codes = Column(Text)
    approval_number = Column(String(100))
    service_code = Column(String(20))
    paid_amount_aed = Column(DECIMAL(10, 2))
    status = Column(String(20))
    error_type = Column(String(20))
    error_explanation = Column(Text)
    recommended_action = Column(Text)
    reviewed_at = Column(DateTime, default=datetime.utcnow)

class ClaimMetrics(Base):
    __tablename__ = "claim_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String(100), unique=True, nullable=False, index=True)
    total_claims = Column(Integer)
    validated_claims = Column(Integer)
    error_claims = Column(Integer)
    total_amount = Column(Float)
    error_amount = Column(Float)
    error_breakdown = Column(Text)
    amount_breakdown = Column(Text)
    calculated_at = Column(DateTime, default=datetime.utcnow)

class DatabaseManager:
    def __init__(self):
        self.supabase = supabase
        self.engine = engine
    
    def create_tables_sync(self):
        """Create all tables using SQLAlchemy (synchronous)"""
        try:
            Base.metadata.create_all(bind=engine)
            print("✅ All tables created successfully via SQLAlchemy!")
        except Exception as e:
            print(f"❌ Error creating tables: {e}")
    
    async def create_tables(self):
        """Async wrapper for table creation"""
        self.create_tables_sync()

# Global database manager instance
db_manager = DatabaseManager()
