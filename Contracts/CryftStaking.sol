// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// ╔═══════════════════════════════════════════════════════════╗
// ║                    CryftStaking                           ║
// ║  BSC contract — stake CRYFT tokens to earn IPFS           ║
// ║  pinning quota on the Dakota Network IPFS portal.         ║
// ║                                                           ║
// ║  Quota model:                                             ║
// ║    1 CRYFT staked = QUOTA_PER_TOKEN bytes of pinning      ║
// ║    Quota is checked off-chain by the portal API.          ║
// ║    Unstaking reduces quota; pins exceeding quota are       ║
// ║    subject to garbage collection after a grace period.    ║
// ║                                                           ║
// ║  Token: CRYFT (BEP-20) on Binance Smart Chain            ║
// ╚═══════════════════════════════════════════════════════════╝

import {IERC20} from "./Interfaces/IERC20.sol";
import {ICryftStaking} from "./Interfaces/ICryftStaking.sol";

contract CryftStaking is ICryftStaking {

    // ════════════════════════════════════════════════════
    //                    CONSTANTS
    // ════════════════════════════════════════════════════

    /// @notice CRYFT token on BSC
    IERC20 public immutable cryftToken;

    /// @notice Bytes of IPFS pinning quota granted per 1 CRYFT staked (18 decimals).
    ///         Default: 1 CRYFT = 1 GB = 1_073_741_824 bytes
    uint256 public constant QUOTA_PER_TOKEN = 1_073_741_824;

    /// @notice Minimum staking period before unstaking is allowed (seconds).
    uint256 public constant MIN_STAKE_DURATION = 7 days;

    // ════════════════════════════════════════════════════
    //                      STATE
    // ════════════════════════════════════════════════════

    struct StakeInfo {
        uint256 amount;          // Total CRYFT staked (18 decimals)
        uint256 stakedAt;        // Timestamp of last stake action
        uint256 quotaBytes;      // Computed pinning quota in bytes
    }

    /// @notice Per-user staking data
    mapping(address => StakeInfo) public stakes;

    /// @notice Total CRYFT locked in this contract
    uint256 public totalStaked;

    /// @notice Contract owner (for emergency admin functions)
    address public owner;

    // ════════════════════════════════════════════════════
    //                     EVENTS
    // ════════════════════════════════════════════════════

    event Staked(address indexed user, uint256 amount, uint256 newQuotaBytes);
    event Unstaked(address indexed user, uint256 amount, uint256 newQuotaBytes);
    event OwnershipTransferred(address indexed previousOwner, address indexed newOwner);

    // ════════════════════════════════════════════════════
    //                    ERRORS
    // ════════════════════════════════════════════════════

    error ZeroAmount();
    error InsufficientStake();
    error StakeLockActive(uint256 unlockTime);
    error TransferFailed();
    error NotOwner();

    // ════════════════════════════════════════════════════
    //                   MODIFIERS
    // ════════════════════════════════════════════════════

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    // ════════════════════════════════════════════════════
    //                  CONSTRUCTOR
    // ════════════════════════════════════════════════════

    /// @param _cryftToken Address of the CRYFT BEP-20 token on BSC
    constructor(address _cryftToken) {
        cryftToken = IERC20(_cryftToken);
        owner = msg.sender;
        emit OwnershipTransferred(address(0), msg.sender);
    }

    // ════════════════════════════════════════════════════
    //                 STAKING FUNCTIONS
    // ════════════════════════════════════════════════════

    /// @notice Stake CRYFT tokens to earn IPFS pinning quota.
    ///         Caller must approve this contract for `amount` first.
    /// @param amount Amount of CRYFT to stake (18 decimals)
    function stake(uint256 amount) external override {
        if (amount == 0) revert ZeroAmount();

        bool success = cryftToken.transferFrom(msg.sender, address(this), amount);
        if (!success) revert TransferFailed();

        StakeInfo storage info = stakes[msg.sender];
        info.amount += amount;
        info.stakedAt = block.timestamp;
        info.quotaBytes = _calculateQuota(info.amount);

        totalStaked += amount;

        emit Staked(msg.sender, amount, info.quotaBytes);
    }

    /// @notice Unstake CRYFT tokens. Must wait MIN_STAKE_DURATION after last stake.
    /// @param amount Amount of CRYFT to unstake (18 decimals)
    function unstake(uint256 amount) external override {
        if (amount == 0) revert ZeroAmount();

        StakeInfo storage info = stakes[msg.sender];
        if (info.amount < amount) revert InsufficientStake();

        uint256 unlockTime = info.stakedAt + MIN_STAKE_DURATION;
        if (block.timestamp < unlockTime) revert StakeLockActive(unlockTime);

        info.amount -= amount;
        info.quotaBytes = _calculateQuota(info.amount);

        totalStaked -= amount;

        bool success = cryftToken.transfer(msg.sender, amount);
        if (!success) revert TransferFailed();

        emit Unstaked(msg.sender, amount, info.quotaBytes);
    }

    // ════════════════════════════════════════════════════
    //                  VIEW FUNCTIONS
    // ════════════════════════════════════════════════════

    /// @notice Get the staked amount for a user
    function getStakedAmount(address user) external view override returns (uint256) {
        return stakes[user].amount;
    }

    /// @notice Get the pinning quota in bytes for a user
    function getQuotaBytes(address user) external view override returns (uint256) {
        return stakes[user].quotaBytes;
    }

    /// @notice Get full stake info for a user
    function getStakeInfo(address user) external view override returns (
        uint256 amount,
        uint256 stakedAt,
        uint256 quotaBytes
    ) {
        StakeInfo memory info = stakes[user];
        return (info.amount, info.stakedAt, info.quotaBytes);
    }

    /// @notice Check if a user can currently unstake
    function canUnstake(address user) external view returns (bool) {
        StakeInfo memory info = stakes[user];
        if (info.amount == 0) return false;
        return block.timestamp >= info.stakedAt + MIN_STAKE_DURATION;
    }

    // ════════════════════════════════════════════════════
    //                  ADMIN FUNCTIONS
    // ════════════════════════════════════════════════════

    /// @notice Transfer ownership of the contract
    function transferOwnership(address newOwner) external onlyOwner {
        emit OwnershipTransferred(owner, newOwner);
        owner = newOwner;
    }

    /// @notice Emergency: recover tokens accidentally sent to this contract.
    ///         Cannot withdraw staked CRYFT — only excess or other tokens.
    function emergencyRecoverToken(IERC20 token, uint256 amount) external onlyOwner {
        if (address(token) == address(cryftToken)) {
            // Only allow recovering excess above totalStaked
            uint256 balance = cryftToken.balanceOf(address(this));
            require(balance - totalStaked >= amount, "Cannot withdraw staked tokens");
        }
        bool success = token.transfer(owner, amount);
        if (!success) revert TransferFailed();
    }

    // ════════════════════════════════════════════════════
    //                INTERNAL FUNCTIONS
    // ════════════════════════════════════════════════════

    /// @dev Calculate pinning quota from staked amount.
    ///      amount is in 18-decimal CRYFT.
    ///      1e18 (1 CRYFT) = QUOTA_PER_TOKEN bytes.
    function _calculateQuota(uint256 amount) internal pure returns (uint256) {
        return (amount * QUOTA_PER_TOKEN) / 1e18;
    }
}
