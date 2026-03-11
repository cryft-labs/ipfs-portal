"""
Cryft IPFS Portal — Database Models
SQLite/PostgreSQL models for tracking pinned content and quota usage.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Integer, BigInteger, DateTime, Boolean, ForeignKey,
    create_engine, Index
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from config import settings

Base = declarative_base()


class User(Base):
    """Registered portal user (identified by BSC wallet address)."""
    __tablename__ = "users"

    address = Column(String(42), primary_key=True)          # 0x-prefixed checksummed
    first_seen = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    total_bytes_pinned = Column(BigInteger, default=0)       # Running total of pinned bytes

    pins = relationship("Pin", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")


class Pin(Base):
    """A file pinned through the portal."""
    __tablename__ = "pins"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cid = Column(String(128), nullable=False, index=True)    # IPFS CID (v0 or v1)
    user_address = Column(String(42), ForeignKey("users.address"), nullable=False)
    filename = Column(String(512), nullable=True)            # Original filename if provided
    size_bytes = Column(BigInteger, nullable=False)           # File size in bytes
    pinned_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    unpinned = Column(Boolean, default=False)                 # Soft-delete flag
    unpinned_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="pins")

    __table_args__ = (
        Index("ix_pins_user_active", "user_address", "unpinned"),
    )


class Session(Base):
    """Auth session — user signs EIP-191 message to get a bearer token."""
    __tablename__ = "sessions"

    token = Column(String(64), primary_key=True)             # Random hex token
    user_address = Column(String(42), ForeignKey("users.address"), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, default=False)

    user = relationship("User", back_populates="sessions")


# ── Engine & Session Factory ──

engine = create_engine(
    settings.DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db():
    """Create all tables if they don't exist."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency — yields a DB session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
