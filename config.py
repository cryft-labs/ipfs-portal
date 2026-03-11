"""
Cryft IPFS Portal — Configuration
Loads settings from .env file and environment variables.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from portal directory
_env_path = Path(__file__).parent / ".env"
if _env_path.exists():
    load_dotenv(_env_path)


class Settings:
    """Portal configuration — reads from environment / .env"""

    # ── BSC ──
    BSC_RPC_URL: str = os.getenv("BSC_RPC_URL", "https://bsc-dataseed.binance.org/")
    CRYFT_STAKING_CONTRACT: str = os.getenv("CRYFT_STAKING_CONTRACT", "")

    # ── IPFS Kubo ──
    IPFS_API_URL: str = os.getenv("IPFS_API_URL", "http://127.0.0.1:5001")
    IPFS_GATEWAY_URL: str = os.getenv("IPFS_GATEWAY_URL", "http://127.0.0.1:8080")

    # ── Portal ──
    PORTAL_HOST: str = os.getenv("PORTAL_HOST", "0.0.0.0")
    PORTAL_PORT: int = int(os.getenv("PORTAL_PORT", "8888"))

    # ── Database ──
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./ipfs_portal.db")

    # ── Auth ──
    SESSION_EXPIRY_HOURS: int = int(os.getenv("SESSION_EXPIRY_HOURS", "24"))

    # ── Quota ──
    QUOTA_GRACE_PERIOD_HOURS: int = int(os.getenv("QUOTA_GRACE_PERIOD_HOURS", "72"))
    MAX_UPLOAD_SIZE: int = int(os.getenv("MAX_UPLOAD_SIZE", str(100 * 1024 * 1024)))  # 100MB


settings = Settings()
