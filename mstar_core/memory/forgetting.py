"""
MSTAR Pro v3.0 - 可解释遗忘机制
每个遗忘决策都附带人类可读的原因
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, List, Dict, Optional
from datetime import datetime


@dataclass
class ForgetCandidate:
    program_id: str
    name: str
    fitness_score: float
    age_days: int
    last_used: str
    failure_rate: float
    success_count: int
    total_attempts: int
    lineage_depth: int
    strategy: str


@dataclass
class ForgetDecision:
    strategy: str
    program_id: str
    explanation: str
    reasons: List[str]
    confidence: float
    timestamp: str


class ForgettingMechanism:
    """
    MSTAR Pro v3.0 智能遗忘 + 可解释性
    4种策略：keep/archive/merge/delete
    """

    def __init__(self, fitness_tracker, config: Optional[Dict] = None):
        self.fitness_tracker = fitness_tracker
        self.config = config or {}
        self.archive_threshold = self.config.get('archive_threshold', 0.25)
        self.merge_threshold = self.config.get('merge_threshold', 0.15)
        self.delete_threshold = self.config.get('delete_threshold', 0.08)

    def decide(self, candidate: ForgetCandidate) -> Tuple[str, str]:
        forget_score = self._calculate_forget_score(candidate)
        strategy = self._determine_strategy(forget_score, candidate)
        explanation = self._generate_explanation(strategy, forget_score, candidate)
        return strategy, explanation

    def decide_detailed(self, candidate: ForgetCandidate) -> ForgetDecision:
        strategy, explanation = self.decide(candidate)
        return ForgetDecision(
            strategy=strategy,
            program_id=candidate.program_id,
            explanation=explanation,
            reasons=self._get_decision_reasons(candidate),
            confidence=self._calculate_confidence(candidate),
            timestamp=datetime.now().isoformat(),
        )

    def _calculate_forget_score(self, candidate: ForgetCandidate) -> float:
        fitness_component = candidate.fitness_score
        recency_component = 1.0 - min(candidate.age_days / 90.0, 1.0)
        quality_component = candidate.success_count / candidate.total_attempts if candidate.total_attempts > 0 else 0.5
        return fitness_component * 0.4 + recency_component * 0.3 + quality_component * 0.3

    def _determine_strategy(self, forget_score: float, candidate: ForgetCandidate) -> str:
        if candidate.lineage_depth > 10:
            return "archive"
        if forget_score >= self.archive_threshold:
            return "keep"
        elif forget_score >= self.merge_threshold:
            return "archive"
        elif forget_score >= self.delete_threshold:
            return "merge"
        return "delete"

    def _generate_explanation(self, strategy: str, forget_score: float, candidate: ForgetCandidate) -> str:
        reasons = []
        if strategy == "keep":
            reasons.append(f"高适应度 ({candidate.fitness_score:.3f})")
        elif strategy == "archive":
            reasons.append(f"中等适应度 ({candidate.fitness_score:.3f})")
            reasons.append(f"较久未使用 ({candidate.age_days}天)")
        elif strategy == "merge":
            reasons.append(f"低适应度 ({candidate.fitness_score:.3f})")
            reasons.append(f"高失败率 ({candidate.failure_rate:.1%})")
        elif strategy == "delete":
            reasons.append(f"极低适应度 ({candidate.fitness_score:.3f})")
            reasons.append(f"长期未使用 ({candidate.age_days}天)")
        return f"建议 {strategy}: " + ", ".join(reasons)

    def _get_decision_reasons(self, candidate: ForgetCandidate) -> List[str]:
        reasons = []
        if candidate.fitness_score < 0.2:
            reasons.append(f"极低适应度 ({candidate.fitness_score:.3f})")
        elif candidate.fitness_score < 0.4:
            reasons.append(f"低适应度 ({candidate.fitness_score:.3f})")
        if candidate.age_days > 30:
            reasons.append(f"长期未使用 ({candidate.age_days}天)")
        if candidate.failure_rate > 0.5:
            reasons.append(f"高失败率 ({candidate.failure_rate:.1%})")
        if candidate.lineage_depth > 10:
            reasons.append(f"血缘深度过高 ({candidate.lineage_depth})")
        return reasons

    def _calculate_confidence(self, candidate: ForgetCandidate) -> float:
        confidence = 0.5
        if candidate.total_attempts > 10:
            confidence += 0.2
        if candidate.age_days > 7:
            confidence += 0.1
        if candidate.fitness_score < 0.1 or candidate.fitness_score > 0.7:
            confidence += 0.15
        return min(1.0, confidence)