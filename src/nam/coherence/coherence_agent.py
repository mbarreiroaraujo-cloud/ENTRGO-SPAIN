"""
Agente de Coherencia - Sistema NAM
Detección de inconsistencias, resolución de conflictos, mantenimiento de invariantes
Especificaciones v3 GOLD Capítulo 4
"""

import numpy as np
import json
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from collections import deque
import redis


class ViolationType(Enum):
    """Tipos de violaciones de coherencia"""
    LOGICAL_INCONSISTENCY = "logical_inconsistency"
    STATE_CONFLICT = "state_conflict"
    INVARIANT_VIOLATION = "invariant_violation"
    TEMPORAL_INCONSISTENCY = "temporal_inconsistency"
    RESOURCE_CONFLICT = "resource_conflict"


@dataclass
class CoherenceViolation:
    """Violación de coherencia detectada"""
    violation_id: str
    violation_type: ViolationType
    severity: float  # 0-1
    components: List[str]
    description: str
    context: Dict[str, any]
    resolution: Optional[str]
    timestamp: float


class CoherenceAgent:
    """
    Agente de Coherencia
    Mantiene consistencia lógica y temporal del sistema
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or self._default_config()

        # Invariantes del sistema
        self.invariants: Dict[str, callable] = {}
        self._register_default_invariants()

        # Violaciones detectadas
        self.violations: List[CoherenceViolation] = []
        self.violation_history = deque(maxlen=1000)

        # Estado global del sistema
        self.system_state: Dict[str, any] = {}

        # Redis para comunicación
        self.redis_client = redis.Redis(
            host=self.config.get("redis_host", "localhost"),
            port=self.config.get("redis_port", 6379),
            decode_responses=True
        )

        self.violation_counter = 0

    def _default_config(self) -> Dict:
        """Configuración por defecto"""
        return {
            "check_interval_seconds": 60,
            "max_violations_tolerated": 5,
            "severity_threshold": 0.7,
            "redis_host": "localhost",
            "redis_port": 6379
        }

    def _register_default_invariants(self):
        """Registra invariantes por defecto del sistema"""

        # Invariante: Los recursos no pueden exceder límites
        def resources_within_limits(state: Dict) -> Tuple[bool, str]:
            cpu = state.get("cpu_usage", 0)
            memory = state.get("memory_usage", 0)

            if cpu > 1.0:
                return False, f"CPU usage {cpu} exceeds 100%"
            if memory > 1.0:
                return False, f"Memory usage {memory} exceeds 100%"
            return True, ""

        # Invariante: Decisiones deben tener confianza válida
        def decisions_have_valid_confidence(state: Dict) -> Tuple[bool, str]:
            confidence = state.get("decision_confidence", 0.5)

            if not 0.0 <= confidence <= 1.0:
                return False, f"Invalid confidence {confidence}, must be in [0, 1]"
            return True, ""

        # Invariante: SLOs no deben violarse más de X%
        def slo_within_budget(state: Dict) -> Tuple[bool, str]:
            error_budget_consumed = state.get("error_budget_consumed", 0)

            if error_budget_consumed > 0.9:  # 90% del budget
                return False, f"Error budget {error_budget_consumed:.2%} nearly exhausted"
            return True, ""

        # Invariante: No puede haber drift crítico sin acción
        def drift_requires_action(state: Dict) -> Tuple[bool, str]:
            drift_severity = state.get("drift_severity", "none")
            action_taken = state.get("drift_action_taken", False)

            if drift_severity in ["high", "critical"] and not action_taken:
                return False, f"Critical drift detected but no action taken"
            return True, ""

        self.invariants = {
            "resources_limits": resources_within_limits,
            "valid_confidence": decisions_have_valid_confidence,
            "slo_budget": slo_within_budget,
            "drift_action": drift_requires_action
        }

    def add_invariant(self, name: str, checker: callable):
        """Añade invariante personalizado"""
        self.invariants[name] = checker

    def check_coherence(self, system_state: Dict[str, any]) -> List[CoherenceViolation]:
        """
        Verifica coherencia del estado del sistema
        Retorna lista de violaciones detectadas
        """
        self.system_state = system_state
        violations = []

        # 1. Verificar invariantes
        for inv_name, inv_checker in self.invariants.items():
            try:
                is_valid, message = inv_checker(system_state)

                if not is_valid:
                    violation = self._create_violation(
                        ViolationType.INVARIANT_VIOLATION,
                        components=[inv_name],
                        description=message,
                        severity=0.8
                    )
                    violations.append(violation)

            except Exception as e:
                # El invariante falló al ejecutarse
                violation = self._create_violation(
                    ViolationType.LOGICAL_INCONSISTENCY,
                    components=[inv_name],
                    description=f"Invariant check failed: {str(e)}",
                    severity=0.6
                )
                violations.append(violation)

        # 2. Verificar consistencia temporal
        temporal_violations = self._check_temporal_consistency(system_state)
        violations.extend(temporal_violations)

        # 3. Verificar conflictos de recursos
        resource_violations = self._check_resource_conflicts(system_state)
        violations.extend(resource_violations)

        # Almacenar violaciones
        self.violations = violations
        for v in violations:
            self.violation_history.append(v)

        # Publicar si hay violaciones críticas
        critical = [v for v in violations if v.severity >= self.config["severity_threshold"]]
        if critical:
            self._publish_violations(critical)

        return violations

    def _check_temporal_consistency(self, state: Dict) -> List[CoherenceViolation]:
        """Verifica consistencia temporal (CTL* logic)"""
        violations = []

        # Ejemplo: No puede haber decisión antes de evaluación
        last_evaluation = state.get("last_evaluation_time", 0)
        last_decision = state.get("last_decision_time", 0)

        if last_decision > 0 and last_evaluation > 0:
            if last_decision < last_evaluation - 300:  # 5 minutos
                violation = self._create_violation(
                    ViolationType.TEMPORAL_INCONSISTENCY,
                    components=["decision_engine", "evaluation"],
                    description="Decision made without recent evaluation",
                    severity=0.5
                )
                violations.append(violation)

        return violations

    def _check_resource_conflicts(self, state: Dict) -> List[CoherenceViolation]:
        """Detecta conflictos de recursos"""
        violations = []

        # Ejemplo: Scaling up y down simultáneamente
        scaling_actions = state.get("active_scaling_actions", [])

        if "scale_up" in scaling_actions and "scale_down" in scaling_actions:
            violation = self._create_violation(
                ViolationType.RESOURCE_CONFLICT,
                components=["scaling_controller"],
                description="Conflicting scaling actions detected",
                severity=0.9
            )
            violations.append(violation)

        return violations

    def _create_violation(
        self,
        violation_type: ViolationType,
        components: List[str],
        description: str,
        severity: float
    ) -> CoherenceViolation:
        """Crea objeto de violación"""
        violation = CoherenceViolation(
            violation_id=f"V_{self.violation_counter:06d}",
            violation_type=violation_type,
            severity=severity,
            components=components,
            description=description,
            context=self.system_state.copy(),
            resolution=None,
            timestamp=float(np.datetime64('now').astype('int64')) / 1e9
        )

        self.violation_counter += 1
        return violation

    def resolve_conflicts(self, violations: List[CoherenceViolation]) -> List[Dict[str, any]]:
        """
        Resuelve conflictos mediante votación y priorización
        Retorna acciones correctivas
        """
        actions = []

        for violation in violations:
            if violation.severity >= 0.8:
                # Violación crítica - acción inmediata
                action = self._resolve_critical(violation)
            elif violation.severity >= 0.5:
                # Violación media - solicitar revisión
                action = self._resolve_medium(violation)
            else:
                # Violación menor - log y monitoreo
                action = self._resolve_minor(violation)

            if action:
                violation.resolution = action["type"]
                actions.append(action)

        return actions

    def _resolve_critical(self, violation: CoherenceViolation) -> Dict[str, any]:
        """Resuelve violación crítica"""
        if violation.violation_type == ViolationType.RESOURCE_CONFLICT:
            return {
                "type": "cancel_conflicting_actions",
                "components": violation.components,
                "priority": "immediate"
            }

        elif violation.violation_type == ViolationType.INVARIANT_VIOLATION:
            return {
                "type": "restore_safe_state",
                "components": violation.components,
                "priority": "immediate"
            }

        return {
            "type": "emergency_halt",
            "components": violation.components,
            "priority": "immediate"
        }

    def _resolve_medium(self, violation: CoherenceViolation) -> Dict[str, any]:
        """Resuelve violación media"""
        return {
            "type": "request_human_review",
            "violation_id": violation.violation_id,
            "description": violation.description,
            "priority": "high"
        }

    def _resolve_minor(self, violation: CoherenceViolation) -> Dict[str, any]:
        """Resuelve violación menor"""
        return {
            "type": "log_and_monitor",
            "violation_id": violation.violation_id,
            "description": violation.description,
            "priority": "low"
        }

    def get_coherence_score(self) -> float:
        """
        Calcula score de coherencia del sistema (0-1)
        1.0 = perfectamente coherente
        """
        if not self.violations:
            return 1.0

        # Penalizar por número y severidad de violaciones
        severity_sum = sum(v.severity for v in self.violations)
        max_severity = len(self.violations)  # Si todas fueran severity=1.0

        coherence = 1.0 - (severity_sum / max_severity) if max_severity > 0 else 1.0

        return max(0.0, coherence)

    def get_statistics(self) -> Dict[str, any]:
        """Estadísticas del agente de coherencia"""
        if not self.violation_history:
            return {
                "total_violations": 0,
                "coherence_score": 1.0
            }

        by_type = {}
        for v in self.violation_history:
            vtype = v.violation_type.value
            by_type[vtype] = by_type.get(vtype, 0) + 1

        return {
            "total_violations": len(self.violation_history),
            "active_violations": len(self.violations),
            "coherence_score": self.get_coherence_score(),
            "violations_by_type": by_type,
            "avg_severity": np.mean([v.severity for v in self.violation_history]),
            "critical_violations": sum(1 for v in self.violations if v.severity >= 0.8)
        }

    def _publish_violations(self, violations: List[CoherenceViolation]):
        """Publica violaciones críticas a Redis"""
        event = {
            "type": "coherence_violations",
            "violations": [
                {
                    "id": v.violation_id,
                    "type": v.violation_type.value,
                    "severity": v.severity,
                    "description": v.description
                }
                for v in violations
            ],
            "timestamp": float(np.datetime64('now').astype('int64')) / 1e9
        }

        self.redis_client.publish(
            "nam:coherence:stream",
            json.dumps(event)
        )


if __name__ == "__main__":
    # Ejemplo de uso
    agent = CoherenceAgent()

    # Estado del sistema con problemas
    state = {
        "cpu_usage": 1.2,  # Violación: > 100%
        "memory_usage": 0.7,
        "decision_confidence": 0.85,
        "error_budget_consumed": 0.95,  # Violación: casi agotado
        "drift_severity": "critical",
        "drift_action_taken": False,  # Violación: drift sin acción
        "active_scaling_actions": ["scale_up", "scale_down"]  # Violación: conflicto
    }

    violations = agent.check_coherence(state)

    print(f"\nDetected {len(violations)} violations:")
    for v in violations:
        print(f"  [{v.severity:.2f}] {v.violation_type.value}: {v.description}")

    actions = agent.resolve_conflicts(violations)
    print(f"\nResolution actions: {len(actions)}")

    print(f"\nCoherence score: {agent.get_coherence_score():.2f}")
    print(json.dumps(agent.get_statistics(), indent=2))
