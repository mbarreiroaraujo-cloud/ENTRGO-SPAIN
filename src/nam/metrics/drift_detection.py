"""
NAM Drift Detection System
Implementa detección proactiva de drift según especificaciones v3 GOLD
Usa múltiples tests estadísticos con consensus voting
"""

import numpy as np
import json
import argparse
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
from scipy import stats
from collections import deque
import redis


class DriftSeverity(Enum):
    """Niveles de severidad del drift"""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class DriftResult:
    """Resultado de detección de drift"""
    detected: bool
    severity: DriftSeverity
    scores: Dict[str, float]
    drift_type: str
    timestamp: float
    recommendations: List[str]


class KolmogorovSmirnovTest:
    """Test de Kolmogorov-Smirnov para detección de drift"""

    def compute_drift(self, baseline: np.ndarray, current: np.ndarray) -> float:
        """Computa KS statistic entre distribuciones"""
        if len(baseline) == 0 or len(current) == 0:
            return 0.0

        statistic, p_value = stats.ks_2samp(baseline, current)
        # Retornar statistic (0-1, mayor = más drift)
        return statistic


class WassersteinDistance:
    """Distancia de Wasserstein (Earth Mover's Distance)"""

    def compute_drift(self, baseline: np.ndarray, current: np.ndarray) -> float:
        """Computa distancia de Wasserstein"""
        if len(baseline) == 0 or len(current) == 0:
            return 0.0

        distance = stats.wasserstein_distance(baseline, current)

        # Normalizar a rango 0-1
        # Usar percentil 99 de baseline como referencia
        ref_scale = np.percentile(np.abs(baseline), 99)
        if ref_scale > 0:
            normalized = min(distance / ref_scale, 1.0)
        else:
            normalized = 0.0

        return normalized


class MaximumMeanDiscrepancy:
    """Maximum Mean Discrepancy (MMD) para detección de drift"""

    def __init__(self, kernel: str = "rbf", gamma: float = 1.0):
        self.kernel = kernel
        self.gamma = gamma

    def _rbf_kernel(self, X: np.ndarray, Y: np.ndarray) -> float:
        """RBF kernel"""
        XX = np.dot(X, X.T)
        YY = np.dot(Y, Y.T)
        XY = np.dot(X, Y.T)

        X_sqnorms = np.diag(XX).reshape(-1, 1)
        Y_sqnorms = np.diag(YY).reshape(-1, 1)

        K_XX = np.exp(-self.gamma * (X_sqnorms + X_sqnorms.T - 2 * XX))
        K_YY = np.exp(-self.gamma * (Y_sqnorms + Y_sqnorms.T - 2 * YY))
        K_XY = np.exp(-self.gamma * (X_sqnorms + Y_sqnorms.T - 2 * XY))

        return K_XX, K_YY, K_XY

    def compute_drift(self, baseline: np.ndarray, current: np.ndarray) -> float:
        """Computa MMD entre distribuciones"""
        if len(baseline) == 0 or len(current) == 0:
            return 0.0

        # Reshape si es 1D
        if baseline.ndim == 1:
            baseline = baseline.reshape(-1, 1)
        if current.ndim == 1:
            current = current.reshape(-1, 1)

        # Subsample si es muy grande
        max_samples = 1000
        if len(baseline) > max_samples:
            indices = np.random.choice(len(baseline), max_samples, replace=False)
            baseline = baseline[indices]
        if len(current) > max_samples:
            indices = np.random.choice(len(current), max_samples, replace=False)
            current = current[indices]

        K_XX, K_YY, K_XY = self._rbf_kernel(baseline, current)

        m = len(baseline)
        n = len(current)

        mmd2 = (np.sum(K_XX) / (m * m) +
                np.sum(K_YY) / (n * n) -
                2 * np.sum(K_XY) / (m * n))

        # MMD puede ser negativo por ruido numérico, tomar max con 0
        mmd = np.sqrt(max(mmd2, 0))

        # Normalizar a rango 0-1 (heurístico)
        return min(mmd * 10, 1.0)


class ChiSquareTest:
    """Test de Chi-cuadrado para datos discretos"""

    def compute_drift(self, baseline: np.ndarray, current: np.ndarray) -> float:
        """Computa Chi-square statistic"""
        if len(baseline) == 0 or len(current) == 0:
            return 0.0

        # Discretizar en bins
        all_data = np.concatenate([baseline, current])
        bins = min(int(np.sqrt(len(all_data))), 50)

        hist_baseline, edges = np.histogram(baseline, bins=bins, density=True)
        hist_current, _ = np.histogram(current, bins=edges, density=True)

        # Evitar valores exactamente cero
        hist_baseline = hist_baseline + 1e-10
        hist_current = hist_current + 1e-10

        # Normalizar para que sumen lo mismo
        hist_baseline = hist_baseline / np.sum(hist_baseline)
        hist_current = hist_current / np.sum(hist_current)

        # Chi-square test
        chi2, p_value = stats.chisquare(hist_current, hist_baseline)

        # Normalizar (heurístico)
        normalized = min(chi2 / (bins * 10), 1.0)

        return normalized


class DriftDetector:
    """
    Sistema de Detección de Drift Multi-método
    Usa consensus voting según especificaciones NAM
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or self._default_config()

        # Inicializar métodos de detección
        self.detection_methods = {
            'ks_test': KolmogorovSmirnovTest(),
            'chi_square': ChiSquareTest(),
            'mmd': MaximumMeanDiscrepancy(),
            'wasserstein': WassersteinDistance()
        }

        # Umbrales según especificaciones
        self.thresholds = {
            DriftSeverity.LOW: 0.1,
            DriftSeverity.MEDIUM: 0.3,
            DriftSeverity.HIGH: 0.5,
            DriftSeverity.CRITICAL: 0.7
        }

        # Almacenamiento de distribuciones baseline
        self.baselines = {}

        # Redis para comunicación
        self.redis_client = redis.Redis(
            host=self.config.get("redis_host", "localhost"),
            port=self.config.get("redis_port", 6379),
            decode_responses=False  # Para almacenar arrays numpy
        )

        # Historia de drift
        self.drift_history = deque(maxlen=1000)

    def _default_config(self) -> Dict:
        """Configuración por defecto"""
        return {
            "redis_host": "localhost",
            "redis_port": 6379,
            "consensus_threshold": 0.5,  # 50% de métodos deben detectar drift
            "baseline_window": 10000,  # Muestras para baseline
            "update_baseline": True
        }

    def set_baseline(self, metric_name: str, data: np.ndarray):
        """Establece distribución baseline para una métrica"""
        self.baselines[metric_name] = data

        # Guardar en Redis para persistencia
        self.redis_client.set(
            f"nam:baseline:{metric_name}",
            data.tobytes()
        )

    def get_baseline(self, metric_name: str) -> Optional[np.ndarray]:
        """Recupera baseline de una métrica"""
        if metric_name in self.baselines:
            return self.baselines[metric_name]

        # Intentar recuperar de Redis
        baseline_bytes = self.redis_client.get(f"nam:baseline:{metric_name}")
        if baseline_bytes:
            baseline = np.frombuffer(baseline_bytes, dtype=np.float64)
            self.baselines[metric_name] = baseline
            return baseline

        return None

    def detect_drift(self, metric_name: str, current_data: np.ndarray) -> DriftResult:
        """
        Detecta drift usando múltiples métodos con consensus voting
        Implementa estrategia según especificaciones v3 GOLD
        """
        baseline = self.get_baseline(metric_name)

        if baseline is None:
            # Primera vez - establecer baseline
            self.set_baseline(metric_name, current_data)
            return DriftResult(
                detected=False,
                severity=DriftSeverity.NONE,
                scores={},
                drift_type="initialization",
                timestamp=np.datetime64('now').astype(float),
                recommendations=["Baseline established"]
            )

        # Ejecutar todos los métodos de detección
        drift_scores = {}
        for method_name, method in self.detection_methods.items():
            try:
                score = method.compute_drift(baseline, current_data)
                drift_scores[method_name] = score
            except Exception as e:
                print(f"Error in {method_name}: {e}")
                drift_scores[method_name] = 0.0

        # Consensus voting
        threshold = self.thresholds[DriftSeverity.LOW]
        n_detected = sum(1 for score in drift_scores.values() if score > threshold)
        consensus_ratio = n_detected / len(drift_scores)

        drift_detected = consensus_ratio > self.config["consensus_threshold"]

        # Determinar severidad basada en scores promedio
        avg_score = np.mean(list(drift_scores.values()))
        severity = self._determine_severity(avg_score)

        # Generar recomendaciones
        recommendations = self._generate_recommendations(severity, drift_scores)

        result = DriftResult(
            detected=drift_detected,
            severity=severity,
            scores=drift_scores,
            drift_type="distribution_shift",
            timestamp=np.datetime64('now').astype(float),
            recommendations=recommendations
        )

        # Registrar en historia
        self.drift_history.append({
            "metric": metric_name,
            "result": result,
            "avg_score": avg_score
        })

        # Publicar evento si se detectó drift
        if drift_detected:
            self._publish_drift_event(metric_name, result)

        # Actualizar baseline si es moderado (rolling update)
        if severity in [DriftSeverity.LOW, DriftSeverity.MEDIUM] and \
           self.config.get("update_baseline", True):
            self._update_baseline(metric_name, current_data)

        return result

    def _determine_severity(self, avg_score: float) -> DriftSeverity:
        """Determina severidad basada en score promedio"""
        if avg_score >= self.thresholds[DriftSeverity.CRITICAL]:
            return DriftSeverity.CRITICAL
        elif avg_score >= self.thresholds[DriftSeverity.HIGH]:
            return DriftSeverity.HIGH
        elif avg_score >= self.thresholds[DriftSeverity.MEDIUM]:
            return DriftSeverity.MEDIUM
        elif avg_score >= self.thresholds[DriftSeverity.LOW]:
            return DriftSeverity.LOW
        else:
            return DriftSeverity.NONE

    def _generate_recommendations(self, severity: DriftSeverity,
                                   scores: Dict[str, float]) -> List[str]:
        """Genera recomendaciones según severidad"""
        recommendations = []

        if severity == DriftSeverity.NONE:
            recommendations.append("No action required")

        elif severity == DriftSeverity.LOW:
            recommendations.append("log_and_monitor")
            recommendations.append("Continue normal operation")

        elif severity == DriftSeverity.MEDIUM:
            recommendations.append("alert_and_prepare_retrain")
            recommendations.append("Increase monitoring frequency")
            recommendations.append("Prepare model retraining")

        elif severity == DriftSeverity.HIGH:
            recommendations.append("immediate_retrain_and_fallback")
            recommendations.append("Activate Thompson Sampling for re-exploration")
            recommendations.append("Consider rollback to previous configuration")

        elif severity == DriftSeverity.CRITICAL:
            recommendations.append("emergency_rollback")
            recommendations.append("Immediate human review required")
            recommendations.append("Halt autonomous decisions")

        # Añadir método más sensible
        max_score_method = max(scores.items(), key=lambda x: x[1])
        recommendations.append(f"Most sensitive test: {max_score_method[0]} ({max_score_method[1]:.3f})")

        return recommendations

    def _update_baseline(self, metric_name: str, new_data: np.ndarray):
        """Actualiza baseline con rolling window"""
        baseline = self.get_baseline(metric_name)

        if baseline is None:
            return

        # Combinar baseline anterior con nuevos datos (rolling)
        max_size = self.config.get("baseline_window", 10000)
        combined = np.concatenate([baseline, new_data])

        # Mantener solo últimas N muestras
        if len(combined) > max_size:
            combined = combined[-max_size:]

        self.set_baseline(metric_name, combined)

    def _publish_drift_event(self, metric_name: str, result: DriftResult):
        """Publica evento de drift detectado"""
        event = {
            "type": "drift_detected",
            "metric": metric_name,
            "severity": result.severity.value,
            "scores": result.scores,
            "recommendations": result.recommendations,
            "timestamp": result.timestamp
        }

        self.redis_client.publish(
            "nam:drift:stream",
            json.dumps(event)
        )


def main():
    """CLI para detección de drift"""
    parser = argparse.ArgumentParser(description="NAM Drift Detection")
    parser.add_argument("command", choices=["check", "set_baseline", "status"])
    parser.add_argument("--metrics", type=str, help="Métricas actuales (JSON)")
    parser.add_argument("--metric-name", type=str, help="Nombre de la métrica")
    parser.add_argument("--baseline-data", type=str, help="Datos baseline (JSON array)")

    args = parser.parse_args()

    detector = DriftDetector()

    if args.command == "check":
        if not args.metrics:
            print(json.dumps({"error": "Metrics required"}))
            return

        metrics = json.loads(args.metrics)

        results = {}
        for metric_name, values in metrics.items():
            if not isinstance(values, list):
                values = [values]

            current_data = np.array(values, dtype=np.float64)
            result = detector.detect_drift(metric_name, current_data)

            results[metric_name] = {
                "drift_detected": result.detected,
                "severity": result.severity.value,
                "scores": result.scores,
                "recommendations": result.recommendations
            }

        print(json.dumps(results, indent=2))

    elif args.command == "set_baseline":
        if not args.metric_name or not args.baseline_data:
            print(json.dumps({"error": "Metric name and baseline data required"}))
            return

        baseline = np.array(json.loads(args.baseline_data), dtype=np.float64)
        detector.set_baseline(args.metric_name, baseline)

        print(json.dumps({
            "status": "success",
            "metric": args.metric_name,
            "baseline_size": len(baseline)
        }))

    elif args.command == "status":
        history_summary = {
            "total_checks": len(detector.drift_history),
            "recent_drifts": []
        }

        for entry in list(detector.drift_history)[-10:]:
            history_summary["recent_drifts"].append({
                "metric": entry["metric"],
                "severity": entry["result"].severity.value,
                "avg_score": entry["avg_score"]
            })

        print(json.dumps(history_summary, indent=2))


if __name__ == "__main__":
    main()
