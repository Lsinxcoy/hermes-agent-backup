"""
MSTAR Pro v3.0 Core
"""

from mstar_core.evolution.engine import EvolutionEngine, EvolutionConfig, EvolutionEvent
from mstar_core.evolution.fitness_tracker import FitnessTracker, FitnessDimensions, MemoryProgram
from mstar_core.evolution.mutator import MSTARMutator
from mstar_core.evolution.reflector import MSTARReflector
from mstar_core.memory.forgetting import ForgettingMechanism, ForgetCandidate, ForgetDecision
from mstar_core.memory.router import MemoryRouter
from mstar_core.bridge.self_improving import SelfImprovingBridge, CorrectionSignal, ReinforcementSignal
from mstar_core.observability.dashboard import ObservabilityDashboard, get_dashboard
from mstar_core.config.simplified import SimplifiedConfig, get_config
from mstar_core.config.auto_tuner import AutoTuner
from mstar_core.research.ablation import AblationRunner

__version__ = "3.0.0"

class MSTARCore:
    def __init__(self, hermes_home, mode='balanced', fitness_dimensions=20,
                 dashboard_enabled=True, dashboard_port=18792):
        self.hermes_home = hermes_home
        self.mode = mode
        self.fitness_dimensions = fitness_dimensions
        self.dashboard_enabled = dashboard_enabled
        
        self.fitness_tracker = FitnessTracker(hermes_home, mode=self._get_fitness_mode())
        self.evolution_engine = EvolutionEngine(
            self.fitness_tracker,
            MSTARMutator(),
            MSTARReflector(),
            dashboard=get_dashboard() if dashboard_enabled else None,
        )
        self.forgetting_mechanism = ForgettingMechanism(self.fitness_tracker)
        self.memory_router = MemoryRouter()
        self.memory_router.set_mstar_core(self)
        self._sessions_processed = 0
        self._evolutions_triggered = 0

    def _get_fitness_mode(self):
        if self.fitness_dimensions <= 10: return 'beginner'
        elif self.fitness_dimensions <= 20: return 'standard'
        return 'advanced'

    def record_tool_execution(self, tool_name, args, result, evaluation, session_id):
        program_id = f"prog_{tool_name}"
        if not self.fitness_tracker.program_exists(program_id):
            self.fitness_tracker.create_program(program_id, tool_name)
        self.fitness_tracker.update(
            program_id=program_id,
            success=evaluation.get('success', True),
            quality=evaluation.get('quality', 0.8) * 100,
            latency=evaluation.get('latency', 1.0),
            tokens_used=evaluation.get('tokens', 0),
        )

    def should_trigger_evolution(self):
        return self.evolution_engine.should_trigger(self._sessions_processed)

    def run_evolution_cycle(self):
        result = self.evolution_engine.evaluate_session(
            session_id=f"session_{self._sessions_processed}", stats={}
        )
        if result.get('triggered'):
            self._evolutions_triggered += 1
        return result

    def on_session_end(self, messages, session_id):
        self._sessions_processed += 1
        if self.should_trigger_evolution():
            self.run_evolution_cycle()

    def get_fitness_aware_context(self, query, session_id):
        high = self.fitness_tracker.get_high_fitness_programs(threshold=0.6, limit=3)
        if not high: return ''
        parts = ['[MSTAR Fitness Context]', 'Top Programs:']
        for p in high:
            parts.append(f'- {p.name}: fitness={p.fitness_score:.3f}')
        return '\n'.join(parts)

    def get_statistics(self):
        return {
            'sessions_processed': self._sessions_processed,
            'evolutions_triggered': self._evolutions_triggered,
            'fitness_stats': self.fitness_tracker.get_statistics(),
        }
