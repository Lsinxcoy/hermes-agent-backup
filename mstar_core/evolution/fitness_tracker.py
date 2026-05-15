"""
MSTAR Pro v3.0 - 55维适应度追踪器
支持10/20/55维三档模式
"""

from __future__ import annotations
import logging
import time
import sqlite3
import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class FitnessDimensions:
    mode: str = "standard"

    BEGINNER_dims = [
        'success_rate', 'quality_score', 'confidence',
        'latency_p50', 'token_efficiency', 'error_rate',
        'user_satisfaction', 'task_completion', 'context_relevance', 'evolution_stability',
    ]

    STANDARD_dims = BEGINNER_dims + [
        'latency_p90', 'throughput', 'cache_hit_rate',
        'memory_utilization', 'fitness_trend', 'volatility',
        'cross_task_generalization', 'instruction_following', 'creativity_score', 'safety_score',
    ]

    ADVANCED_dims = STANDARD_dims + [
        'reasoning_depth', 'planning_quality', 'self_correction_rate',
        'meta_learning_speed', 'adaptation_flexibility', 'communication_clarity',
        'emotional_intelligence', 'ethical_reasoning', 'common_sense_score', 'world_knowledge',
        'curiosity_index', 'exploration_exploitation', 'long_term_memory', 'short_term_memory',
        'attention_focus', 'multitasking_efficiency', 'learning_from_errors', 'bias_detection',
        'uncertainty_quantification', 'risk_assessment', 'decision_quality', 'action_alignment',
    ]

    @property
    def dimensions(self) -> List[str]:
        if self.mode == "beginner":
            return self.BEGINNER_dims
        elif self.mode == "standard":
            return self.STANDARD_dims
        return self.ADVANCED_dims

    @property
    def num_dimensions(self) -> int:
        return len(self.dimensions)


@dataclass
class MemoryProgram:
    program_id: str
    name: str
    fitness_score: float = 0.5
    lineage_depth: int = 0
    parent_id: Optional[str] = None
    created_at: str = ""
    last_evolution_at: Optional[str] = None
    fitness_history: List[float] = field(default_factory=list)
    explanation_cache: Dict[str, str] = field(default_factory=dict)
    episodes: List[Dict] = field(default_factory=list)

    def update_fitness(self, episode: Dict, dimensions: Optional[Dict[str, float]] = None):
        self.episodes.append(episode)
        if len(self.episodes) > 100:
            self.episodes = self.episodes[-100:]

        if dimensions:
            weights = {
                'success_rate': 0.25, 'quality_score': 0.20, 'latency_p50': 0.15,
                'token_efficiency': 0.15, 'confidence': 0.10, 'error_rate': 0.15,
            }
            self.fitness_score = sum(
                dimensions.get(dim, 0.5) * weights.get(dim, 0.1)
                for dim in dimensions
            )
        else:
            success = episode.get('success', False)
            quality = episode.get('quality', 0.8)
            self.fitness_score = self.fitness_score * 0.9 + (1.0 if success else 0.0) * 0.1 * quality

        self.fitness_history.append(self.fitness_score)

    def add_explanation(self, key: str, explanation: str):
        self.explanation_cache[key] = explanation


class FitnessTracker:
    """
    MSTAR Pro v3.0 适应度追踪器
    三档维度模式 (10/20/55)
    SQLite WAL持久化
    """

    def __init__(self, hermes_home: str, mode: str = "standard", db_path: Optional[str] = None):
        import os
        self.hermes_home = hermes_home
        self.mode = mode
        self.dimensions = FitnessDimensions(mode=mode)

        os.makedirs(hermes_home, exist_ok=True)
        self.db_path = db_path or f"{hermes_home}/mstar_fitness.db"
        self._lock = threading.RLock()
        self._init_database()
        self._program_cache: Dict[str, MemoryProgram] = {}

    def _init_database(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS programs (
                program_id TEXT PRIMARY KEY,
                name TEXT,
                lineage_depth INTEGER DEFAULT 0,
                parent_id TEXT,
                created_at TEXT,
                last_evolution_at TEXT,
                fitness_score REAL,
                fitness_history TEXT,
                explanation_cache TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS fitness_snapshots (
                snapshot_id TEXT PRIMARY KEY,
                program_id TEXT NOT NULL,
                program_name TEXT,
                timestamp TEXT NOT NULL,
                fitness_score REAL,
                success_rate REAL,
                quality_score REAL,
                ema_10 REAL,
                ema_50 REAL,
                trend_slope REAL,
                decision_explanation TEXT
            )
        """)

        conn.commit()
        conn.close()

    def _get_or_create_program(self, program_id: str) -> MemoryProgram:
        if program_id in self._program_cache:
            return self._program_cache[program_id]

        conn = sqlite3.connect(self.db_path, timeout=30)
        cursor = conn.execute(
            "SELECT program_id, name, fitness_score, lineage_depth FROM programs WHERE program_id = ?",
            (program_id,)
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            program = MemoryProgram(program_id=row[0], name=row[1] or "", fitness_score=row[2] or 0.5, lineage_depth=row[3] or 0)
        else:
            program = MemoryProgram(program_id=program_id, name=program_id, fitness_score=0.5, lineage_depth=0, created_at=datetime.now().isoformat())
            self._save_program(program)

        self._program_cache[program_id] = program
        return program

    def create_program(self, program_id: str, name: str) -> MemoryProgram:
        program = MemoryProgram(program_id=program_id, name=name, fitness_score=0.5, lineage_depth=0, created_at=datetime.now().isoformat())
        self._save_program(program)
        self._program_cache[program_id] = program
        return program

    def _save_program(self, program: MemoryProgram):
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=30)
            conn.execute("""
                INSERT OR REPLACE INTO programs
                (program_id, name, lineage_depth, fitness_score, fitness_history, explanation_cache, created_at, last_evolution_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                program.program_id,
                program.name,
                program.lineage_depth,
                program.fitness_score,
                str(program.fitness_history),
                str(program.explanation_cache),
                program.created_at,
                program.last_evolution_at,
            ))
            conn.commit()
            conn.close()

    def update(self, program_id: str, success: bool, quality: float, latency: float, tokens_used: int, **metrics) -> Optional[MemoryProgram]:
        with self._lock:
            program = self._get_or_create_program(program_id)

            dimensions = self._calculate_dimensions(success=success, quality=quality, latency=latency, tokens_used=tokens_used, **metrics)

            program.update_fitness(
                episode={'success': success, 'quality': quality, 'latency': latency, 'tokens': tokens_used, 'timestamp': time.time()},
                dimensions=dimensions,
            )

            self._save_program(program)
            self._program_cache[program_id] = program
            return program

    def _calculate_dimensions(self, success: bool, quality: float, latency: float, tokens_used: int, **metrics) -> Dict[str, float]:
        dims = {}
        dims['success_rate'] = 1.0 if success else 0.0
        dims['quality_score'] = min(1.0, quality / 100.0)
        dims['confidence'] = metrics.get('confidence', 0.5)
        dims['latency_p50'] = self._normalize_latency(latency, p=50)
        dims['token_efficiency'] = self._calculate_token_efficiency(tokens_used, success)
        dims['error_rate'] = 0.0 if success else 1.0

        if self.dimensions.mode in ('standard', 'advanced'):
            dims['latency_p90'] = self._normalize_latency(latency * 1.5, p=90)
            dims['throughput'] = 1.0 / max(latency, 0.1)
            dims['cache_hit_rate'] = metrics.get('cache_hit', 0.5)
            dims['memory_utilization'] = metrics.get('mem_util', 0.5)

        return dims

    def _normalize_latency(self, latency: float, p: int = 50) -> float:
        if latency <= 0.1: return 1.0
        elif latency <= 1.0: return 0.9
        elif latency <= 5.0: return 0.7
        elif latency <= 30.0: return 0.5
        return 0.2

    def _calculate_token_efficiency(self, tokens: int, success: bool) -> float:
        if tokens == 0: return 0.5
        if success: return min(1.0, 5000 / tokens)
        return min(0.5, 2500 / tokens)

    def get_low_fitness_programs(self, threshold: float = 0.3, limit: int = 5) -> List[MemoryProgram]:
        conn = sqlite3.connect(self.db_path, timeout=30)
        cursor = conn.execute("""
            SELECT program_id, name, fitness_score, lineage_depth FROM programs
            WHERE fitness_score < ?
            ORDER BY fitness_score ASC
            LIMIT ?
        """, (threshold, limit))

        rows = cursor.fetchall()
        conn.close()

        programs = []
        for row in rows:
            pid = row[0]
            if pid in self._program_cache:
                programs.append(self._program_cache[pid])
            else:
                program = MemoryProgram(program_id=pid, name=row[1] or "", fitness_score=row[2] or 0.5, lineage_depth=row[3] or 0)
                programs.append(program)
        return programs

    def get_high_fitness_programs(self, threshold: float = 0.6, limit: int = 3) -> List[MemoryProgram]:
        conn = sqlite3.connect(self.db_path, timeout=30)
        cursor = conn.execute("""
            SELECT program_id, name, fitness_score, lineage_depth FROM programs
            WHERE fitness_score >= ?
            ORDER BY fitness_score DESC
            LIMIT ?
        """, (threshold, limit))

        rows = cursor.fetchall()
        conn.close()

        programs = []
        for row in rows:
            pid = row[0]
            if pid in self._program_cache:
                programs.append(self._program_cache[pid])
            else:
                program = MemoryProgram(program_id=pid, name=row[1] or "", fitness_score=row[2] or 0.5, lineage_depth=row[3] or 0)
                programs.append(program)
        return programs

    def program_exists(self, program_id: str) -> bool:
        if program_id in self._program_cache:
            return True
        conn = sqlite3.connect(self.db_path, timeout=30)
        cursor = conn.execute("SELECT 1 FROM programs WHERE program_id = ?", (program_id,))
        exists = cursor.fetchone() is not None
        conn.close()
        return exists

    def adjust_fitness(self, program_id: str, adjustment: float, reason: str):
        program = self._get_or_create_program(program_id)
        old_score = program.fitness_score
        program.fitness_score = max(0.0, min(1.0, program.fitness_score + adjustment))
        program.explanation_cache[f'adjustment_{datetime.now().isoformat()}'] = reason
        self._save_program(program)
        logger.info(f"[MSTAR] Fitness adjusted for {program_id}: {old_score:.3f} -> {program.fitness_score:.3f}")

    def get_statistics(self) -> Dict:
        conn = sqlite3.connect(self.db_path, timeout=30)
        cursor = conn.execute("""
            SELECT COUNT(*), AVG(fitness_score), MIN(fitness_score), MAX(fitness_score)
            FROM programs
        """)
        row = cursor.fetchone()
        conn.close()
        return {
            'total_programs': row[0] or 0,
            'avg_fitness': row[1] or 0.5,
            'min_fitness': row[2] or 0.0,
            'max_fitness': row[3] or 1.0,
        }