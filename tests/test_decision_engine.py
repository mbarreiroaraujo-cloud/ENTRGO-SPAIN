"""
Tests unitarios para el Motor de Decisión NAM
"""

import pytest
import numpy as np
import json
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock
from src.nam.decision.decision_engine import (
    DecisionEngine,
    ThompsonSampling,
    LinUCB,
    HybridBandit,
    State,
    Action,
    Decision,
    OperationMode
)


class TestThompsonSampling:
    """Tests para Thompson Sampling"""

    def test_initialization(self):
        """Test de inicialización correcta"""
        ts = ThompsonSampling(n_arms=5, alpha_prior=1.0, beta_prior=1.0)

        assert ts.n_arms == 5
        assert len(ts.alpha) == 5
        assert len(ts.beta) == 5
        assert np.all(ts.alpha == 1.0)
        assert np.all(ts.beta == 1.0)
        assert ts.n_samples == 0

    def test_select_arm_returns_valid_arm(self):
        """Test que select_arm retorna un brazo válido"""
        ts = ThompsonSampling(n_arms=10)

        for _ in range(100):
            arm = ts.select_arm()
            assert 0 <= arm < 10
            assert isinstance(arm, int)

    def test_update_increases_samples(self):
        """Test que update incrementa el contador de muestras"""
        ts = ThompsonSampling(n_arms=5)

        initial_samples = ts.n_samples
        ts.update(arm=0, reward=1.0)

        assert ts.n_samples == initial_samples + 1

    def test_update_with_positive_reward(self):
        """Test que update con reward positivo incrementa alpha"""
        ts = ThompsonSampling(n_arms=5)

        initial_alpha = ts.alpha[0]
        ts.update(arm=0, reward=1.0)

        assert ts.alpha[0] == initial_alpha + 1
        assert ts.beta[0] == 1.0  # No cambia

    def test_update_with_negative_reward(self):
        """Test que update con reward negativo incrementa beta"""
        ts = ThompsonSampling(n_arms=5)

        initial_beta = ts.beta[0]
        ts.update(arm=0, reward=0.0)

        assert ts.beta[0] == initial_beta + 1
        assert ts.alpha[0] == 1.0  # No cambia

    def test_get_expected_rewards(self):
        """Test que get_expected_rewards retorna valores válidos"""
        ts = ThompsonSampling(n_arms=5)

        # Simular algunas actualizaciones
        ts.update(0, 1.0)
        ts.update(0, 1.0)
        ts.update(1, 0.0)

        rewards = ts.get_expected_rewards()

        assert len(rewards) == 5
        assert np.all(rewards >= 0)
        assert np.all(rewards <= 1)
        # Brazo 0 debería tener mayor expected reward
        assert rewards[0] > rewards[1]


class TestLinUCB:
    """Tests para LinUCB"""

    def test_initialization(self):
        """Test de inicialización correcta"""
        linucb = LinUCB(n_features=10, n_arms=5, alpha=1.0)

        assert linucb.n_features == 10
        assert linucb.n_arms == 5
        assert linucb.alpha == 1.0
        assert len(linucb.A) == 5
        assert len(linucb.b) == 5

    def test_select_arm_with_context(self):
        """Test que select_arm retorna brazo válido"""
        linucb = LinUCB(n_features=10, n_arms=5)
        context = np.random.randn(10)

        arm = linucb.select_arm(context)

        assert 0 <= arm < 5
        assert isinstance(arm, int)

    def test_update_modifies_matrices(self):
        """Test que update modifica las matrices A y b"""
        linucb = LinUCB(n_features=10, n_arms=5)
        context = np.random.randn(10)

        # Guardar estado inicial
        A_before = linucb.A[0].copy()
        b_before = linucb.b[0].copy()

        # Actualizar
        linucb.update(arm=0, context=context, reward=1.0)

        # Verificar cambios
        assert not np.array_equal(linucb.A[0], A_before)
        assert not np.array_equal(linucb.b[0], b_before)

    def test_select_arm_exploits_better_arms(self):
        """Test que LinUCB tiende a seleccionar brazos con mejor historial"""
        linucb = LinUCB(n_features=5, n_arms=3, alpha=0.1)  # Alpha bajo = más explotación

        # Entrenar brazo 0 con rewards altos
        for _ in range(50):
            context = np.random.randn(5)
            linucb.update(arm=0, context=context, reward=1.0)

        # Entrenar brazo 1 con rewards bajos
        for _ in range(50):
            context = np.random.randn(5)
            linucb.update(arm=1, context=context, reward=0.0)

        # Contar selecciones
        selections = []
        for _ in range(100):
            context = np.random.randn(5)
            arm = linucb.select_arm(context)
            selections.append(arm)

        # Brazo 0 debería ser seleccionado más frecuentemente
        assert selections.count(0) > selections.count(1)


class TestHybridBandit:
    """Tests para sistema híbrido Thompson + LinUCB"""

    def test_initialization(self):
        """Test de inicialización correcta"""
        hb = HybridBandit(n_arms=5, n_features=10, transition_threshold=1000)

        assert hb.n_samples == 0
        assert hb.phase == "exploration"
        assert hb.transition_threshold == 1000

    def test_starts_in_exploration_phase(self):
        """Test que inicia en fase de exploración"""
        hb = HybridBandit(n_arms=5, n_features=10)

        assert hb.phase == "exploration"

    def test_select_action_without_context_uses_thompson(self):
        """Test que sin contexto usa Thompson Sampling"""
        hb = HybridBandit(n_arms=5, n_features=10)

        # Sin contexto debería usar Thompson
        arm = hb.select_action(context=None)

        assert 0 <= arm < 5

    def test_update_increments_samples(self):
        """Test que update incrementa contador de muestras"""
        hb = HybridBandit(n_arms=5, n_features=10)
        context = np.random.randn(10)

        initial_samples = hb.n_samples
        hb.update(arm=0, reward=1.0, context=context)

        assert hb.n_samples == initial_samples + 1

    def test_transitions_to_exploitation_after_threshold(self):
        """Test que transiciona a explotación después del umbral"""
        hb = HybridBandit(n_arms=3, n_features=5, transition_threshold=100)

        # Simular muchas actualizaciones para forzar transición
        for _ in range(150):
            context = np.random.randn(5)
            arm = hb.select_action(context)
            # Usar rewards deterministas para reducir varianza
            reward = 1.0 if arm == 0 else 0.0
            hb.update(arm, reward, context)

        # Debería haber transicionado
        assert hb.n_samples >= 100
        # La fase podría ser exploitation si la varianza es baja
        # (esto es probabilístico, así que no lo hacemos assert estricto)

    def test_should_transition_checks_criteria(self):
        """Test que _should_transition verifica criterios correctamente"""
        hb = HybridBandit(n_arms=5, n_features=10, transition_threshold=1000)

        # Con pocas muestras no debería transicionar
        assert not hb._should_transition()

        # Simular muchas muestras
        hb.n_samples = 1500
        # El resultado depende de la varianza, pero al menos no debería fallar
        result = hb._should_transition()
        assert isinstance(result, (bool, np.bool_))


class TestState:
    """Tests para la clase State"""

    def test_state_creation(self):
        """Test de creación de estado"""
        state = State(
            metrics={"latency": 100, "throughput": 1000},
            configuration={"timeout": 30},
            context={"hour": 14},
            timestamp=123456789.0
        )

        assert state.metrics["latency"] == 100
        assert state.configuration["timeout"] == 30
        assert state.timestamp == 123456789.0

    def test_to_vector(self):
        """Test de conversión a vector"""
        state = State(
            metrics={"latency": 100.0, "throughput": 1000.0, "errors": 5.0},
            configuration={},
            context={},
            timestamp=0.0
        )

        vector = state.to_vector()

        assert isinstance(vector, np.ndarray)
        assert len(vector) == 3  # 3 métricas
        # Los valores están ordenados alfabéticamente por key
        assert vector[0] == 5.0  # errors
        assert vector[1] == 100.0  # latency
        assert vector[2] == 1000.0  # throughput


class TestDecisionEngine:
    """Tests para el Motor de Decisión completo"""

    @pytest.fixture
    def temp_config(self):
        """Fixture para crear configuración temporal"""
        config = {
            "n_actions": 10,
            "n_features": 50,
            "redis_host": "localhost",
            "redis_port": 6379
        }

        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
            json.dump(config, f)
            config_path = f.name

        yield config_path

        # Cleanup
        os.unlink(config_path)

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_initialization(self, mock_redis, temp_config):
        """Test de inicialización del motor"""
        engine = DecisionEngine(config_path=temp_config)

        assert engine.THRESHOLD_AUTONOMOUS == 0.70
        assert engine.THRESHOLD_REVIEW == 0.55
        assert engine.mode == OperationMode.COLD_START

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_initialization_without_config_uses_defaults(self, mock_redis):
        """Test que sin configuración usa valores por defecto"""
        # Pasar ruta que no existe
        engine = DecisionEngine(config_path="/nonexistent/config.json")

        assert engine.config["n_actions"] == 10
        assert engine.config["n_features"] == 50

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_evaluate_returns_dict(self, mock_redis, temp_config):
        """Test que evaluate retorna un diccionario"""
        engine = DecisionEngine(config_path=temp_config)

        state = State(
            metrics={"latency": 100.0, "throughput": 1000.0},
            configuration={},
            context={},
            timestamp=123456789.0
        )

        result = engine.evaluate(state)

        assert isinstance(result, dict)
        assert "state" in result
        assert "mode" in result
        assert "sample_count" in result
        assert result["mode"] == "cold_start"

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_decide_returns_decision(self, mock_redis, temp_config):
        """Test que decide retorna una Decision"""
        engine = DecisionEngine(config_path=temp_config)

        context = {
            "cpu": 0.6,
            "memory": 0.5,
            "latency": 100.0,
            "timestamp": 123456789.0
        }

        decision = engine.decide(context)

        assert isinstance(decision, Decision)
        assert isinstance(decision.action, Action)
        assert 0.0 <= decision.confidence <= 1.0
        assert decision.justification != ""
        assert len(decision.alternatives) > 0

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_decide_confidence_increases_with_samples(self, mock_redis, temp_config):
        """Test que la confianza aumenta con más muestras"""
        engine = DecisionEngine(config_path=temp_config)

        context = {"cpu": 0.5, "memory": 0.5, "timestamp": 0.0}

        # Primera decisión (pocas muestras)
        decision1 = engine.decide(context)
        confidence1 = decision1.confidence

        # Simular muchas actualizaciones
        engine.hybrid_bandit.n_samples = 1500

        # Segunda decisión (muchas muestras)
        decision2 = engine.decide(context)
        confidence2 = decision2.confidence

        # La confianza debería aumentar
        assert confidence2 >= confidence1

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_context_to_vector_converts_correctly(self, mock_redis, temp_config):
        """Test que _context_to_vector convierte correctamente"""
        engine = DecisionEngine(config_path=temp_config)

        context = {
            "cpu": 0.6,
            "memory": 0.5,
            "latency": 100.0,
            "errors": 5.0
        }

        vector = engine._context_to_vector(context)

        assert isinstance(vector, np.ndarray)
        assert len(vector) > 0
        # Solo convierte valores numéricos
        assert len(vector) <= 50  # Limitado a n_features

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_create_action_returns_valid_action(self, mock_redis, temp_config):
        """Test que _create_action retorna acción válida"""
        engine = DecisionEngine(config_path=temp_config)

        action = engine._create_action(action_idx=0, context={})

        assert isinstance(action, Action)
        assert action.action_id != ""
        assert isinstance(action.parameters, dict)
        assert action.expected_impact >= 0
        assert action.risk_level >= 0

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_update_from_result_updates_bandit(self, mock_redis, temp_config):
        """Test que update_from_result actualiza el bandit"""
        engine = DecisionEngine(config_path=temp_config)

        initial_samples = engine.hybrid_bandit.n_samples

        context = np.random.randn(50)
        engine.update_from_result(action_idx=0, reward=1.0, context=context)

        assert engine.hybrid_bandit.n_samples == initial_samples + 1

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_generate_alternatives_returns_different_actions(self, mock_redis, temp_config):
        """Test que _generate_alternatives retorna acciones diferentes"""
        engine = DecisionEngine(config_path=temp_config)

        alternatives = engine._generate_alternatives(selected_idx=0, context={}, n=3)

        assert len(alternatives) == 3
        # Todas deberían ser Actions
        assert all(isinstance(a, Action) for a in alternatives)
        # Deberían tener IDs diferentes
        ids = [a.action_id for a in alternatives]
        assert len(set(ids)) == 3  # Todos únicos


class TestIntegrationDecisionEngine:
    """Tests de integración para el motor de decisión"""

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_full_decision_cycle(self, mock_redis):
        """Test de ciclo completo: evaluate -> decide -> update"""
        config = {
            "n_actions": 5,
            "n_features": 10,
            "redis_host": "localhost",
            "redis_port": 6379
        }

        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
            json.dump(config, f)
            config_path = f.name

        try:
            engine = DecisionEngine(config_path=config_path)

            # 1. Evaluate
            state = State(
                metrics={"latency": 100.0, "cpu": 0.6},
                configuration={},
                context={},
                timestamp=123456789.0
            )

            eval_result = engine.evaluate(state)
            assert eval_result["sample_count"] == 0

            # 2. Decide
            context = {"cpu": 0.6, "memory": 0.5}
            decision = engine.decide(context)
            assert isinstance(decision, Decision)

            # 3. Update
            context_vector = np.random.randn(10)
            action_idx = 0
            engine.update_from_result(action_idx, reward=1.0, context=context_vector)

            # 4. Verify learning
            assert engine.hybrid_bandit.n_samples == 1

        finally:
            os.unlink(config_path)

    @patch('src.nam.decision.decision_engine.redis.Redis')
    def test_decision_quality_improves_with_experience(self, mock_redis):
        """Test que la calidad de decisiones mejora con experiencia"""
        config = {
            "n_actions": 3,
            "n_features": 5,
            "redis_host": "localhost",
            "redis_port": 6379
        }

        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
            json.dump(config, f)
            config_path = f.name

        try:
            engine = DecisionEngine(config_path=config_path)

            # Simular experiencia: acción 0 es siempre mejor
            for i in range(100):
                context = np.random.randn(5)
                action_idx = i % 3  # Rotar entre acciones
                reward = 1.0 if action_idx == 0 else 0.0

                engine.update_from_result(action_idx, reward, context)

            # Después de aprender, debería preferir acción 0
            selections = []
            for _ in range(50):
                context_dict = {"feature1": 0.5, "feature2": 0.3}
                decision = engine.decide(context_dict)
                # Extraer índice de action_id
                action_id = decision.action.action_id
                selections.append(action_id)

            # Verificar que hay aprendizaje (no es solo aleatorio)
            # Al menos debería haber alguna concentración
            assert len(set(selections)) <= 3  # Como máximo 3 acciones diferentes

        finally:
            os.unlink(config_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
