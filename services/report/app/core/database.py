import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


# Database configuration per architecture spec
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://finsight:password@localhost:5432/finsight"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_database():
    """Database dependency for FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()