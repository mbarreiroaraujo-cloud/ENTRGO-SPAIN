"""
NAM System - Integrador Principal
Orquesta TODOS los componentes del sistema NAM según especificaciones v3 GOLD
"""

import numpy as np
import json
import time
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
import redis

# Importar todos los componentes NAM
from src.nam.decision.decision_engine import DecisionEngine, State, Decision
from src.nam.metrics.drift_detection import DriftDetector, DriftSeverity
from src.nam.log.immutable_log import ImmutableLog, EntryType
from src.nam.hypothesis.hypothesis_engine import HypothesisEngine, Hypothesis
from src.nam.coherence.coherence_agent import CoherenceAgent, CoherenceViolation


@dataclass
class NAMCycleResult:
    """Resultado de un ciclo completo NAM"""
    cycle_id: int
    timestamp: float

    # Fase 1: Evaluate
    evaluation: Dict[str, any]
    drift_detected: bool
    drift_severity: str

    # Fase 2: Generate Hypotheses
    hypotheses_generated: int
    best_hypothesis: Optional[str]

    # Fase 3: Decide
    decision: Dict[str, any]
    confidence: float
    autonomous: bool

    # Fase 4: Check Coherence
    coherence_score: float
    violations: int

    # Fase 5: Apply & Measure
    action_applied: bool
    outcome: Dict[str, any]

    # Learning
    learning_update: bool
    generation_evolved: bool

    # Overall
    success: bool
    duration_ms: float


class NAMSystem:
    """
    Sistema NAM Completo
    Integra Decision Engine, Drift Detection, Hypotheses, Coherence, Log
    """

    def __init__(self, config_path: str = "/home/user/Entrgo-spain/config/nam_config.json"):
        print("🚀 Initializing NAM System...")

        # Cargar configuración
        with open(config_path, 'r') as f:
            self.config = json.load(f)

        # Componentes Core
        print("  ├─ Decision Engine...")
        self.decision_engine = DecisionEngine(config_path=config_path)

        print("  ├─ Drift Detector...")
        self.drift_detector = DriftDetector(config=self.config.get("drift_detection", {}))

        print("  ├─ Immutable Log...")
        self.immutable_log = ImmutableLog(
            db_path=self.config.get("storage", {}).get("immutable_log_path", "/tmp/nam_log.db")
        )

        print("  ├─ Hypothesis Engine...")
        self.hypothesis_engine = HypothesisEngine(config=self.config.get("hypothesis", {}))

        print("  ├─ Coherence Agent...")
        self.coherence_agent = CoherenceAgent(config=self.config.get("coherence", {}))

        # Redis para comunicación
        redis_config = self.config.get("redis", {})
        self.redis_client = redis.Redis(
            host=redis_config.get("host", "localhost"),
            port=redis_config.get("port", 6379),
            decode_responses=True
        )

        # Estado del sistema
        self.cycle_count = 0
        self.total_decisions = 0
        self.autonomous_decisions = 0
        self.system_state = {
            "status": "initialized",
            "uptime_seconds": 0,
            "last_cycle_time": 0
        }

        # Métricas globales
        self.global_metrics = {
            "cycles_completed": 0,
            "drift_detections": 0,
            "hypotheses_validated": 0,
            "coherence_violations": 0,
            "avg_coherence_score": 1.0
        }

        print("✅ NAM System initialized successfully!\n")

    def run_complete_cycle(
        self,
        current_metrics: Dict[str, any],
        context: Dict[str, any]
    ) -> NAMCycleResult:
        """
        Ejecuta un ciclo NAM completo con TODOS los componentes

        Fases:
        1. EVALUATE: Evaluar estado y detectar drift
        2. GENERATE: Generar y evaluar hipótesis
        3. DECIDE: Tomar decisión con bandits híbridos
        4. CHECK: Verificar coherencia
        5. APPLY: Aplicar acción
        6. MEASURE: Medir resultado y aprender
        """
        start_time = time.time()
        self.cycle_count += 1

        print(f"\n{'='*70}")
        print(f"🔄 NAM CYCLE #{self.cycle_count}")
        print(f"{'='*70}\n")

        # ============================================================
        # FASE 1: EVALUATE - Evaluar estado y detectar drift
        # ============================================================
        print("📊 FASE 1: EVALUATE")

        state = State(
            metrics=current_metrics,
            configuration={},
            context=context,
            timestamp=time.time()
        )

        evaluation = self.decision_engine.evaluate(state)
        print(f"  ✓ Estado evaluado: mode={evaluation['mode']}, samples={evaluation['sample_count']}")

        # Detectar drift en métricas clave
        drift_results = {}
        drift_detected = False
        worst_severity = DriftSeverity.NONE

        for metric_name, values in current_metrics.items():
            if isinstance(values, (list, np.ndarray)):
                result = self.drift_detector.detect_drift(metric_name, np.array(values))
                drift_results[metric_name] = result

                if result.detected:
                    drift_detected = True
                    if result.severity.value > worst_severity.value:
                        worst_severity = result.severity

        if drift_detected:
            print(f"  ⚠️  Drift detected! Severity: {worst_severity.value}")
            self.global_metrics["drift_detections"] += 1
        else:
            print(f"  ✓ No drift detected")

        # Log evaluación
        self.immutable_log.append(
            EntryType.EVALUATION,
            data={
                "cycle": self.cycle_count,
                "metrics": current_metrics,
                "drift_detected": drift_detected,
                "drift_severity": worst_severity.value
            }
        )

        # ============================================================
        # FASE 2: GENERATE - Generar y evaluar hipótesis
        # ============================================================
        print("\n💡 FASE 2: GENERATE HYPOTHESES")

        # Generar hipótesis para posibles acciones
        possible_actions = ["scale_up", "scale_down", "optimize_cache", "adjust_timeout"]

        new_hypotheses = []
        for action in possible_actions[:2]:  # Top 2 acciones
            h = self.hypothesis_engine.generate_hypothesis(
                state=current_metrics,
                action=action
            )
            new_hypotheses.append(h)

        print(f"  ✓ Generated {len(new_hypotheses)} hypotheses")

        # Obtener mejor hipótesis para contexto actual
        best_hypothesis = self.hypothesis_engine.get_best_hypothesis_for(
            current_metrics,
            possible_actions[0]
        )

        if best_hypothesis:
            print(f"  ✓ Best hypothesis: {best_hypothesis.hypothesis_id} (p={best_hypothesis.probability:.3f})")

        # ============================================================
        # FASE 3: DECIDE - Tomar decisión con motor de decisión
        # ============================================================
        print("\n🎯 FASE 3: DECIDE")

        decision = self.decision_engine.decide(context)

        autonomous = decision.confidence >= 0.70
        review_needed = 0.55 <= decision.confidence < 0.70

        print(f"  ✓ Decision: {decision.action.action_id}")
        print(f"  ✓ Confidence: {decision.confidence:.3f}")
        print(f"  ✓ Mode: {'AUTONOMOUS' if autonomous else 'REVIEW NEEDED' if review_needed else 'REJECTED'}")

        self.total_decisions += 1
        if autonomous:
            self.autonomous_decisions += 1

        # Log decisión
        self.immutable_log.append(
            EntryType.DECISION,
            data={
                "cycle": self.cycle_count,
                "action": decision.action.action_id,
                "confidence": decision.confidence,
                "autonomous": autonomous,
                "justification": decision.justification
            }
        )

        # ============================================================
        # FASE 4: CHECK - Verificar coherencia
        # ============================================================
        print("\n🔍 FASE 4: CHECK COHERENCE")

        system_state_snapshot = {
            "cpu_usage": current_metrics.get("cpu", 0.5),
            "memory_usage": current_metrics.get("memory", 0.5),
            "decision_confidence": decision.confidence,
            "error_budget_consumed": self.system_state.get("error_budget_consumed", 0.1),
            "drift_severity": worst_severity.value,
            # drift_action_taken: True si vamos a tomar acción (autonomous), no si ya la tomamos
            "drift_action_taken": autonomous or worst_severity == DriftSeverity.NONE,
            "last_evaluation_time": evaluation.get("timestamp", 0),
            "last_decision_time": time.time()
        }

        violations = self.coherence_agent.check_coherence(system_state_snapshot)
        coherence_score = self.coherence_agent.get_coherence_score()

        print(f"  ✓ Coherence score: {coherence_score:.3f}")

        if violations:
            print(f"  ⚠️  {len(violations)} coherence violations detected")
            self.global_metrics["coherence_violations"] += len(violations)

            # Resolver violaciones críticas
            actions = self.coherence_agent.resolve_conflicts(violations)
            if actions:
                print(f"  ✓ {len(actions)} corrective actions proposed")
        else:
            print(f"  ✓ No violations detected")

        # ============================================================
        # FASE 5: APPLY - Aplicar acción (simulado)
        # ============================================================
        print("\n⚙️  FASE 5: APPLY & MEASURE")

        action_applied = False
        outcome = {"success": False}

        if autonomous and coherence_score >= 0.7:
            # Aplicar acción (en producción, esto ejecutaría cambios reales)
            print(f"  ✓ Applying action: {decision.action.action_id}")
            action_applied = True

            # Simular outcome
            outcome = {
                "success": True,
                "improvement": np.random.uniform(0.05, 0.15),
                "latency_change": np.random.uniform(-20, -5)
            }

            # Log acción
            self.immutable_log.append(
                EntryType.ACTION,
                data={
                    "cycle": self.cycle_count,
                    "action": decision.action.action_id,
                    "outcome": outcome
                }
            )

            print(f"  ✓ Action completed successfully")
            print(f"  ✓ Improvement: {outcome['improvement']:.2%}")

        else:
            print(f"  ⏸️  Action skipped (confidence or coherence too low)")
            outcome = {"success": False, "reason": "thresholds_not_met"}

        # ============================================================
        # FASE 6: LEARN - Actualizar modelos y evolucionar
        # ============================================================
        print("\n📚 FASE 6: LEARN & EVOLVE")

        learning_update = False
        generation_evolved = False

        # Actualizar bandit SIEMPRE (incluso sin aplicar acción)
        # Esto permite aprendizaje en cold-start
        context_vector = self.decision_engine._context_to_vector(context)
        action_idx = decision.metadata.get("action_idx", 0)

        if action_applied:
            # Usar recompensa real
            reward = 1.0 if outcome["success"] else 0.0
            self.decision_engine.update_from_result(action_idx, reward, context_vector)
            learning_update = True
            print(f"  ✓ Bandit updated with reward: {reward}")

            # Validar hipótesis relacionadas
            if best_hypothesis:
                self.hypothesis_engine.validate_hypothesis(
                    best_hypothesis.hypothesis_id,
                    outcome,
                    success=outcome["success"]
                )
                self.global_metrics["hypotheses_validated"] += 1
                print(f"  ✓ Hypothesis validated")
        else:
            # Usar recompensa estimada (conservadora) para exploración
            # Esto permite cold-start learning
            reward = 0.3  # Recompensa neutral/baja para acciones no ejecutadas
            self.decision_engine.update_from_result(action_idx, reward, context_vector)
            learning_update = True
            print(f"  ✓ Bandit updated with estimated reward: {reward} (exploration)")

        # Evolucionar cada N ciclos
        if self.cycle_count % 50 == 0:
            print(f"  🧬 Evolving hypothesis generation...")
            self.hypothesis_engine.evolve_generation()
            generation_evolved = True
            print(f"  ✓ Generation {self.hypothesis_engine.current_generation} evolved")

        # ============================================================
        # Finalizar ciclo
        # ============================================================
        duration_ms = (time.time() - start_time) * 1000

        self.global_metrics["cycles_completed"] += 1
        self.global_metrics["avg_coherence_score"] = (
            (self.global_metrics["avg_coherence_score"] * (self.cycle_count - 1) + coherence_score) /
            self.cycle_count
        )

        # Crear resultado
        result = NAMCycleResult(
            cycle_id=self.cycle_count,
            timestamp=time.time(),
            evaluation=evaluation,
            drift_detected=drift_detected,
            drift_severity=worst_severity.value,
            hypotheses_generated=len(new_hypotheses),
            best_hypothesis=best_hypothesis.hypothesis_id if best_hypothesis else None,
            decision={
                "action": decision.action.action_id,
                "confidence": decision.confidence,
                "justification": decision.justification
            },
            confidence=decision.confidence,
            autonomous=autonomous,
            coherence_score=coherence_score,
            violations=len(violations),
            action_applied=action_applied,
            outcome=outcome,
            learning_update=learning_update,
            generation_evolved=generation_evolved,
            success=outcome.get("success", False),
            duration_ms=duration_ms
        )

        # Actualizar estado del sistema
        self.system_state["last_cycle_time"] = time.time()
        self.system_state["status"] = "operational"

        print(f"\n{'='*70}")
        print(f"✅ CYCLE #{self.cycle_count} COMPLETED in {duration_ms:.1f}ms")
        print(f"   Success: {result.success} | Autonomous: {autonomous} | Coherence: {coherence_score:.3f}")
        print(f"{'='*70}\n")

        # Log resultado completo
        self.immutable_log.append(
            EntryType.SYSTEM_EVENT,
            data=asdict(result)
        )

        return result

    def get_system_statistics(self) -> Dict[str, any]:
        """Obtiene estadísticas completas del sistema"""
        autonomy_rate = self.autonomous_decisions / self.total_decisions if self.total_decisions > 0 else 0

        return {
            "system": {
                "status": self.system_state["status"],
                "uptime_seconds": time.time() - self.system_state.get("start_time", time.time()),
                "total_cycles": self.cycle_count
            },
            "decisions": {
                "total": self.total_decisions,
                "autonomous": self.autonomous_decisions,
                "autonomy_rate": autonomy_rate
            },
            "global_metrics": self.global_metrics,
            "components": {
                "decision_engine": {
                    "samples": self.decision_engine.hybrid_bandit.n_samples,
                    "phase": self.decision_engine.hybrid_bandit.phase
                },
                "drift_detector": self.drift_detector.get_statistics() if hasattr(self.drift_detector, 'get_statistics') else {},
                "hypothesis_engine": self.hypothesis_engine.get_statistics(),
                "coherence_agent": self.coherence_agent.get_statistics(),
                "immutable_log": self.immutable_log.get_statistics()
            }
        }

    def validate_system(self) -> Dict[str, bool]:
        """Valida que todos los componentes estén operativos"""
        validations = {}

        try:
            # Validar Decision Engine
            test_state = State({"test": 1.0}, {}, {}, time.time())
            self.decision_engine.evaluate(test_state)
            validations["decision_engine"] = True
        except:
            validations["decision_engine"] = False

        try:
            # Validar Drift Detector
            self.drift_detector.get_baseline("test_metric")
            validations["drift_detector"] = True
        except:
            validations["drift_detector"] = False

        try:
            # Validar Immutable Log
            stats = self.immutable_log.get_statistics()
            validations["immutable_log"] = True
        except:
            validations["immutable_log"] = False

        try:
            # Validar Hypothesis Engine
            stats = self.hypothesis_engine.get_statistics()
            validations["hypothesis_engine"] = True
        except:
            validations["hypothesis_engine"] = False

        try:
            # Validar Coherence Agent
            score = self.coherence_agent.get_coherence_score()
            validations["coherence_agent"] = True
        except:
            validations["coherence_agent"] = False

        validations["all_operational"] = all(validations.values())

        return validations


if __name__ == "__main__":
    # Demo del sistema completo
    print("\n" + "="*70)
    print(" "*20 + "NAM SYSTEM DEMO")
    print("="*70 + "\n")

    nam = NAMSystem()

    # Validar sistema
    validation = nam.validate_system()
    print("\n📋 System Validation:")
    for component, status in validation.items():
        icon = "✅" if status else "❌"
        print(f"   {icon} {component}")

    # Ejecutar algunos ciclos de demostración
    print("\n🔄 Running 3 demonstration cycles...\n")

    for i in range(3):
        metrics = {
            "cpu": np.random.uniform(0.3, 0.8),
            "memory": np.random.uniform(0.4, 0.7),
            "latency": [np.random.uniform(80, 150) for _ in range(10)]
        }

        context = {
            "hour": 14,
            "day_of_week": 3,
            "load_trend": "increasing"
        }

        result = nam.run_complete_cycle(metrics, context)
        time.sleep(0.5)  # Pequeña pausa entre ciclos

    # Estadísticas finales
    print("\n📊 Final Statistics:")
    stats = nam.get_system_statistics()
    print(json.dumps(stats, indent=2))
