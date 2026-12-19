from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.core.database import Base, engine, get_qdrant_client
from app.models import sql_models  # noqa: F401  # Zaroori: models import karne se hi Base ko tables pata chalte hain
from app.api.v1.transactions import router as transactions_router
from app.api.v1.policies import router as policies_router
from app.api.v1.investigations import router as investigations_router
from prometheus_fastapi_instrumentator import Instrumentator

# Initialize the Instrumentator
instrumentator = Instrumentator()

# Add the Instrumentator to the FastAPI app

# Lifespan: server start aur stop hone par chalne wala code
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Neon Postgres mein 4 tables (customers, transactions, alerts, audit_logs) create karega agar nahi hain toh
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✅ Database tables created successfully.")
    
    get_qdrant_client()
    print("✅ Qdrant client initialized successfully.")
    yield
    # Shutdown: server band hone par DB connections cleanly close karega
    await engine.dispose()


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
instrumentator.instrument(app).expose(app)

# CORS Middleware: React (localhost:5173) ko FastAPI (localhost:8000) call karne ki permission deta hai
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Welcome to the FinSentinel API"}


app.include_router(transactions_router, prefix="/api/v1")
app.include_router(policies_router, prefix="/api/v1")
app.include_router(investigations_router, prefix="/api/v1")