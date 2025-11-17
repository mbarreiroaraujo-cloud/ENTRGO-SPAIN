"""
Motor de Hipótesis Evolutivas - Sistema NAM
Generación, validación y evolución de hipótesis según especificaciones v3 GOLD Capítulo 5
"""

import numpy as np
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import random
from collections import deque
import redis


class HypothesisStatus(Enum):
    """Estados de una hipótesis"""
    PROPOSED = "proposed"
    VALIDATING = "validating"
    VALIDATED = "validated"
    REJECTED = "rejected"
    EVOLVED = "evolved"


@dataclass
class Hypothesis:
    """Hipótesis H(s,a) → outcome"""
    hypothesis_id: str
    state_pattern: Dict[str, any]
    action: str
    predicted_outcome: Dict[str, float]
    probability: float  # Probabilidad bayesiana de ser correcta
    evidence_count: int
    successes: int
    failures: int
    status: HypothesisStatus
    generation: int  # Generación en algoritmo genético
    fitness: float
    parents: List[str]  # IDs de hipótesis padres (para genealogía)
    metadata: Dict[str, any]

    def update_probability(self):
        """Actualización Bayesiana de probabilidad"""
        # Beta distribution posterior
        alpha = self.successes + 1
        beta = self.failures + 1
        self.probability = alpha / (alpha + beta)

    def calculate_fitness(self):
        """Calcula fitness para algoritmo genético"""
        # Fitness = accuracy * coverage - complexity_penalty
        if self.evidence_count == 0:
            accuracy = 0.5
        else:
            accuracy = self.successes / self.evidence_count

        coverage = min(self.evidence_count / 100.0, 1.0)
        complexity = len(str(self.state_pattern)) / 1000.0

        self.fitness = (accuracy * 0.6 + coverage * 0.3) - (complexity * 0.1)
        return self.fitness


class HypothesisEngine:
    """
    Motor de Hipótesis Evolutivas
    Implementa generación, ranking, validación y evolución de hipótesis
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or self._default_config()

        # Pool de hipótesis activas
        self.hypotheses: Dict[str, Hypothesis] = {}

        # Historia de hipótesis (incluye rechazadas)
        self.history = deque(maxlen=10000)

        # Generación actual del algoritmo genético
        self.current_generation = 0

        # Redis para comunicación
        self.redis_client = redis.Redis(
            host=self.config.get("redis_host", "localhost"),
            port=self.config.get("redis_port", 6379),
            decode_responses=True
        )

        # Contador de IDs
        self.next_id = 0

    def _default_config(self) -> Dict:
        """Configuración por defecto"""
        return {
            "max_hypotheses": 100,
            "min_probability": 0.3,  # Poda automática p < 0.3
            "evolution_rate": 0.1,  # 10% mutación
            "crossover_rate": 0.7,  # 70% crossover
            "elite_size": 10,  # Hipótesis élite preservadas
            "tournament_size": 5,
            "min_evidence": 10,  # Evidencia mínima para validación
            "redis_host": "localhost",
            "redis_port": 6379
        }

    def generate_hypothesis(
        self,
        state: Dict[str, any],
        action: str,
        outcome: Optional[Dict[str, float]] = None
    ) -> Hypothesis:
        """
        Genera nueva hipótesis H(s,a) → outcome
        """
        hypothesis_id = f"H_{self.next_id:06d}"
        self.next_id += 1

        # Extraer patrón del estado (generalización)
        state_pattern = self._generalize_state(state)

        # Predecir outcome si no se proporciona
        if outcome is None:
            outcome = self._predict_outcome(state_pattern, action)

        hypothesis = Hypothesis(
            hypothesis_id=hypothesis_id,
            state_pattern=state_pattern,
            action=action,
            predicted_outcome=outcome,
            probability=0.5,  # Prior uniforme
            evidence_count=0,
            successes=0,
            failures=0,
            status=HypothesisStatus.PROPOSED,
            generation=self.current_generation,
            fitness=0.0,
            parents=[],
            metadata={"created_at": np.datetime64('now').astype(str)}
        )

        hypothesis.calculate_fitness()

        # Añadir al pool
        self.hypotheses[hypothesis_id] = hypothesis
        self.history.append(hypothesis)

        # Publicar evento
        self._publish_event("hypothesis_generated", hypothesis)

        return hypothesis

    def _generalize_state(self, state: Dict[str, any]) -> Dict[str, any]:
        """
        Generaliza estado para crear patrón reutilizable
        Usa discretización y clustering
        """
        pattern = {}

        for key, value in state.items():
            if isinstance(value, (int, float)):
                # Discretizar valores numéricos
                if value < 0.33:
                    pattern[key] = "low"
                elif value < 0.67:
                    pattern[key] = "medium"
                else:
                    pattern[key] = "high"
            else:
                pattern[key] = value

        return pattern

    def _predict_outcome(
        self,
        state_pattern: Dict[str, any],
        action: str
    ) -> Dict[str, float]:
        """
        Predice outcome usando hipótesis similares existentes
        """
        # Buscar hipótesis similares
        similar = self._find_similar_hypotheses(state_pattern, action)

        if not similar:
            # Sin evidencia previa, retornar predicción neutral
            return {
                "success_probability": 0.5,
                "expected_improvement": 0.0,
                "confidence": 0.1
            }

        # Promediar outcomes ponderados por probabilidad
        total_weight = sum(h.probability for h in similar)

        weighted_success = sum(
            h.probability * h.predicted_outcome.get("success_probability", 0.5)
            for h in similar
        )

        return {
            "success_probability": weighted_success / total_weight if total_weight > 0 else 0.5,
            "expected_improvement": 0.05,  # Estimación conservadora
            "confidence": min(total_weight, 1.0)
        }

    def _find_similar_hypotheses(
        self,
        state_pattern: Dict[str, any],
        action: str,
        threshold: float = 0.7
    ) -> List[Hypothesis]:
        """Encuentra hipótesis similares usando similitud de patrones"""
        similar = []

        for h in self.hypotheses.values():
            if h.action == action:
                similarity = self._calculate_similarity(
                    state_pattern,
                    h.state_pattern
                )

                if similarity >= threshold:
                    similar.append(h)

        return similar

    def _calculate_similarity(
        self,
        pattern1: Dict[str, any],
        pattern2: Dict[str, any]
    ) -> float:
        """Calcula similitud entre patrones (Jaccard similarity)"""
        keys1 = set(pattern1.keys())
        keys2 = set(pattern2.keys())

        if not keys1 and not keys2:
            return 1.0

        intersection = keys1 & keys2
        union = keys1 | keys2

        if not intersection:
            return 0.0

        # Similitud de valores para keys en común
        value_matches = sum(
            1 for k in intersection
            if pattern1[k] == pattern2[k]
        )

        return value_matches / len(union)

    def validate_hypothesis(
        self,
        hypothesis_id: str,
        actual_outcome: Dict[str, float],
        success: bool
    ):
        """
        Valida hipótesis con outcome observado
        Actualización Bayesiana de probabilidad
        """
        if hypothesis_id not in self.hypotheses:
            return

        hypothesis = self.hypotheses[hypothesis_id]

        # Actualizar evidencia
        hypothesis.evidence_count += 1
        if success:
            hypothesis.successes += 1
        else:
            hypothesis.failures += 1

        # Actualización Bayesiana
        hypothesis.update_probability()
        hypothesis.calculate_fitness()

        # Cambiar estado según evidencia
        if hypothesis.evidence_count >= self.config["min_evidence"]:
            if hypothesis.probability >= 0.7:
                hypothesis.status = HypothesisStatus.VALIDATED
            elif hypothesis.probability < self.config["min_probability"]:
                hypothesis.status = HypothesisStatus.REJECTED
                # Podar hipótesis rechazada
                self._prune_hypothesis(hypothesis_id)

        # Publicar actualización
        self._publish_event("hypothesis_validated", hypothesis)

    def _prune_hypothesis(self, hypothesis_id: str):
        """Poda hipótesis con baja probabilidad"""
        if hypothesis_id in self.hypotheses:
            hypothesis = self.hypotheses[hypothesis_id]
            self.history.append(hypothesis)  # Preservar en historia
            del self.hypotheses[hypothesis_id]

            self._publish_event("hypothesis_pruned", hypothesis)

    def rank_hypotheses(self) -> List[Hypothesis]:
        """Ranking de hipótesis por probabilidad bayesiana"""
        ranked = sorted(
            self.hypotheses.values(),
            key=lambda h: h.probability * h.fitness,
            reverse=True
        )
        return ranked

    def evolve_generation(self):
        """
        Evolución de hipótesis mediante algoritmo genético
        Selección, Crossover, Mutación
        """
        if len(self.hypotheses) < 10:
            return  # Población muy pequeña

        # 1. Selección - Preservar élite
        ranked = self.rank_hypotheses()
        elite = ranked[:self.config["elite_size"]]

        # 2. Selección por torneo para reproducción
        parents_pool = self._tournament_selection(
            ranked,
            n_parents=len(self.hypotheses) - self.config["elite_size"]
        )

        # 3. Crossover
        offspring = []
        for i in range(0, len(parents_pool) - 1, 2):
            parent1 = parents_pool[i]
            parent2 = parents_pool[i + 1]

            if random.random() < self.config["crossover_rate"]:
                child1, child2 = self._crossover(parent1, parent2)
                offspring.extend([child1, child2])

        # 4. Mutación
        for child in offspring:
            if random.random() < self.config["evolution_rate"]:
                self._mutate(child)

        # 5. Nueva generación = élite + offspring
        self.current_generation += 1

        # Reemplazar población (mantener élite)
        new_population = {}
        for h in elite:
            h.generation = self.current_generation
            new_population[h.hypothesis_id] = h

        for h in offspring[:self.config["max_hypotheses"] - len(elite)]:
            new_population[h.hypothesis_id] = h

        self.hypotheses = new_population

        # Publicar evento de evolución
        self._publish_event("generation_evolved", {
            "generation": self.current_generation,
            "population_size": len(self.hypotheses),
            "elite_size": len(elite),
            "offspring_size": len(offspring)
        })

    def _tournament_selection(
        self,
        population: List[Hypothesis],
        n_parents: int
    ) -> List[Hypothesis]:
        """Selección por torneo"""
        selected = []

        for _ in range(n_parents):
            # Seleccionar individuos al azar para torneo
            tournament = random.sample(
                population,
                min(self.config["tournament_size"], len(population))
            )

            # Ganar el de mayor fitness
            winner = max(tournament, key=lambda h: h.fitness)
            selected.append(winner)

        return selected

    def _crossover(
        self,
        parent1: Hypothesis,
        parent2: Hypothesis
    ) -> Tuple[Hypothesis, Hypothesis]:
        """Crossover de dos hipótesis"""
        # Crossover uniforme de state_pattern
        child1_pattern = {}
        child2_pattern = {}

        all_keys = set(parent1.state_pattern.keys()) | set(parent2.state_pattern.keys())

        for key in all_keys:
            if random.random() < 0.5:
                if key in parent1.state_pattern:
                    child1_pattern[key] = parent1.state_pattern[key]
                if key in parent2.state_pattern:
                    child2_pattern[key] = parent2.state_pattern[key]
            else:
                if key in parent2.state_pattern:
                    child1_pattern[key] = parent2.state_pattern[key]
                if key in parent1.state_pattern:
                    child2_pattern[key] = parent1.state_pattern[key]

        # Crear nuevas hipótesis
        child1 = Hypothesis(
            hypothesis_id=f"H_{self.next_id:06d}",
            state_pattern=child1_pattern,
            action=parent1.action if random.random() < 0.5 else parent2.action,
            predicted_outcome=parent1.predicted_outcome.copy(),
            probability=0.5,
            evidence_count=0,
            successes=0,
            failures=0,
            status=HypothesisStatus.PROPOSED,
            generation=self.current_generation + 1,
            fitness=0.0,
            parents=[parent1.hypothesis_id, parent2.hypothesis_id],
            metadata={"evolved": True}
        )
        self.next_id += 1

        child2 = Hypothesis(
            hypothesis_id=f"H_{self.next_id:06d}",
            state_pattern=child2_pattern,
            action=parent2.action if random.random() < 0.5 else parent1.action,
            predicted_outcome=parent2.predicted_outcome.copy(),
            probability=0.5,
            evidence_count=0,
            successes=0,
            failures=0,
            status=HypothesisStatus.PROPOSED,
            generation=self.current_generation + 1,
            fitness=0.0,
            parents=[parent1.hypothesis_id, parent2.hypothesis_id],
            metadata={"evolved": True}
        )
        self.next_id += 1

        child1.calculate_fitness()
        child2.calculate_fitness()

        return child1, child2

    def _mutate(self, hypothesis: Hypothesis):
        """Mutación de hipótesis"""
        # Mutar patrón de estado
        if hypothesis.state_pattern and random.random() < 0.3:
            key = random.choice(list(hypothesis.state_pattern.keys()))
            values = ["low", "medium", "high"]
            hypothesis.state_pattern[key] = random.choice(values)

        # Mutar outcome predicho
        if random.random() < 0.2:
            hypothesis.predicted_outcome["success_probability"] = min(
                1.0,
                max(0.0, hypothesis.predicted_outcome["success_probability"] + random.gauss(0, 0.1))
            )

        hypothesis.calculate_fitness()
        hypothesis.status = HypothesisStatus.EVOLVED

    def get_best_hypothesis_for(
        self,
        state: Dict[str, any],
        action: str
    ) -> Optional[Hypothesis]:
        """Obtiene la mejor hipótesis para un estado-acción"""
        state_pattern = self._generalize_state(state)
        similar = self._find_similar_hypotheses(state_pattern, action)

        if not similar:
            return None

        # Retornar la de mayor probabilidad
        best = max(similar, key=lambda h: h.probability)
        return best

    def propose_experiments(self) -> List[Dict[str, any]]:
        """
        Propone experimentos para validar hipótesis con baja evidencia
        Diseño factorial 2^k
        """
        experiments = []

        # Hipótesis con poca evidencia pero prometedoras
        candidates = [
            h for h in self.hypotheses.values()
            if h.evidence_count < 20 and h.probability > 0.4
        ]

        for hypothesis in candidates[:5]:  # Top 5
            experiment = {
                "hypothesis_id": hypothesis.hypothesis_id,
                "state_pattern": hypothesis.state_pattern,
                "action": hypothesis.action,
                "expected_outcome": hypothesis.predicted_outcome,
                "priority": hypothesis.probability * (1 - hypothesis.evidence_count / 100)
            }
            experiments.append(experiment)

        # Ordenar por prioridad
        experiments.sort(key=lambda e: e["priority"], reverse=True)

        return experiments

    def get_statistics(self) -> Dict[str, any]:
        """Estadísticas del motor de hipótesis"""
        if not self.hypotheses:
            return {"total_hypotheses": 0}

        status_counts = {}
        for h in self.hypotheses.values():
            status_counts[h.status.value] = status_counts.get(h.status.value, 0) + 1

        return {
            "total_hypotheses": len(self.hypotheses),
            "current_generation": self.current_generation,
            "status_distribution": status_counts,
            "avg_probability": np.mean([h.probability for h in self.hypotheses.values()]),
            "avg_fitness": np.mean([h.fitness for h in self.hypotheses.values()]),
            "total_evidence": sum(h.evidence_count for h in self.hypotheses.values()),
            "best_hypothesis": max(self.hypotheses.values(), key=lambda h: h.probability).hypothesis_id
        }

    def _hypothesis_to_dict(self, h: Hypothesis) -> Dict:
        """Convierte Hypothesis a dict serializable"""
        h_dict = asdict(h)
        # Convertir enum a string
        h_dict['status'] = h.status.value
        return h_dict

    def _publish_event(self, event_type: str, data: any):
        """Publica evento a Redis"""
        event = {
            "type": event_type,
            "data": self._hypothesis_to_dict(data) if isinstance(data, Hypothesis) else data,
            "timestamp": np.datetime64('now').astype(str)
        }

        self.redis_client.publish(
            "nam:hypothesis:stream",
            json.dumps(event)
        )


if __name__ == "__main__":
    # Ejemplo de uso
    engine = HypothesisEngine()

    # Generar hipótesis
    state = {"cpu": 0.8, "memory": 0.6, "latency": 150}
    action = "scale_up"

    h = engine.generate_hypothesis(state, action)
    print(f"Generated: {h.hypothesis_id}")

    # Validar
    engine.validate_hypothesis(h.hypothesis_id, {"success": True}, success=True)

    # Evolucionar
    for i in range(20):
        engine.generate_hypothesis(
            {"cpu": random.random(), "memory": random.random()},
            random.choice(["scale_up", "scale_down", "optimize"])
        )

    engine.evolve_generation()

    print(json.dumps(engine.get_statistics(), indent=2))
