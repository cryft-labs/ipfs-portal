"""
Cryft IPFS Portal — BSC Chain Reader
Reads staking data from the CryftStaking contract on Binance Smart Chain.
"""

from web3 import Web3

from config import settings

# ── Minimal ABI — only the view functions we need ──
STAKING_ABI = [
    {
        "inputs": [{"name": "user", "type": "address"}],
        "name": "getStakedAmount",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "user", "type": "address"}],
        "name": "getQuotaBytes",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "user", "type": "address"}],
        "name": "getStakeInfo",
        "outputs": [
            {"name": "amount", "type": "uint256"},
            {"name": "stakedAt", "type": "uint256"},
            {"name": "quotaBytes", "type": "uint256"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "user", "type": "address"}],
        "name": "canUnstake",
        "outputs": [{"name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "totalStaked",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "QUOTA_PER_TOKEN",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]


class BSCReader:
    """Reads CryftStaking contract state from BSC."""

    def __init__(self):
        self.w3 = Web3(Web3.HTTPProvider(settings.BSC_RPC_URL))
        if settings.CRYFT_STAKING_CONTRACT:
            self.contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(settings.CRYFT_STAKING_CONTRACT),
                abi=STAKING_ABI,
            )
        else:
            self.contract = None

    def is_connected(self) -> bool:
        """Check if BSC RPC is reachable."""
        try:
            return self.w3.is_connected()
        except Exception:
            return False

    def get_quota_bytes(self, address: str) -> int:
        """
        Get the pinning quota (in bytes) for a wallet address.
        Returns 0 if the contract isn't configured or the user has no stake.
        """
        if not self.contract:
            return 0
        try:
            addr = Web3.to_checksum_address(address)
            return self.contract.functions.getQuotaBytes(addr).call()
        except Exception:
            return 0

    def get_staked_amount(self, address: str) -> int:
        """Get raw staked amount in wei (18 decimals)."""
        if not self.contract:
            return 0
        try:
            addr = Web3.to_checksum_address(address)
            return self.contract.functions.getStakedAmount(addr).call()
        except Exception:
            return 0

    def get_stake_info(self, address: str) -> dict:
        """
        Get full stake info: amount, stakedAt timestamp, quotaBytes.
        Returns zeroes on failure.
        """
        if not self.contract:
            return {"amount": 0, "staked_at": 0, "quota_bytes": 0}
        try:
            addr = Web3.to_checksum_address(address)
            amount, staked_at, quota_bytes = self.contract.functions.getStakeInfo(addr).call()
            return {
                "amount": amount,
                "staked_at": staked_at,
                "quota_bytes": quota_bytes,
            }
        except Exception:
            return {"amount": 0, "staked_at": 0, "quota_bytes": 0}

    def get_staked_display(self, address: str) -> str:
        """Get staked amount formatted as human-readable CRYFT."""
        raw = self.get_staked_amount(address)
        return f"{raw / 1e18:.4f} CRYFT"


# Singleton
bsc_reader = BSCReader()
