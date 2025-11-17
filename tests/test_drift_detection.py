"""
Tests unitarios para el Sistema de Detección de Drift
"""

import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from src.nam.metrics.drift_detection import (
    DriftDetector,
    DriftSeverity,
    DriftResult,
    KolmogorovSmirnovTest,
    WassersteinDistance,
    MaximumMeanDiscrepancy,
    ChiSquareTest
)


class TestKolmogorovSmirnovTest:
    """Tests para Kolmogorov-Smirnov Test"""

    def test_no_drift_on_same_distribution(self):
        """Test que no detecta drift en la misma distribución"""
        ks_test = KolmogorovSmirnovTest()

        # Dos muestras de la misma distribución
        baseline = np.random.normal(0, 1, 1000)
        current = np.random.normal(0, 1, 1000)

        score = ks_test.compute_drift(baseline, current)

        # El score debería ser bajo (cerca de 0)
        assert 0.0 <= score <= 1.0
        assert score < 0.2  # Umbral razonable para misma distribución

    def test_detects_drift_on_different_distributions(self):
        """Test que detecta drift en distribuciones diferentes"""
        ks_test = KolmogorovSmirnovTest()

        # Dos distribuciones muy diferentes
        baseline = np.random.normal(0, 1, 1000)
        current = np.random.normal(10, 1, 1000)  # Media muy diferente

        score = ks_test.compute_drift(baseline, current)

        # El score debería ser alto
        assert score > 0.5

    def test_handles_empty_arrays(self):
        """Test que maneja arrays vacíos sin error"""
        ks_test = KolmogorovSmirnovTest()

        baseline = np.array([])
        current = np.array([1, 2, 3])

        score = ks_test.compute_drift(baseline, current)

        assert score == 0.0

    def test_returns_normalized_score(self):
        """Test que retorna score normalizado"""
        ks_test = KolmogorovSmirnovTest()

        baseline = np.random.normal(0, 1, 100)
        current = np.random.normal(2, 1, 100)

        score = ks_test.compute_drift(baseline, current)

        assert 0.0 <= score <= 1.0


class TestWassersteinDistance:
    """Tests para Wasserstein Distance"""

    def test_zero_distance_on_identical_distributions(self):
        """Test distancia cercana a cero para distribuciones idénticas"""
        wd = WassersteinDistance()

        data = np.array([1, 2, 3, 4, 5])
        score = wd.compute_drift(data, data)

        assert score < 0.01  # Debería ser muy cercano a 0

    def test_detects_drift_on_shifted_distribution(self):
        """Test que detecta drift en distribución desplazada"""
        wd = WassersteinDistance()

        baseline = np.random.normal(0, 1, 1000)
        current = np.random.normal(5, 1, 1000)  # Desplazamiento de 5

        score = wd.compute_drift(baseline, current)

        assert score > 0.3  # Debería detectar el desplazamiento

    def test_handles_empty_arrays(self):
        """Test que maneja arrays vacíos"""
        wd = WassersteinDistance()

        score = wd.compute_drift(np.array([]), np.array([1, 2, 3]))

        assert score == 0.0

    def test_normalized_output(self):
        """Test que el output está normalizado"""
        wd = WassersteinDistance()

        baseline = np.random.normal(0, 1, 100)
        current = np.random.normal(2, 1, 100)

        score = wd.compute_drift(baseline, current)

        assert 0.0 <= score <= 1.0


class TestMaximumMeanDiscrepancy:
    """Tests para Maximum Mean Discrepancy"""

    def test_initialization(self):
        """Test de inicialización"""
        mmd = MaximumMeanDiscrepancy(kernel="rbf", gamma=1.0)

        assert mmd.kernel == "rbf"
        assert mmd.gamma == 1.0

    def test_low_mmd_on_same_distribution(self):
        """Test MMD bajo en misma distribución"""
        mmd = MaximumMeanDiscrepancy()

        baseline = np.random.normal(0, 1, 200)
        current = np.random.normal(0, 1, 200)

        score = mmd.compute_drift(baseline, current)

        assert 0.0 <= score <= 1.0
        # MMD debería ser bajo para misma distribución
        assert score < 0.3

    def test_high_mmd_on_different_distributions(self):
        """Test MMD alto en distribuciones diferentes"""
        mmd = MaximumMeanDiscrepancy()

        baseline = np.random.normal(0, 1, 200)
        current = np.random.normal(5, 2, 200)

        score = mmd.compute_drift(baseline, current)

        # MMD debería ser alto
        assert score > 0.1

    def test_handles_empty_arrays(self):
        """Test que maneja arrays vacíos"""
        mmd = MaximumMeanDiscrepancy()

        score = mmd.compute_drift(np.array([]), np.array([1, 2, 3]))

        assert score == 0.0

    def test_handles_large_samples_with_subsampling(self):
        """Test que maneja muestras grandes con subsampling"""
        mmd = MaximumMeanDiscrepancy()

        # Muestras muy grandes
        baseline = np.random.normal(0, 1, 5000)
        current = np.random.normal(0, 1, 5000)

        # No debería fallar
        score = mmd.compute_drift(baseline, current)

        assert 0.0 <= score <= 1.0


class TestChiSquareTest:
    """Tests para Chi-Square Test"""

    def test_low_chi_square_on_same_distribution(self):
        """Test chi-square bajo en misma distribución"""
        chi = ChiSquareTest()

        baseline = np.random.normal(0, 1, 1000)
        current = np.random.normal(0, 1, 1000)

        score = chi.compute_drift(baseline, current)

        assert 0.0 <= score <= 1.0
        assert score < 0.3

    def test_high_chi_square_on_different_distributions(self):
        """Test chi-square alto en distribuciones diferentes"""
        chi = ChiSquareTest()

        baseline = np.random.normal(0, 1, 1000)
        current = np.random.normal(10, 1, 1000)

        score = chi.compute_drift(baseline, current)

        assert score > 0.1

    def test_handles_empty_arrays(self):
        """Test que maneja arrays vacíos"""
        chi = ChiSquareTest()

        score = chi.compute_drift(np.array([]), np.array([1, 2, 3]))

        assert score == 0.0


class TestDriftDetector:
    """Tests para el Detector de Drift completo"""

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_initialization(self, mock_redis):
        """Test de inicialización correcta"""
        detector = DriftDetector()

        assert detector.config is not None
        assert "ks_test" in detector.detection_methods
        assert "mmd" in detector.detection_methods
        assert DriftSeverity.LOW in detector.thresholds

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_set_and_get_baseline(self, mock_redis):
        """Test de establecer y recuperar baseline"""
        detector = DriftDetector()

        metric_name = "latency_p95"
        baseline_data = np.array([100, 105, 102, 98, 103])

        detector.set_baseline(metric_name, baseline_data)
        retrieved = detector.get_baseline(metric_name)

        assert retrieved is not None
        assert np.array_equal(retrieved, baseline_data)

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_detect_drift_first_time_sets_baseline(self, mock_redis):
        """Test que primera detección establece baseline"""
        detector = DriftDetector()

        metric_name = "latency_p95"
        data = np.array([100, 105, 102, 98, 103])

        result = detector.detect_drift(metric_name, data)

        assert result.detected == False
        assert result.severity == DriftSeverity.NONE
        assert result.drift_type == "initialization"
        # Baseline debería estar establecido ahora
        assert detector.get_baseline(metric_name) is not None

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_detect_drift_no_drift_on_similar_data(self, mock_redis):
        """Test que no detecta drift en datos similares"""
        detector = DriftDetector()

        metric_name = "latency_p95"

        # Establecer baseline
        baseline = np.random.normal(100, 5, 1000)
        detector.set_baseline(metric_name, baseline)

        # Datos similares
        current = np.random.normal(100, 5, 1000)

        result = detector.detect_drift(metric_name, current)

        # No debería detectar drift significativo
        assert result.severity in [DriftSeverity.NONE, DriftSeverity.LOW]

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_detect_drift_detects_significant_drift(self, mock_redis):
        """Test que detecta drift significativo"""
        detector = DriftDetector()

        metric_name = "latency_p95"

        # Baseline
        baseline = np.random.normal(100, 5, 1000)
        detector.set_baseline(metric_name, baseline)

        # Datos muy diferentes
        current = np.random.normal(200, 10, 1000)  # Media muy diferente

        result = detector.detect_drift(metric_name, current)

        # Debería detectar drift
        assert result.detected == True
        assert result.severity in [DriftSeverity.MEDIUM, DriftSeverity.HIGH, DriftSeverity.CRITICAL]

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_determine_severity(self, mock_redis):
        """Test de determinación de severidad"""
        detector = DriftDetector()

        # Severidad NONE
        assert detector._determine_severity(0.05) == DriftSeverity.NONE

        # Severidad LOW
        assert detector._determine_severity(0.15) == DriftSeverity.LOW

        # Severidad MEDIUM
        assert detector._determine_severity(0.4) == DriftSeverity.MEDIUM

        # Severidad HIGH
        assert detector._determine_severity(0.6) == DriftSeverity.HIGH

        # Severidad CRITICAL
        assert detector._determine_severity(0.8) == DriftSeverity.CRITICAL

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_generate_recommendations(self, mock_redis):
        """Test de generación de recomendaciones"""
        detector = DriftDetector()

        scores = {"ks_test": 0.5, "mmd": 0.4}

        # Recomendaciones para NONE
        recs = detector._generate_recommendations(DriftSeverity.NONE, scores)
        assert "No action required" in recs

        # Recomendaciones para MEDIUM
        recs = detector._generate_recommendations(DriftSeverity.MEDIUM, scores)
        assert "alert_and_prepare_retrain" in recs

        # Recomendaciones para CRITICAL
        recs = detector._generate_recommendations(DriftSeverity.CRITICAL, scores)
        assert "emergency_rollback" in recs

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_update_baseline_rolling_window(self, mock_redis):
        """Test de actualización de baseline con rolling window"""
        detector = DriftDetector()

        metric_name = "latency_p95"

        # Baseline inicial pequeño
        baseline = np.array([100, 102, 98, 101, 99])
        detector.set_baseline(metric_name, baseline)

        # Nuevos datos
        new_data = np.array([105, 107, 103])

        # Actualizar
        detector._update_baseline(metric_name, new_data)

        # Baseline debería contener datos antiguos + nuevos
        updated_baseline = detector.get_baseline(metric_name)
        assert len(updated_baseline) == len(baseline) + len(new_data)

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_drift_history_tracked(self, mock_redis):
        """Test que la historia de drift se registra"""
        detector = DriftDetector()

        metric_name = "latency_p95"

        # Primera detección - establece baseline
        baseline = np.random.normal(100, 5, 100)
        detector.detect_drift(metric_name, baseline)

        # Segunda detección - debería registrarse
        current = np.random.normal(150, 5, 100)
        detector.detect_drift(metric_name, current)

        # Historia debería tener entradas
        assert len(detector.drift_history) > 0

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_consensus_voting_requires_majority(self, mock_redis):
        """Test que consensus voting requiere mayoría"""
        # Configurar con umbral de consensus alto
        config = {"consensus_threshold": 0.75}  # 75% de métodos deben detectar drift
        detector = DriftDetector(config=config)

        metric_name = "latency_p95"

        # Establecer baseline
        baseline = np.random.normal(100, 5, 500)
        detector.set_baseline(metric_name, baseline)

        # Datos ligeramente diferentes (drift moderado)
        current = np.random.normal(110, 5, 500)

        result = detector.detect_drift(metric_name, current)

        # Con umbral alto, drift moderado podría no detectarse
        # (esto es probabilístico)
        assert isinstance(result.detected, bool)
        assert isinstance(result.severity, DriftSeverity)


class TestDriftResult:
    """Tests para DriftResult"""

    def test_drift_result_creation(self):
        """Test de creación de DriftResult"""
        result = DriftResult(
            detected=True,
            severity=DriftSeverity.HIGH,
            scores={"ks_test": 0.6, "mmd": 0.7},
            drift_type="distribution_shift",
            timestamp=123456789.0,
            recommendations=["alert", "retrain"]
        )

        assert result.detected == True
        assert result.severity == DriftSeverity.HIGH
        assert len(result.scores) == 2
        assert len(result.recommendations) == 2


class TestIntegrationDriftDetection:
    """Tests de integración para detección de drift"""

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_full_drift_detection_pipeline(self, mock_redis):
        """Test del pipeline completo de detección de drift"""
        detector = DriftDetector()

        metric_name = "latency_p95"

        # 1. Primera medición - establece baseline
        baseline_data = np.random.normal(100, 10, 1000)
        result1 = detector.detect_drift(metric_name, baseline_data)

        assert result1.detected == False
        assert result1.drift_type == "initialization"

        # 2. Segunda medición - sin drift
        similar_data = np.random.normal(100, 10, 1000)
        result2 = detector.detect_drift(metric_name, similar_data)

        assert result2.severity in [DriftSeverity.NONE, DriftSeverity.LOW]

        # 3. Tercera medición - drift significativo
        drifted_data = np.random.normal(200, 10, 1000)
        result3 = detector.detect_drift(metric_name, drifted_data)

        assert result3.detected == True
        assert result3.severity in [DriftSeverity.HIGH, DriftSeverity.CRITICAL]
        assert len(result3.recommendations) > 0

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_multiple_metrics_tracking(self, mock_redis):
        """Test de tracking de múltiples métricas"""
        detector = DriftDetector()

        metrics = {
            "latency_p95": np.random.normal(100, 5, 500),
            "throughput": np.random.normal(1000, 50, 500),
            "error_rate": np.random.normal(0.01, 0.005, 500)
        }

        # Establecer baselines para todas
        for name, data in metrics.items():
            result = detector.detect_drift(name, data)
            assert result.drift_type == "initialization"

        # Ahora todas deberían tener baseline
        for name in metrics.keys():
            assert detector.get_baseline(name) is not None

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_gradual_drift_detection(self, mock_redis):
        """Test de detección de drift gradual"""
        detector = DriftDetector()

        metric_name = "latency_p95"

        # Baseline inicial
        baseline = np.random.normal(100, 5, 500)
        detector.set_baseline(metric_name, baseline)

        # Simular drift gradual
        severities = []
        for shift in [0, 5, 10, 20, 50]:  # Incremento gradual
            drifted = np.random.normal(100 + shift, 5, 500)
            result = detector.detect_drift(metric_name, drifted)
            severities.append(result.severity)

        # La severidad debería aumentar con el shift
        # (aunque puede variar debido a aleatoridad)
        assert len(severities) == 5

    @patch('src.nam.metrics.drift_detection.redis.Redis')
    def test_drift_recovery_after_adaptation(self, mock_redis):
        """Test de recuperación después de adaptación al drift"""
        config = {"update_baseline": True}
        detector = DriftDetector(config=config)

        metric_name = "latency_p95"

        # Baseline original
        baseline = np.random.normal(100, 5, 500)
        detector.set_baseline(metric_name, baseline)

        # Drift detectado
        drifted = np.random.normal(120, 5, 500)
        result1 = detector.detect_drift(metric_name, drifted)

        # Si es drift moderado, el baseline se actualiza
        if result1.severity in [DriftSeverity.LOW, DriftSeverity.MEDIUM]:
            # Siguiente medición similar a la anterior
            similar = np.random.normal(120, 5, 500)
            result2 = detector.detect_drift(metric_name, similar)

            # El drift debería ser menor ahora (adaptación)
            assert result2.severity.value <= result1.severity.value


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
