# Qdrant Cloud (vector DB) se async connection banane ke liye client import kiya
from qdrant_client import AsyncQdrantClient

# SQLAlchemy ke async tools:
# - AsyncSession: DB queries async chalane ke liye
# - async_sessionmaker: har API request ke liye naya session factory banane ke liye
# - create_async_engine: Neon Postgres ke saath main connection pool banane ke liye
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# DeclarativeBase: isi se inherit karke hum apne SQL tables (Customer, Transaction, Alert) banayenge
from sqlalchemy.orm import DeclarativeBase

# config.py se settings object import kiya jisme .env ke URLs aur API keys stored hain
from app.core.config import settings

# Engine = Neon Postgres ke saath main connection pool (server start hote hi ready rehta hai)
# - async_database_url: postgresql+asyncpg:// format mein Neon URL
# - echo: agar APP_DEBUG=True ho toh terminal mein saari SQL queries print karega
# - pool_pre_ping=True: query chalane se pehle check karta hai connection zinda hai ya nahi (Neon idle hone par connection close kar deta hai, isliye zaroori hai)
# - connect_args={"ssl": True}: Neon bina SSL ke connect nahi hone deta, isliye SSL ON rakha hai
engine = create_async_engine(
    settings.async_database_url,
    echo=settings.APP_DEBUG,
    pool_pre_ping=True,
    connect_args={"ssl": True},
)

# Session factory: jab bhi koi API request aayegi, ye uske liye ek fresh DB session banayega
# expire_on_commit=False isliye rakha taaki commit ke baad bhi Python object ka data read kar sakein
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# Base class: future mein jitne bhi DB models (sql_models.py) banenge, sab isko inherit karenge
class Base(DeclarativeBase):
    pass


# Dependency function (FastAPI Depends() ke liye):
# Har API request par ek DB session open karta hai aur request khatam hote hi automatically close kar deta hai
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


# Qdrant Cloud client function:
# Jab PDF chunks save karne hon ya hybrid search chalana ho, tab ye Qdrant se connect karega
def get_qdrant_client() -> AsyncQdrantClient:
    return AsyncQdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API,
    )
