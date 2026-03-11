# Cryft IPFS Portal — Project Handoff Prompt

## What This Is

A **token-gated IPFS pinning portal** for the Dakota Network. Users stake CRYFT (BEP-20) tokens on Binance Smart Chain to earn IPFS pinning quota, then authenticate via wallet signature to pin/unpin files through a FastAPI service that talks to a local Kubo (go-ipfs) node.

## Architecture

```
┌─────────────┐    stake CRYFT     ┌──────────────────┐
│  User Wallet │ ────────────────► │ CryftStaking.sol  │
│  (MetaMask)  │                   │ (BSC)             │
└──────┬───────┘                   └────────┬──────────┘
       │ EIP-191 sign                       │ read stake via web3
       ▼                                    ▼
┌──────────────────────────────────────────────────────┐
│              FastAPI Portal (Python)                  │
│  ┌──────────┐  ┌────────────┐  ┌──────────────────┐  │
│  │ auth.py  │  │ database.py│  │ bsc_reader.py    │  │
│  │ EIP-191  │  │ SQLAlchemy │  │ web3.py → BSC    │  │
│  └──────────┘  └────────────┘  └──────────────────┘  │
│  ┌──────────────────────────────────────────────────┐ │
│  │         ipfs_service.py (Kubo HTTP API)          │ │
│  └──────────────────────────────────────────────────┘ │
└──────────────────────┬───────────────────────────────┘
                       │ pin/unpin via localhost:5001
                       ▼
               ┌───────────────┐
               │  Kubo (IPFS)  │
               │  localhost    │
               └───────────────┘
```

## Files Created (Transfer These)

### Solidity — BSC Staking Contract

| Source Path | Repo Destination | Description |
|---|---|---|
| `Contracts/IPFSPortal/CryftStaking.sol` | `contracts/CryftStaking.sol` | Main staking contract. Users stake CRYFT BEP-20 tokens → get pinning quota (1 CRYFT = 1 GB). 7-day minimum lock. Owner can emergency-recover non-staked tokens. Emits `Staked`/`Unstaked` events. |
| `Contracts/IPFSPortal/Interfaces/ICryftStaking.sol` | `contracts/interfaces/ICryftStaking.sol` | Interface: `stake()`, `unstake()`, `getStakedAmount()`, `getQuotaBytes()`, `getStakeInfo()` |
| `Contracts/IPFSPortal/Interfaces/IERC20.sol` | `contracts/interfaces/IERC20.sol` | Minimal ERC-20 interface for CRYFT token interaction |

### Python — FastAPI Portal Service

| Source Path | Repo Destination | Description |
|---|---|---|
| `Tools/IPFSPortal/.env.example` | `.env.example` | Environment config template — BSC RPC, staking contract address, IPFS API URL, DB URL, session expiry, quota grace period, max upload size |
| `Tools/IPFSPortal/config.py` | `portal/config.py` | Settings loader — reads `.env` via `python-dotenv`, exposes typed `Settings` singleton |
| `Tools/IPFSPortal/database.py` | `portal/database.py` | SQLAlchemy models — `User` (PK=wallet address), `Pin` (CID, size, soft-delete), `Session` (bearer token, expiry). SQLite default, PostgreSQL-ready. Includes `init_db()` and FastAPI `get_db()` dependency |
| `Tools/IPFSPortal/auth.py` | `portal/auth.py` | EIP-191 wallet auth — `generate_challenge()` creates a nonce, `verify_signature()` recovers signer via `eth_account`, `create_session_token()` issues a bearer. Challenge-response with 5-minute expiry |
| `Tools/IPFSPortal/bsc_reader.py` | `portal/bsc_reader.py` | BSC chain reader — reads `CryftStaking` contract state via `web3.py` over BSC RPC. Methods: `get_quota_bytes()`, `get_staked_amount()`, `get_stake_info()`. Gracefully returns 0 if contract not configured |
| `Tools/IPFSPortal/ipfs_service.py` | `portal/ipfs_service.py` | Async Kubo HTTP API wrapper using `httpx` — `add_and_pin()` (upload + pin), `pin_cid()` (pin existing), `unpin()`, `stat()`, `ls()`, `list_pins()`, `add_directory()` (recursively add folder). Enforces max upload size |

## What Still Needs To Be Built

The following components were planned but not yet implemented:

### 1. `main.py` — FastAPI Application Entry Point
```
POST /auth/challenge      → generate_challenge(address) → return nonce + message to sign
POST /auth/login           → verify_signature() → create session → return bearer token
POST /auth/logout          → revoke session

POST /pin/upload           → auth required → check quota via bsc_reader → ipfs add+pin → record in DB
POST /pin/by-cid           → auth required → check quota → pin existing CID → record in DB
DELETE /pin/{cid}          → auth required → unpin → soft-delete in DB → update user total
GET  /pin/list             → auth required → return user's active pins
GET  /pin/{cid}/stat       → auth required → return pin details

GET  /quota                → auth required → return { quota_bytes (from BSC), used_bytes (from DB), remaining }
GET  /health               → return IPFS node status + BSC connection status
```

### 2. Auth Middleware
- `get_current_user()` FastAPI dependency that extracts `Authorization: Bearer <token>`, looks up the session in DB, validates expiry, returns the user address
- Applied to all `/pin/*` and `/quota` routes

### 3. Quota Enforcement Logic
- Before every pin: `bsc_reader.get_quota_bytes(address)` → compare to `user.total_bytes_pinned + new_file_size`
- If over quota: reject with 403 + message showing how much more CRYFT to stake
- Background task: periodically check all users' quotas, flag over-quota pins after `QUOTA_GRACE_PERIOD_HOURS`

### 4. `requirements.txt`
```
fastapi>=0.104.0
uvicorn[standard]>=0.24.0
sqlalchemy>=2.0.0
python-dotenv>=1.0.0
web3>=6.11.0
eth-account>=0.10.0
httpx>=0.25.0
pydantic>=2.5.0
```

### 5. Garbage Collection Service (Optional)
- Scheduled task (cron or background thread) that unpins files for users whose quota dropped below usage (they unstaked)
- Respects `QUOTA_GRACE_PERIOD_HOURS` before actually unpinning

### 6. Frontend (Optional)
- Simple web UI or CLI tool for wallet connect → stake status → upload → browse pins

## Quota Model

| Staked | Quota |
|---|---|
| 1 CRYFT | 1 GB |
| 5 CRYFT | 5 GB |
| 10 CRYFT | 10 GB |
| 100 CRYFT | 100 GB |

Computed on-chain: `quotaBytes = (stakedAmount * 1_073_741_824) / 1e18`

The portal reads this from BSC in real-time (no caching layer yet — could add Redis).

## Staking Contract Details

- **Chain**: Binance Smart Chain (BEP-20)
- **Token**: CRYFT (already deployed, address provided via `.env`)
- **Lock**: 7-day minimum after each `stake()` call before `unstake()` is allowed
- **Admin**: Owner can `transferOwnership()` and `emergencyRecoverToken()` (only excess above `totalStaked`)
- **Compiler**: Solidity ^0.8.20

## Auth Flow

```
1. Frontend:  GET /auth/challenge?address=0xAbc...
   Portal:    Returns { nonce: "a1b2c3...", message: "Cryft IPFS Portal Login\n..." }

2. Frontend:  User signs `message` with MetaMask (personal_sign / EIP-191)

3. Frontend:  POST /auth/login { address: "0xAbc...", signature: "0x..." }
   Portal:    Recovers signer from signature, verifies match
              Creates DB session (random 64-char hex token, 24h expiry)
              Returns { token: "abc123...", expires_at: "..." }

4. Frontend:  POST /pin/upload  (Authorization: Bearer abc123...)
   Portal:    Validates session → checks BSC quota → pins to IPFS → records in DB
```

## Prerequisites

- **Kubo (go-ipfs)** running locally with API on port 5001
- **CRYFT token** deployed on BSC (address goes in `.env`)
- **CryftStaking contract** deployed on BSC (address goes in `.env`)
- **Python 3.11+** with venv

## Suggested Repo Structure

```
cryft-ipfs-portal/
├── README.md
├── LICENSE
├── .env.example
├── .gitignore
├── requirements.txt
├── contracts/
│   ├── CryftStaking.sol
│   └── interfaces/
│       ├── ICryftStaking.sol
│       └── IERC20.sol
├── portal/
│   ├── __init__.py
│   ├── main.py              ← TO BUILD
│   ├── config.py
│   ├── auth.py
│   ├── database.py
│   ├── bsc_reader.py
│   ├── ipfs_service.py
│   └── middleware.py        ← TO BUILD
└── tests/
    ├── test_auth.py
    ├── test_quota.py
    └── test_ipfs.py
```
