"""
Cryft IPFS Portal — Wallet Authentication
EIP-191 signature verification for login.
Flow:
  1. Client requests a challenge nonce:  GET /auth/challenge?address=0x...
  2. Client signs the message with their wallet (MetaMask, etc.)
  3. Client sends signature:  POST /auth/login { address, signature }
  4. Server verifies signature → issues a bearer token
  5. All subsequent API calls include:  Authorization: Bearer <token>
"""

import os
import secrets
from datetime import datetime, timedelta, timezone

from eth_account.messages import encode_defunct
from web3 import Web3

from config import settings

# ── In-memory challenge store (short-lived) ──
# Maps address → { nonce, expires_at }
_challenges: dict[str, dict] = {}


def generate_challenge(address: str) -> str:
    """Generate a random nonce for the user to sign."""
    address = Web3.to_checksum_address(address)
    nonce = secrets.token_hex(16)
    _challenges[address.lower()] = {
        "nonce": nonce,
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    return nonce


def build_sign_message(address: str, nonce: str) -> str:
    """Build the human-readable message the user signs."""
    return (
        f"Cryft IPFS Portal Login\n"
        f"Address: {address}\n"
        f"Nonce: {nonce}\n"
        f"This signature grants access to the pinning service."
    )


def verify_signature(address: str, signature: str) -> bool:
    """
    Verify an EIP-191 personal_sign signature against the stored challenge.
    Returns True if the signature is valid and the challenge hasn't expired.
    """
    address = Web3.to_checksum_address(address)
    key = address.lower()

    challenge = _challenges.get(key)
    if not challenge:
        return False

    # Check expiry
    if datetime.now(timezone.utc) > challenge["expires_at"]:
        _challenges.pop(key, None)
        return False

    nonce = challenge["nonce"]
    message_text = build_sign_message(address, nonce)
    message = encode_defunct(text=message_text)

    try:
        w3 = Web3()
        recovered = w3.eth.account.recover_message(message, signature=signature)
        valid = recovered.lower() == address.lower()
    except Exception:
        valid = False

    # Consume the challenge regardless of result
    _challenges.pop(key, None)
    return valid


def create_session_token() -> str:
    """Generate a cryptographically secure session token."""
    return secrets.token_hex(32)


def get_session_expiry() -> datetime:
    """Calculate session expiry timestamp."""
    return datetime.now(timezone.utc) + timedelta(hours=settings.SESSION_EXPIRY_HOURS)
