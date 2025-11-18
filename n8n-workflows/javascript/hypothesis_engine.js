/**
 * NAM Hypothesis Engine - JavaScript Implementation for n8n Cloud
 *
 * Implements evolutionary hypothesis generation and validation:
 * - Genetic algorithm (tournament selection, crossover, mutation)
 * - Bayesian probability updates
 * - Fitness-based ranking
 * - Automatic pruning (p < 0.3)
 * - Pattern similarity (Jaccard)
 * - Experimental design
 *
 * OPTIMIZATIONS:
 * - Efficient population management
 * - Memoized similarity calculations
 * - Lazy fitness computation
 * - Generational garbage collection
 */

// ============================================================================
// HYPOTHESIS STATUS
// ============================================================================

const HypothesisStatus = {
  PROPOSED: 'proposed',
  VALIDATING: 'validating',
  VALIDATED: 'validated',
  REJECTED: 'rejected',
  EVOLVED: 'evolved'
};

// ============================================================================
// HYPOTHESIS CLASS
// ============================================================================

class Hypothesis {
  /**
   * Hypothesis H(s,a) → outcome
   *
   * Represents a predicted causal relationship:
   * "In state pattern S, taking action A leads to outcome O"
   */
  constructor({
    hypothesisId,
    statePattern,
    action,
    predictedOutcome,
    probability = 0.5,
    evidenceCount = 0,
    successes = 0,
    failures = 0,
    status = HypothesisStatus.PROPOSED,
    generation = 0,
    fitness = 0.0,
    parents = [],
    metadata = {}
  }) {
    this.hypothesisId = hypothesisId;
    this.statePattern = statePattern;
    this.action = action;
    this.predictedOutcome = predictedOutcome;
    this.probability = probability;
    this.evidenceCount = evidenceCount;
    this.successes = successes;
    this.failures = failures;
    this.status = status;
    this.generation = generation;
    this.fitness = fitness;
    this.parents = parents;
    this.metadata = metadata;
  }

  /**
   * Bayesian probability update
   *
   * Uses Beta distribution:
   * P(success) = (successes + 1) / (successes + failures + 2)
   */
  updateProbability() {
    const alpha = this.successes + 1;
    const beta = this.failures + 1;
    this.probability = alpha / (alpha + beta);
  }

  /**
   * Calculate fitness for genetic algorithm
   *
   * Fitness = accuracy * 0.6 + coverage * 0.3 - complexity * 0.1
   */
  calculateFitness() {
    // Accuracy
    const accuracy = this.evidenceCount === 0
      ? 0.5
      : this.successes / this.evidenceCount;

    // Coverage (how much evidence we have)
    const coverage = Math.min(this.evidenceCount / 100.0, 1.0);

    // Complexity penalty (simpler patterns preferred)
    const complexity = JSON.stringify(this.statePattern).length / 1000.0;

    this.fitness = (accuracy * 0.6 + coverage * 0.3) - (complexity * 0.1);
    return this.fitness;
  }

  /**
   * Serialize to JSON
   */
  toJSON() {
    return {
      hypothesisId: this.hypothesisId,
      statePattern: this.statePattern,
      action: this.action,
      predictedOutcome: this.predictedOutcome,
      probability: this.probability,
      evidenceCount: this.evidenceCount,
      successes: this.successes,
      failures: this.failures,
      status: this.status,
      generation: this.generation,
      fitness: this.fitness,
      parents: this.parents,
      metadata: this.metadata
    };
  }

  /**
   * Deserialize from JSON
   */
  static fromJSON(data) {
    return new Hypothesis(data);
  }
}

// ============================================================================
// HYPOTHESIS ENGINE
// ============================================================================

class HypothesisEngine {
  /**
   * Evolutionary Hypothesis Engine
   *
   * Features:
   * - Generation of hypotheses from observations
   * - Bayesian validation with evidence
   * - Genetic algorithm evolution
   * - Automatic pruning of weak hypotheses
   * - Experimental design proposals
   */
  constructor(config = {}) {
    this.config = {
      maxHypotheses: 100,
      minProbability: 0.3,  // Prune if p < 0.3
      evolutionRate: 0.1,   // 10% mutation rate
      crossoverRate: 0.7,   // 70% crossover rate
      eliteSize: 10,        // Top 10 preserved
      tournamentSize: 5,
      minEvidence: 10,      // Min evidence for validation
      ...config
    };

    // Active hypothesis pool
    this.hypotheses = new Map();

    // History (includes rejected hypotheses)
    this.history = [];
    this.maxHistorySize = 10000;

    // Current generation
    this.currentGeneration = 0;

    // ID counter
    this.nextId = 0;

    // Similarity cache (memoization)
    this._similarityCache = new Map();
  }

  /**
   * Generate new hypothesis H(s,a) → outcome
   */
  generateHypothesis(state, action, outcome = null) {
    const hypothesisId = `H_${String(this.nextId).padStart(6, '0')}`;
    this.nextId++;

    // Generalize state to pattern
    const statePattern = this._generalizeState(state);

    // Predict outcome if not provided
    if (!outcome) {
      outcome = this._predictOutcome(statePattern, action);
    }

    const hypothesis = new Hypothesis({
      hypothesisId,
      statePattern,
      action,
      predictedOutcome: outcome,
      probability: 0.5,  // Uniform prior
      evidenceCount: 0,
      successes: 0,
      failures: 0,
      status: HypothesisStatus.PROPOSED,
      generation: this.currentGeneration,
      fitness: 0.0,
      parents: [],
      metadata: { createdAt: Date.now() }
    });

    hypothesis.calculateFitness();

    // Add to pool
    this.hypotheses.set(hypothesisId, hypothesis);

    // Add to history
    this._addToHistory(hypothesis);

    // Prune if pool too large
    if (this.hypotheses.size > this.config.maxHypotheses) {
      this._pruneWeakest();
    }

    return hypothesis;
  }

  /**
   * Generalize state to reusable pattern
   *
   * Discretizes numerical values into low/medium/high
   */
  _generalizeState(state) {
    const pattern = {};

    for (const [key, value] of Object.entries(state)) {
      if (typeof value === 'number') {
        // Discretize numerical values
        if (value < 0.33) {
          pattern[key] = 'low';
        } else if (value < 0.67) {
          pattern[key] = 'medium';
        } else {
          pattern[key] = 'high';
        }
      } else {
        pattern[key] = value;
      }
    }

    return pattern;
  }

  /**
   * Predict outcome using similar existing hypotheses
   */
  _predictOutcome(statePattern, action) {
    // Find similar hypotheses
    const similar = this._findSimilarHypotheses(statePattern, action);

    if (similar.length === 0) {
      // No prior evidence, return neutral prediction
      return {
        successProbability: 0.5,
        expectedImprovement: 0.0,
        confidence: 0.1
      };
    }

    // Weighted average by probability
    const totalWeight = similar.reduce((sum, h) => sum + h.probability, 0);

    const weightedSuccess = similar.reduce((sum, h) => {
      const sp = h.predictedOutcome.successProbability || 0.5;
      return sum + (h.probability * sp);
    }, 0);

    return {
      successProbability: totalWeight > 0 ? weightedSuccess / totalWeight : 0.5,
      expectedImprovement: 0.05,  // Conservative estimate
      confidence: Math.min(totalWeight, 1.0)
    };
  }

  /**
   * Find similar hypotheses using pattern matching
   */
  _findSimilarHypotheses(statePattern, action, threshold = 0.7) {
    const similar = [];

    for (const hypothesis of this.hypotheses.values()) {
      if (hypothesis.action === action) {
        const similarity = this._calculateSimilarity(
          statePattern,
          hypothesis.statePattern
        );

        if (similarity >= threshold) {
          similar.push(hypothesis);
        }
      }
    }

    return similar;
  }

  /**
   * Calculate Jaccard similarity between patterns
   *
   * OPTIMIZED: Memoized for repeated comparisons
   */
  _calculateSimilarity(pattern1, pattern2) {
    // Create cache key
    const key = JSON.stringify([pattern1, pattern2]);

    // Check cache
    if (this._similarityCache.has(key)) {
      return this._similarityCache.get(key);
    }

    const keys1 = new Set(Object.keys(pattern1));
    const keys2 = new Set(Object.keys(pattern2));

    if (keys1.size === 0 && keys2.size === 0) {
      return 1.0;
    }

    // Intersection
    const intersection = new Set([...keys1].filter(k => keys2.has(k)));

    // Union
    const union = new Set([...keys1, ...keys2]);

    if (intersection.size === 0) {
      return 0.0;
    }

    // Value matches for common keys
    let valueMatches = 0;
    for (const key of intersection) {
      if (pattern1[key] === pattern2[key]) {
        valueMatches++;
      }
    }

    const similarity = valueMatches / union.size;

    // Cache result
    this._similarityCache.set(key, similarity);

    // Limit cache size
    if (this._similarityCache.size > 1000) {
      const firstKey = this._similarityCache.keys().next().value;
      this._similarityCache.delete(firstKey);
    }

    return similarity;
  }

  /**
   * Validate hypothesis with observed outcome
   *
   * Bayesian update of probability
   */
  validateHypothesis(hypothesisId, actualOutcome, success) {
    const hypothesis = this.hypotheses.get(hypothesisId);
    if (!hypothesis) return;

    // Update evidence
    hypothesis.evidenceCount++;
    if (success) {
      hypothesis.successes++;
    } else {
      hypothesis.failures++;
    }

    // Bayesian update
    hypothesis.updateProbability();
    hypothesis.calculateFitness();

    // Update status based on evidence
    if (hypothesis.evidenceCount >= this.config.minEvidence) {
      if (hypothesis.probability >= 0.7) {
        hypothesis.status = HypothesisStatus.VALIDATED;
      } else if (hypothesis.probability < this.config.minProbability) {
        hypothesis.status = HypothesisStatus.REJECTED;
        // Prune rejected hypothesis
        this._pruneHypothesis(hypothesisId);
      }
    }
  }

  /**
   * Prune hypothesis with low probability
   */
  _pruneHypothesis(hypothesisId) {
    const hypothesis = this.hypotheses.get(hypothesisId);
    if (hypothesis) {
      this._addToHistory(hypothesis);
      this.hypotheses.delete(hypothesisId);
    }
  }

  /**
   * Prune weakest hypothesis to maintain pool size
   */
  _pruneWeakest() {
    const sorted = this.rankHypotheses();
    if (sorted.length > 0) {
      const weakest = sorted[sorted.length - 1];
      this._pruneHypothesis(weakest.hypothesisId);
    }
  }

  /**
   * Rank hypotheses by probability × fitness
   */
  rankHypotheses() {
    const hypotheses = Array.from(this.hypotheses.values());
    return hypotheses.sort((a, b) => {
      const scoreA = a.probability * a.fitness;
      const scoreB = b.probability * b.fitness;
      return scoreB - scoreA;
    });
  }

  /**
   * Evolve generation using genetic algorithm
   *
   * Steps:
   * 1. Selection - Preserve elite
   * 2. Tournament selection for reproduction
   * 3. Crossover
   * 4. Mutation
   * 5. Replace population
   */
  evolveGeneration() {
    if (this.hypotheses.size < 10) {
      return;  // Population too small
    }

    // 1. Preserve elite
    const ranked = this.rankHypotheses();
    const elite = ranked.slice(0, this.config.eliteSize);

    // 2. Tournament selection
    const nParents = this.hypotheses.size - this.config.eliteSize;
    const parentsPool = this._tournamentSelection(ranked, nParents);

    // 3. Crossover
    const offspring = [];
    for (let i = 0; i < parentsPool.length - 1; i += 2) {
      const parent1 = parentsPool[i];
      const parent2 = parentsPool[i + 1];

      if (Math.random() < this.config.crossoverRate) {
        const [child1, child2] = this._crossover(parent1, parent2);
        offspring.push(child1, child2);
      }
    }

    // 4. Mutation
    for (const child of offspring) {
      if (Math.random() < this.config.evolutionRate) {
        this._mutate(child);
      }
    }

    // 5. New generation = elite + offspring
    this.currentGeneration++;

    // Replace population
    const newPopulation = new Map();

    // Add elite
    for (const h of elite) {
      h.generation = this.currentGeneration;
      newPopulation.set(h.hypothesisId, h);
    }

    // Add offspring (up to max size)
    const remainingSlots = this.config.maxHypotheses - elite.length;
    for (let i = 0; i < Math.min(offspring.length, remainingSlots); i++) {
      const h = offspring[i];
      newPopulation.set(h.hypothesisId, h);
    }

    this.hypotheses = newPopulation;

    // Clear similarity cache (patterns have changed)
    this._similarityCache.clear();
  }

  /**
   * Tournament selection
   */
  _tournamentSelection(population, nParents) {
    const selected = [];

    for (let i = 0; i < nParents; i++) {
      // Random tournament
      const tournamentSize = Math.min(this.config.tournamentSize, population.length);
      const tournament = [];

      for (let j = 0; j < tournamentSize; j++) {
        const idx = Math.floor(Math.random() * population.length);
        tournament.push(population[idx]);
      }

      // Winner = highest fitness
      const winner = tournament.reduce((best, h) =>
        h.fitness > best.fitness ? h : best
      );

      selected.push(winner);
    }

    return selected;
  }

  /**
   * Crossover two hypotheses
   *
   * Uniform crossover of state patterns
   */
  _crossover(parent1, parent2) {
    const child1Pattern = {};
    const child2Pattern = {};

    const allKeys = new Set([
      ...Object.keys(parent1.statePattern),
      ...Object.keys(parent2.statePattern)
    ]);

    for (const key of allKeys) {
      if (Math.random() < 0.5) {
        if (parent1.statePattern[key] !== undefined) {
          child1Pattern[key] = parent1.statePattern[key];
        }
        if (parent2.statePattern[key] !== undefined) {
          child2Pattern[key] = parent2.statePattern[key];
        }
      } else {
        if (parent2.statePattern[key] !== undefined) {
          child1Pattern[key] = parent2.statePattern[key];
        }
        if (parent1.statePattern[key] !== undefined) {
          child2Pattern[key] = parent1.statePattern[key];
        }
      }
    }

    const child1 = new Hypothesis({
      hypothesisId: `H_${String(this.nextId++).padStart(6, '0')}`,
      statePattern: child1Pattern,
      action: Math.random() < 0.5 ? parent1.action : parent2.action,
      predictedOutcome: { ...parent1.predictedOutcome },
      probability: 0.5,
      evidenceCount: 0,
      successes: 0,
      failures: 0,
      status: HypothesisStatus.PROPOSED,
      generation: this.currentGeneration + 1,
      fitness: 0.0,
      parents: [parent1.hypothesisId, parent2.hypothesisId],
      metadata: { evolved: true }
    });

    const child2 = new Hypothesis({
      hypothesisId: `H_${String(this.nextId++).padStart(6, '0')}`,
      statePattern: child2Pattern,
      action: Math.random() < 0.5 ? parent2.action : parent1.action,
      predictedOutcome: { ...parent2.predictedOutcome },
      probability: 0.5,
      evidenceCount: 0,
      successes: 0,
      failures: 0,
      status: HypothesisStatus.PROPOSED,
      generation: this.currentGeneration + 1,
      fitness: 0.0,
      parents: [parent1.hypothesisId, parent2.hypothesisId],
      metadata: { evolved: true }
    });

    child1.calculateFitness();
    child2.calculateFitness();

    return [child1, child2];
  }

  /**
   * Mutate hypothesis
   */
  _mutate(hypothesis) {
    // Mutate state pattern
    const keys = Object.keys(hypothesis.statePattern);
    if (keys.length > 0 && Math.random() < 0.3) {
      const key = keys[Math.floor(Math.random() * keys.length)];
      const values = ['low', 'medium', 'high'];
      hypothesis.statePattern[key] = values[Math.floor(Math.random() * values.length)];
    }

    // Mutate predicted outcome
    if (Math.random() < 0.2) {
      const current = hypothesis.predictedOutcome.successProbability || 0.5;
      // Gaussian mutation with clipping
      const mutation = (Math.random() - 0.5) * 0.2;  // ±0.1
      hypothesis.predictedOutcome.successProbability = Math.max(0, Math.min(1, current + mutation));
    }

    hypothesis.calculateFitness();
    hypothesis.status = HypothesisStatus.EVOLVED;
  }

  /**
   * Get best hypothesis for state-action pair
   */
  getBestHypothesisFor(state, action) {
    const statePattern = this._generalizeState(state);
    const similar = this._findSimilarHypotheses(statePattern, action);

    if (similar.length === 0) {
      return null;
    }

    // Return highest probability
    return similar.reduce((best, h) =>
      h.probability > best.probability ? h : best
    );
  }

  /**
   * Propose experiments to validate hypotheses
   *
   * Prioritizes hypotheses with:
   * - Low evidence count (<20)
   * - Promising probability (>0.4)
   */
  proposeExperiments() {
    const candidates = Array.from(this.hypotheses.values()).filter(h =>
      h.evidenceCount < 20 && h.probability > 0.4
    );

    const experiments = candidates.slice(0, 5).map(h => ({
      hypothesisId: h.hypothesisId,
      statePattern: h.statePattern,
      action: h.action,
      expectedOutcome: h.predictedOutcome,
      priority: h.probability * (1 - h.evidenceCount / 100)
    }));

    // Sort by priority
    experiments.sort((a, b) => b.priority - a.priority);

    return experiments;
  }

  /**
   * Get engine statistics
   */
  getStatistics() {
    if (this.hypotheses.size === 0) {
      return { totalHypotheses: 0 };
    }

    const hypotheses = Array.from(this.hypotheses.values());

    const statusCounts = {};
    for (const h of hypotheses) {
      statusCounts[h.status] = (statusCounts[h.status] || 0) + 1;
    }

    const probabilities = hypotheses.map(h => h.probability);
    const avgProbability = probabilities.reduce((a, b) => a + b, 0) / probabilities.length;

    const fitnesses = hypotheses.map(h => h.fitness);
    const avgFitness = fitnesses.reduce((a, b) => a + b, 0) / fitnesses.length;

    const totalEvidence = hypotheses.reduce((sum, h) => sum + h.evidenceCount, 0);

    const best = hypotheses.reduce((best, h) =>
      h.probability > best.probability ? h : best
    );

    return {
      totalHypotheses: this.hypotheses.size,
      currentGeneration: this.currentGeneration,
      statusDistribution: statusCounts,
      avgProbability,
      avgFitness,
      totalEvidence,
      bestHypothesis: best.hypothesisId
    };
  }

  /**
   * Add hypothesis to history
   */
  _addToHistory(hypothesis) {
    this.history.push(hypothesis.toJSON());

    // Limit history size
    if (this.history.length > this.maxHistorySize) {
      this.history.shift();
    }
  }

  /**
   * Serialize state for n8n persistence
   */
  toJSON() {
    const hypothesesArray = Array.from(this.hypotheses.values()).map(h => h.toJSON());

    return {
      hypotheses: hypothesesArray,
      currentGeneration: this.currentGeneration,
      nextId: this.nextId,
      history: this.history.slice(-100),  // Last 100
      timestamp: Date.now()
    };
  }

  /**
   * Deserialize state
   */
  static fromJSON(data, config = {}) {
    const engine = new HypothesisEngine(config);

    engine.currentGeneration = data.currentGeneration || 0;
    engine.nextId = data.nextId || 0;
    engine.history = data.history || [];

    // Restore hypotheses
    if (data.hypotheses) {
      for (const hData of data.hypotheses) {
        const h = Hypothesis.fromJSON(hData);
        engine.hypotheses.set(h.hypothesisId, h);
      }
    }

    return engine;
  }
}

// ============================================================================
// N8N INTEGRATION HELPERS
// ============================================================================

/**
 * Get hypothesis engine from n8n workflow static data
 */
function getHypothesisEngine($getWorkflowStaticData, config = {}) {
  const staticData = $getWorkflowStaticData('global');

  if (staticData.hypothesisEngine) {
    return HypothesisEngine.fromJSON(staticData.hypothesisEngine, config);
  } else {
    return new HypothesisEngine(config);
  }
}

/**
 * Save hypothesis engine to n8n workflow static data
 */
function saveHypothesisEngine($getWorkflowStaticData, engine) {
  const staticData = $getWorkflowStaticData('global');
  staticData.hypothesisEngine = engine.toJSON();
  return staticData;
}

// ============================================================================
// EXPORT FOR N8N
// ============================================================================

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    Hypothesis,
    HypothesisEngine,
    HypothesisStatus,
    getHypothesisEngine,
    saveHypothesisEngine
  };
}
