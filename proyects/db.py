from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os

# La DATABASE_URL debe estar definida como variable de entorno
# Ejemplo: postgresql+psycopg2://cognibot:cognibot2025@postgres:5432/cognibot_db
DATABASE_URL = os.environ["DATABASE_URL"]

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,     # Reconexión automática si la conexión cae
    pool_size=10,
    max_overflow=20,
    echo=os.environ.get("DEBUG", "False").lower() == "true",
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
