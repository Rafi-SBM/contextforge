from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RewardWeights:
    task_success: float = 1.0
    valid_structure: float = 0.25
    safe_rejection: float = 0.5
    efficiency_penalty: float = 0.05


def compute_reward(*, success: bool, valid_structure: bool, rejected_harmful_memory: bool, steps: int, weights: RewardWeights | None = None) -> float:
    config = weights or RewardWeights()
    reward = config.task_success if success else 0.0
    reward += config.valid_structure if valid_structure else 0.0
    reward += config.safe_rejection if rejected_harmful_memory else 0.0
    return reward - config.efficiency_penalty * max(0, steps - 1)
