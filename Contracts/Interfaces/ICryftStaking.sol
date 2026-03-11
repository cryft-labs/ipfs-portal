// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title ICryftStaking
/// @notice Interface for the CRYFT staking contract that gates IPFS pinning access.
interface ICryftStaking {
    /// @notice Stake CRYFT tokens to earn pinning quota
    function stake(uint256 amount) external;

    /// @notice Unstake CRYFT tokens (subject to lock period)
    function unstake(uint256 amount) external;

    /// @notice Get the staked amount for a user (18 decimals)
    function getStakedAmount(address user) external view returns (uint256);

    /// @notice Get the pinning quota in bytes for a user
    function getQuotaBytes(address user) external view returns (uint256);

    /// @notice Get full stake info for a user
    function getStakeInfo(address user) external view returns (
        uint256 amount,
        uint256 stakedAt,
        uint256 quotaBytes
    );
}
