"""
MSTAR Pro v3.0 - 自适应进化引擎
支持Dashboard Hook + 决策解释 + SelfImprovingBridge集成
"""

from __future__ import annotations
import logging
import time
import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class EvolutionEvent:
    event_id: str
    event_type: str
    program_id: str
    timestamp: str
    details: Dict
    fitness_before: float
    fitness_after: float
    fitness_delta: float
    reason: str
    decision_explanation: str = ""


@dataclass
class EvolutionConfig:
    adaptive_interval_min: int = 3
    adaptive_interval_max: int = 50
    quality_gates: List[str] = field(default_factory=lambda: ['compile', 'runtime', 'logic', 'quality'])
    quality_mode: str = "standard"
    dashboard_hook_enabled: bool = True


class EvolutionEngine:
    """
    MSTAR Pro v3.0 自适应进化引擎

    核心改进：
    - Adaptive Interval: 根据成功率动态调整进化间隔
    - Dashboard Hook: 所有进化事件记录到ObservabilityDashboard
    - Decision Explanation: 每次决策都有人类可读的解释
    - SelfImprovingBridge: 双向通信集成
    """

    def __init__(
        self,
        fitness_tracker,
        mutator=None,
        reflector=None,
        config: Optional[EvolutionConfig] = None,
        dashboard=None,
        self_improver=None,
    ):
        from mstar_core.evolution.mutator import MSTARMutator
        from mstar_core.evolution.reflector import MSTARReflector

        self.fitness_tracker = fitness_tracker
        self.mutator = mutator or MSTARMutator()
        self.reflector = reflector or MSTARReflector()
        self.config = config or EvolutionConfig()
        self.dashboard = dashboard
        self.self_improver = self_improver

        self._cycles_run = 0
        self._lock = threading.RLock()
        self._current_interval = self.config.adaptive_interval_min
        self._success_count = 0
        self._failure_count = 0
        self._last_evolution_time = 0

    def evaluate_session(self, session_id: str, stats: Dict) -> Dict:
        with self._lock:
            self._cycles_run += 1

            candidates = self.fitness_tracker.get_low_fitness_programs(threshold=0.35, limit=5)

            if not candidates:
                return {
                    'triggered': False,
                    'reason': 'No low-fitness programs',
                    'cycles_run': self._cycles_run,
                }

            target = self._select_mutation_target(candidates)
            mutation_result = self._execute_mutation(target)

            if self.config.dashboard_hook_enabled and self.dashboard:
                evolution_event = EvolutionEvent(
                    event_id=f"evo_{session_id}_{self._cycles_run}",
                    event_type=mutation_result.get('mutation_type', 'mutation'),
                    program_id=target.program_id,
                    timestamp=datetime.now().isoformat(),
                    details=mutation_result,
                    fitness_before=mutation_result.get('fitness_before', 0),
                    fitness_after=mutation_result.get('fitness_after', 0),
                    fitness_delta=mutation_result.get('fitness_delta', 0),
                    reason=mutation_result.get('reason', ''),
                    decision_explanation=self._explain_evolution_decision(target, mutation_result),
                )
                self.dashboard.record_evolution_event(evolution_event)

            if self.self_improver:
                try:
                    self.self_improver.on_evolution_completed(program=target, result=mutation_result, session_id=session_id)
                except Exception as e:
                    logger.warning(f"[MSTAR] SelfImprovingBridge notification failed: {e}")

            self._update_adaptive_interval(mutation_result.get('success', False))

            return {
                'triggered': True,
                'program_id': target.program_id,
                'mutation_type': mutation_result.get('mutation_type'),
                'fitness_delta': mutation_result.get('fitness_delta', 0),
                'decision_explanation': self._explain_evolution_decision(target, mutation_result),
                'cycles_run': self._cycles_run,
                'events': [{
                    'type': mutation_result.get('mutation_type', 'mutation'),
                    'program_id': target.program_id,
                    'program': target,
                    'fitness_delta': mutation_result.get('fitness_delta', 0),
                    'success': mutation_result.get('success', False),
                    'timestamp': datetime.now().isoformat(),
                }],
            }

    def _select_mutation_target(self, candidates):
        if not candidates:
            return None
        return min(candidates, key=lambda p: (p.fitness_score, getattr(p, 'last_evolution_time', 0) or 0))

    def _execute_mutation(self, program):
        if not program:
            return {'success': False, 'reason': 'No program to mutate'}

        failure_analysis = self.reflector.analyze_failures(program)
        mutation_result = self.mutator.mutate(program, strategy=failure_analysis.get('recommended_strategy', 'random'))

        if mutation_result.success and mutation_result.new_fitness is not None:
            program.fitness_score = mutation_result.new_fitness

        return {
            **mutation_result.__dict__,
            'fitness_before': program.fitness_score,
            'fitness_after': mutation_result.new_fitness if mutation_result.new_fitness is not None else program.fitness_score,
            'fitness_delta': (mutation_result.new_fitness if mutation_result.new_fitness is not None else program.fitness_score) - program.fitness_score,
        }

    def _explain_evolution_decision(self, program, result: Dict) -> str:
        reasons = []
        if program and hasattr(program, 'fitness_score'):
            if program.fitness_score < 0.2:
                reasons.append(f"极低适应度 ({program.fitness_score:.3f})")
            elif program.fitness_score < 0.3:
                reasons.append(f"低适应度 ({program.fitness_score:.3f})")
        if result.get('mutation_type'):
            reasons.append(f"变异类型: {result['mutation_type']}")
        if result.get('fitness_delta', 0) > 0:
            reasons.append(f"预期提升: +{result['fitness_delta']:.3f}")
        return " | ".join(reasons) if reasons else "常规优化"

    def _update_adaptive_interval(self, success: bool):
        if success:
            self._success_count += 1
            self._failure_count = 0
            self._current_interval = min(self._current_interval + 2, self.config.adaptive_interval_max)
        else:
            self._failure_count += 1
            self._success_count = 0
            self._current_interval = max(self._current_interval - 5, self.config.adaptive_interval_min)

    def should_trigger(self, sessions_since_last: int) -> bool:
        return sessions_since_last >= self._current_interval

    def update_strategy(self, program_id: str, new_strategy: str):
        logger.info(f"[MSTAR] Updating strategy for {program_id}: {new_strategy}")