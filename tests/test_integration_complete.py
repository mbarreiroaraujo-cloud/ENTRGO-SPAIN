"""
Tests de Integración Completa - Sistema NAM
Valida integración entre TODOS los componentes
"""

import pytest
import numpy as np
import sys
from pathlib import Path

# Añadir src al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.nam.core.nam_system import NAMSystem, NAMCycleResult
from src.nam.hypothesis.hypothesis_engine import HypothesisEngine
from src.nam.coherence.coherence_agent import CoherenceAgent


class TestNAMSystemIntegration:
    """Tests de integración del sistema NAM completo"""

    def test_nam_system_initialization(self):
        """Test que NAMSystem se inicializa correctamente"""
        nam = NAMSystem()

        assert nam.cycle_count == 0
        assert nam.decision_engine is not None
        assert nam.drift_detector is not None
        assert nam.immutable_log is not None
        assert nam.hypothesis_engine is not None
        assert nam.coherence_agent is not None

    def test_nam_system_validation(self):
        """Test que todos los componentes se validan"""
        nam = NAMSystem()

        validation = nam.validate_system()

        assert "decision_engine" in validation
        assert "drift_detector" in validation
        assert "immutable_log" in validation
        assert "hypothesis_engine" in validation
        assert "coherence_agent" in validation

        # Al menos la mayoría deberían estar operativos
        operational_count = sum(1 for v in validation.values() if v and isinstance(v, bool))
        assert operational_count >= 4  # Al menos 4 de 5 componentes

    def test_complete_cycle_execution(self):
        """Test que un ciclo completo se ejecuta sin errores"""
        nam = NAMSystem()

        metrics = {
            "cpu": 0.6,
            "memory": 0.5,
            "latency": [100, 105, 98, 102, 110]
        }

        context = {
            "hour": 14,
            "day_of_week": 3
        }

        result = nam.run_complete_cycle(metrics, context)

        # Verificar que el resultado es válido
        assert isinstance(result, NAMCycleResult)
        assert result.cycle_id == 1
        assert result.timestamp > 0
        assert result.duration_ms > 0

        # Verificar que se ejecutaron todas las fases
        assert "mode" in result.evaluation
        assert result.decision is not None
        assert 0 <= result.coherence_score <= 1

    def test_multiple_cycles(self):
        """Test que múltiples ciclos se ejecutan correctamente"""
        nam = NAMSystem()

        results = []

        for i in range(5):
            metrics = {
                "cpu": np.random.uniform(0.3, 0.9),
                "memory": np.random.uniform(0.4, 0.8),
                "latency": [np.random.uniform(80, 150) for _ in range(10)]
            }

            context = {"iteration": i}

            result = nam.run_complete_cycle(metrics, context)
            results.append(result)

        # Verificar que los ciclos se incrementan
        assert results[0].cycle_id == 1
        assert results[4].cycle_id == 5

        # Verificar que todos tienen datos válidos
        for r in results:
            assert r.duration_ms > 0
            assert 0 <= r.coherence_score <= 1
            assert 0 <= r.confidence <= 1

    def test_hypothesis_integration(self):
        """Test que el motor de hipótesis se integra correctamente"""
        nam = NAMSystem()

        metrics = {"cpu": 0.7, "memory": 0.6}
        context = {"test": True}

        result = nam.run_complete_cycle(metrics, context)

        # Debería haber generado hipótesis
        assert result.hypotheses_generated > 0

        # Verificar que el motor de hipótesis tiene datos
        stats = nam.hypothesis_engine.get_statistics()
        assert stats["total_hypotheses"] > 0

    def test_coherence_integration(self):
        """Test que el agente de coherencia funciona"""
        nam = NAMSystem()

        # Estado con violación conocida
        metrics = {
            "cpu": 1.5,  # Violación: > 100%
            "memory": 0.5
        }

        context = {}

        result = nam.run_complete_cycle(metrics, context)

        # El sistema debería detectar violaciones
        # El score de coherencia debería ser < 1.0
        assert result.coherence_score < 1.0 or result.violations > 0

    def test_learning_progression(self):
        """Test que el sistema aprende con múltiples ciclos"""
        nam = NAMSystem()

        initial_samples = nam.decision_engine.hybrid_bandit.n_samples

        # Ejecutar varios ciclos
        for _ in range(20):
            metrics = {
                "cpu": np.random.uniform(0.5, 0.8),
                "memory": np.random.uniform(0.4, 0.7),
                "latency": [np.random.uniform(90, 120) for _ in range(5)]
            }

            context = {"learning_test": True}

            nam.run_complete_cycle(metrics, context)

        final_samples = nam.decision_engine.hybrid_bandit.n_samples

        # Debería haber acumulado samples
        assert final_samples > initial_samples

    def test_drift_detection_integration(self):
        """Test que la detección de drift se integra correctamente"""
        nam = NAMSystem()

        # Primer ciclo - establece baseline
        metrics1 = {
            "cpu": 0.5,
            "memory": 0.5,
            "latency": [100] * 10
        }

        result1 = nam.run_complete_cycle(metrics1, {})

        # Segundo ciclo - sin drift
        metrics2 = {
            "cpu": 0.52,
            "memory": 0.48,
            "latency": [102] * 10
        }

        result2 = nam.run_complete_cycle(metrics2, {})

        # Verificar que funcionó
        assert isinstance(result2.drift_detected, bool)

    def test_statistics_collection(self):
        """Test que las estadísticas se recopilan correctamente"""
        nam = NAMSystem()

        # Ejecutar algunos ciclos
        for i in range(10):
            metrics = {"cpu": 0.5 + i * 0.01, "memory": 0.6}
            nam.run_complete_cycle(metrics, {"i": i})

        stats = nam.get_system_statistics()

        # Verificar estructura de estadísticas
        assert "system" in stats
        assert "decisions" in stats
        assert "global_metrics" in stats
        assert "components" in stats

        # Verificar datos
        assert stats["system"]["total_cycles"] == 10
        assert stats["decisions"]["total"] > 0


class TestHypothesisEngine:
    """Tests del motor de hipótesis"""

    def test_hypothesis_generation(self):
        """Test generación de hipótesis"""
        engine = HypothesisEngine()

        state = {"cpu": 0.8, "memory": 0.7}
        action = "scale_up"

        h = engine.generate_hypothesis(state, action)

        assert h.hypothesis_id.startswith("H_")
        assert h.action == action
        assert 0 <= h.probability <= 1

    def test_hypothesis_validation(self):
        """Test validación de hipótesis"""
        engine = HypothesisEngine()

        h = engine.generate_hypothesis({"cpu": 0.7}, "optimize")

        initial_prob = h.probability

        # Validar con éxito
        for _ in range(5):
            engine.validate_hypothesis(
                h.hypothesis_id,
                {"success": True},
                success=True
            )

        # La probabilidad debería aumentar
        assert engine.hypotheses[h.hypothesis_id].probability > initial_prob

    def test_hypothesis_evolution(self):
        """Test evolución de hipótesis"""
        engine = HypothesisEngine()

        # Generar población inicial
        for i in range(20):
            engine.generate_hypothesis(
                {"metric": np.random.random()},
                f"action_{i % 5}"
            )

        initial_generation = engine.current_generation

        # Evolucionar
        engine.evolve_generation()

        # Verificar que evolucionó
        assert engine.current_generation == initial_generation + 1


class TestCoherenceAgent:
    """Tests del agente de coherencia"""

    def test_coherence_check_valid_state(self):
        """Test coherencia con estado válido"""
        agent = CoherenceAgent()

        state = {
            "cpu_usage": 0.7,
            "memory_usage": 0.6,
            "decision_confidence": 0.85,
            "error_budget_consumed": 0.1
        }

        violations = agent.check_coherence(state)

        # No debería haber violaciones
        assert len(violations) == 0
        assert agent.get_coherence_score() == 1.0

    def test_coherence_check_invalid_state(self):
        """Test coherencia con violaciones"""
        agent = CoherenceAgent()

        state = {
            "cpu_usage": 1.5,  # Violación
            "memory_usage": 0.6,
            "decision_confidence": 0.85,
            "error_budget_consumed": 0.95  # Violación
        }

        violations = agent.check_coherence(state)

        # Debería detectar violaciones
        assert len(violations) > 0
        assert agent.get_coherence_score() < 1.0

    def test_conflict_resolution(self):
        """Test resolución de conflictos"""
        agent = CoherenceAgent()

        state = {
            "cpu_usage": 1.2,
            "memory_usage": 0.6,
            "decision_confidence": 0.85,
            "error_budget_consumed": 0.5
        }

        violations = agent.check_coherence(state)
        actions = agent.resolve_conflicts(violations)

        # Debería proponer acciones correctivas
        assert len(actions) > 0
        assert all("type" in a for a in actions)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
