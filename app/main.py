from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os

from .database import db_manager
from .routes import auth, upload, claims, metrics, admin

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create all tables
    print("🚀 Starting up application...")
    await db_manager.create_tables()
    
    # Refresh Supabase schema cache (optional - only if using Supabase REST API)
    try:
        # This forces PostgREST to reload the schema
        db_manager.supabase.rpc('reload_schema_cache', {}).execute()
        print("✅ Supabase schema cache refreshed")
    except Exception as e:
        print(f"⚠️  Schema cache refresh not available (this is OK): {e}")
    
    yield
    
    # Shutdown
    print("👋 Shutting down application...")

app = FastAPI(
    title="Mini RCM Validation Engine",
    description="Claims validation system with technical and medical rule evaluation",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(claims.router)
app.include_router(metrics.router)
app.include_router(admin.router)

@app.get("/")
async def root():
    return {
        "message": "Mini RCM Validation Engine API",
        "status": "running",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "database": "connected"
    }
