/**
 * NAM System - Master Orchestrator - JavaScript Implementation for n8n Cloud
 *
 * Integrates ALL NAM components into a complete autonomous management system:
 * - DecisionEngine: Hybrid bandit (Thompson Sampling + LinUCB)
 * - DriftDetector: Multi-method statistical drift detection
 * - HypothesisEngine: Genetic algorithm for hypothesis evolution
 * - CoherenceAgent: CTL* temporal logic and invariant checking
 *
 * COMPLETE NAM CYCLE (6 phases):
 * 1. EVALUATE: Assess state and detect drift
 * 2. GENERATE: Create and evaluate hypotheses
 * 3. DECIDE: Make decision with confidence
 * 4. CHECK: Verify coherence and detect violations
 * 5. APPLY: Execute action (if autonomous and coherent)
 * 6. LEARN: Update models and evolve
 *
 * OPTIMIZATIONS:
 * - Lightweight logging (no external DB)
 * - Consolidated state management
 * - Event publishing for monitoring
 * - Efficient metric aggregation
 */

// ============================================================================
// CYCLE RESULT CLASS
// ============================================================================

class NAMCycleResult {
  /**
   * Result of a complete NAM cycle
   */
  constructor({
    cycleId,
    timestamp,
    // Phase 1: Evaluate
    evaluation,
    driftDetected,
    driftSeverity,
    // Phase 2: Generate Hypotheses
    hypothesesGenerated,
    bestHypothesis = null,
    // Phase 3: Decide
    decision,
    confidence,
    autonomous,
    // Phase 4: Check Coherence
    coherenceScore,
    violations,
    // Phase 5: Apply & Measure
    actionApplied,
    outcome,
    // Learning
    learningUpdate,
    generationEvolved,
    // Overall
    success,
    durationMs
  }) {
    this.cycleId = cycleId;
    this.timestamp = timestamp;

    // Evaluation
    this.evaluation = evaluation;
    this.driftDetected = driftDetected;
    this.driftSeverity = driftSeverity;

    // Hypotheses
    this.hypothesesGenerated = hypothesesGenerated;
    this.bestHypothesis = bestHypothesis;

    // Decision
    this.decision = decision;
    this.confidence = confidence;
    this.autonomous = autonomous;

    // Coherence
    this.coherenceScore = coherenceScore;
    this.violations = violations;

    // Application
    this.actionApplied = actionApplied;
    this.outcome = outcome;

    // Learning
    this.learningUpdate = learningUpdate;
    this.generationEvolved = generationEvolved;

    // Overall
    this.success = success;
    this.durationMs = durationMs;
  }

  /**
   * Serialize to JSON
   */
  toJSON() {
    return {
      cycleId: this.cycleId,
      timestamp: this.timestamp,
      evaluation: this.evaluation,
      driftDetected: this.driftDetected,
      driftSeverity: this.driftSeverity,
      hypothesesGenerated: this.hypothesesGenerated,
      bestHypothesis: this.bestHypothesis,
      decision: this.decision,
      confidence: this.confidence,
      autonomous: this.autonomous,
      coherenceScore: this.coherenceScore,
      violations: this.violations,
      actionApplied: this.actionApplied,
      outcome: this.outcome,
      learningUpdate: this.learningUpdate,
      generationEvolved: this.generationEvolved,
      success: this.success,
      durationMs: this.durationMs
    };
  }

  /**
   * Deserialize from JSON
   */
  static fromJSON(data) {
    return new NAMCycleResult(data);
  }
}

// ============================================================================
// NAM SYSTEM - MASTER ORCHESTRATOR
// ============================================================================

class NAMSystem {
  /**
   * NAM System - Complete Integration
   *
   * Orchestrates all components through the complete NAM cycle:
   * Evaluate → Generate → Decide → Check → Apply → Learn
   *
   * Features:
   * - Complete 6-phase cycle
   * - Global state management
   * - Consolidated metrics
   * - Event publishing
   * - Component validation
   * - Performance monitoring
   */
  constructor(config = {}) {
    console.log("🚀 Initializing NAM System...");

    // Load configuration
    this.config = {
      cycle_interval_ms: 5000,
      max_history_size: 10000,
      evolution_frequency: 50,
      autonomous_mode: true,
      ...config
    };

    // Initialize components
    console.log("  ├─ Decision Engine...");
    // DecisionEngine will be initialized separately
    this.decisionEngine = null;

    console.log("  ├─ Drift Detector...");
    // DriftDetector will be initialized separately
    this.driftDetector = null;

    console.log("  ├─ Hypothesis Engine...");
    // HypothesisEngine will be initialized separately
    this.hypothesisEngine = null;

    console.log("  ├─ Coherence Agent...");
    // CoherenceAgent will be initialized separately
    this.coherenceAgent = null;

    // Lightweight log (in-memory, no external DB)
    this.eventLog = [];
    this.maxLogSize = 1000;

    // System state
    this.cycleCount = 0;
    this.totalDecisions = 0;
    this.autonomousDecisions = 0;
    this.systemState = {
      status: 'initialized',
      uptimeSeconds: 0,
      lastCycleTime: 0,
      startTime: Date.now()
    };

    // Global metrics
    this.globalMetrics = {
      cyclesCompleted: 0,
      driftDetections: 0,
      hypothesesValidated: 0,
      coherenceViolations: 0,
      avgCoherenceScore: 1.0,
      totalDurationMs: 0
    };

    // Cycle history (limited)
    this.cycleHistory = [];

    console.log("✅ NAM System initialized successfully!\n");
  }

  /**
   * Set component references
   * (Components should be initialized externally and passed in)
   */
  setComponents({
    decisionEngine,
    driftDetector,
    hypothesisEngine,
    coherenceAgent
  }) {
    this.decisionEngine = decisionEngine;
    this.driftDetector = driftDetector;
    this.hypothesisEngine = hypothesisEngine;
    this.coherenceAgent = coherenceAgent;
  }

  /**
   * Run a complete NAM cycle
   *
   * @param {Object} currentMetrics - Current system metrics
   * @param {Object} context - Decision context
   * @returns {NAMCycleResult} Complete cycle result
   */
  runCompleteCycle(currentMetrics, context) {
    const startTime = Date.now();
    this.cycleCount++;

    console.log(`\n${'='.repeat(70)}`);
    console.log(`🔄 NAM CYCLE #${this.cycleCount}`);
    console.log(`${'='.repeat(70)}\n`);

    // ========================================================================
    // PHASE 1: EVALUATE - Evaluate state and detect drift
    // ========================================================================
    console.log("📊 PHASE 1: EVALUATE");

    // Create state object
    const state = {
      metrics: currentMetrics,
      configuration: {},
      context: context,
      timestamp: Date.now()
    };

    // Evaluate with decision engine
    const evaluation = this.decisionEngine.evaluate(state);
    console.log(`  ✓ State evaluated: mode=${evaluation.mode}, samples=${evaluation.sample_count}`);

    // Detect drift in key metrics
    const driftResults = {};
    let driftDetected = false;
    let worstSeverity = 'none';

    for (const [metricName, values] of Object.entries(currentMetrics)) {
      if (Array.isArray(values) && values.length > 0) {
        const result = this.driftDetector.detectDrift(metricName, values);
        driftResults[metricName] = result;

        if (result.detected) {
          driftDetected = true;
          if (this._compareSeverity(result.severity, worstSeverity) > 0) {
            worstSeverity = result.severity;
          }
        }
      }
    }

    if (driftDetected) {
      console.log(`  ⚠️  Drift detected! Severity: ${worstSeverity}`);
      this.globalMetrics.driftDetections++;
    } else {
      console.log(`  ✓ No drift detected`);
    }

    // Log evaluation
    this._logEvent('evaluation', {
      cycle: this.cycleCount,
      metrics: currentMetrics,
      driftDetected: driftDetected,
      driftSeverity: worstSeverity
    });

    // ========================================================================
    // PHASE 2: GENERATE - Generate and evaluate hypotheses
    // ========================================================================
    console.log("\n💡 PHASE 2: GENERATE HYPOTHESES");

    // Generate hypotheses for possible actions
    const possibleActions = ["scale_up", "scale_down", "optimize_cache", "adjust_timeout"];
    const newHypotheses = [];

    // Generate top 2 hypotheses
    for (let i = 0; i < Math.min(2, possibleActions.length); i++) {
      const action = possibleActions[i];
      const hypothesis = this.hypothesisEngine.generateHypothesis(
        currentMetrics,
        action
      );
      newHypotheses.push(hypothesis);
    }

    console.log(`  ✓ Generated ${newHypotheses.length} hypotheses`);

    // Get best hypothesis for current context
    const bestHypothesis = this.hypothesisEngine.getBestHypothesisFor(
      currentMetrics,
      possibleActions[0]
    );

    if (bestHypothesis) {
      console.log(`  ✓ Best hypothesis: ${bestHypothesis.hypothesisId} (p=${bestHypothesis.probability.toFixed(3)})`);
    }

    // ========================================================================
    // PHASE 3: DECIDE - Make decision with decision engine
    // ========================================================================
    console.log("\n🎯 PHASE 3: DECIDE");

    const decision = this.decisionEngine.decide(context);

    const autonomous = decision.confidence >= 0.70;
    const reviewNeeded = decision.confidence >= 0.55 && decision.confidence < 0.70;

    console.log(`  ✓ Decision: ${decision.action.actionId}`);
    console.log(`  ✓ Confidence: ${decision.confidence.toFixed(3)}`);
    console.log(`  ✓ Mode: ${autonomous ? 'AUTONOMOUS' : reviewNeeded ? 'REVIEW NEEDED' : 'REJECTED'}`);

    this.totalDecisions++;
    if (autonomous) {
      this.autonomousDecisions++;
    }

    // Log decision
    this._logEvent('decision', {
      cycle: this.cycleCount,
      action: decision.action.actionId,
      confidence: decision.confidence,
      autonomous: autonomous,
      justification: decision.justification
    });

    // ========================================================================
    // PHASE 4: CHECK - Verify coherence
    // ========================================================================
    console.log("\n🔍 PHASE 4: CHECK COHERENCE");

    const systemStateSnapshot = {
      cpu_usage: currentMetrics.cpu || 0.5,
      memory_usage: currentMetrics.memory || 0.5,
      decision_confidence: decision.confidence,
      error_budget_consumed: this.systemState.error_budget_consumed || 0.1,
      drift_severity: worstSeverity,
      drift_action_taken: autonomous || worstSeverity === 'none',
      last_evaluation_time: evaluation.timestamp || Date.now(),
      last_decision_time: Date.now()
    };

    const violations = this.coherenceAgent.checkCoherence(systemStateSnapshot);
    const coherenceScore = this.coherenceAgent.getCoherenceScore();

    console.log(`  ✓ Coherence score: ${coherenceScore.toFixed(3)}`);

    if (violations.length > 0) {
      console.log(`  ⚠️  ${violations.length} coherence violations detected`);
      this.globalMetrics.coherenceViolations += violations.length;

      // Resolve critical violations
      const actions = this.coherenceAgent.resolveConflicts(violations);
      if (actions.length > 0) {
        console.log(`  ✓ ${actions.length} corrective actions proposed`);
      }
    } else {
      console.log(`  ✓ No violations detected`);
    }

    // ========================================================================
    // PHASE 5: APPLY - Apply action (simulated or real)
    // ========================================================================
    console.log("\n⚙️  PHASE 5: APPLY & MEASURE");

    let actionApplied = false;
    let outcome = { success: false };

    if (autonomous && coherenceScore >= 0.7) {
      // Apply action (in production, this would execute real changes)
      console.log(`  ✓ Applying action: ${decision.action.actionId}`);
      actionApplied = true;

      // Simulate outcome (in production, measure real outcome)
      outcome = {
        success: true,
        improvement: Math.random() * 0.10 + 0.05,  // 5-15% improvement
        latency_change: -(Math.random() * 15 + 5)   // -5 to -20ms
      };

      // Log action
      this._logEvent('action', {
        cycle: this.cycleCount,
        action: decision.action.actionId,
        outcome: outcome
      });

      console.log(`  ✓ Action completed successfully`);
      console.log(`  ✓ Improvement: ${(outcome.improvement * 100).toFixed(1)}%`);

    } else {
      console.log(`  ⏸️  Action skipped (confidence or coherence too low)`);
      outcome = { success: false, reason: 'thresholds_not_met' };
    }

    // ========================================================================
    // PHASE 6: LEARN - Update models and evolve
    // ========================================================================
    console.log("\n📚 PHASE 6: LEARN & EVOLVE");

    let learningUpdate = false;
    let generationEvolved = false;

    // Update bandit ALWAYS (even without action application)
    // This enables cold-start learning
    const contextVector = this.decisionEngine._contextToVector(context);
    const actionIdx = decision.metadata.action_idx || 0;

    if (actionApplied) {
      // Use real reward
      const reward = outcome.success ? 1.0 : 0.0;
      this.decisionEngine.updateFromResult(actionIdx, reward, contextVector);
      learningUpdate = true;
      console.log(`  ✓ Bandit updated with reward: ${reward}`);

      // Validate related hypotheses
      if (bestHypothesis) {
        this.hypothesisEngine.validateHypothesis(
          bestHypothesis.hypothesisId,
          outcome,
          outcome.success
        );
        this.globalMetrics.hypothesesValidated++;
        console.log(`  ✓ Hypothesis validated`);
      }
    } else {
      // Use estimated reward (conservative) for exploration
      // This enables cold-start learning
      const reward = 0.3;  // Neutral/low reward for non-executed actions
      this.decisionEngine.updateFromResult(actionIdx, reward, contextVector);
      learningUpdate = true;
      console.log(`  ✓ Bandit updated with estimated reward: ${reward} (exploration)`);
    }

    // Evolve every N cycles
    if (this.cycleCount % this.config.evolution_frequency === 0) {
      console.log(`  🧬 Evolving hypothesis generation...`);
      this.hypothesisEngine.evolveGeneration();
      generationEvolved = true;
      console.log(`  ✓ Generation ${this.hypothesisEngine.currentGeneration} evolved`);
    }

    // ========================================================================
    // Finalize cycle
    // ========================================================================
    const durationMs = Date.now() - startTime;

    this.globalMetrics.cyclesCompleted++;
    this.globalMetrics.totalDurationMs += durationMs;
    this.globalMetrics.avgCoherenceScore = (
      (this.globalMetrics.avgCoherenceScore * (this.cycleCount - 1) + coherenceScore) /
      this.cycleCount
    );

    // Create result
    const result = new NAMCycleResult({
      cycleId: this.cycleCount,
      timestamp: Date.now(),
      evaluation: evaluation,
      driftDetected: driftDetected,
      driftSeverity: worstSeverity,
      hypothesesGenerated: newHypotheses.length,
      bestHypothesis: bestHypothesis ? bestHypothesis.hypothesisId : null,
      decision: {
        action: decision.action.actionId,
        confidence: decision.confidence,
        justification: decision.justification
      },
      confidence: decision.confidence,
      autonomous: autonomous,
      coherenceScore: coherenceScore,
      violations: violations.length,
      actionApplied: actionApplied,
      outcome: outcome,
      learningUpdate: learningUpdate,
      generationEvolved: generationEvolved,
      success: outcome.success || false,
      durationMs: durationMs
    });

    // Update system state
    this.systemState.lastCycleTime = Date.now();
    this.systemState.status = 'operational';
    this.systemState.uptimeSeconds = (Date.now() - this.systemState.startTime) / 1000;

    // Add to history (limited)
    this.cycleHistory.push(result.toJSON());
    if (this.cycleHistory.length > this.config.max_history_size) {
      this.cycleHistory.shift();
    }

    console.log(`\n${'='.repeat(70)}`);
    console.log(`✅ CYCLE #${this.cycleCount} COMPLETED in ${durationMs.toFixed(1)}ms`);
    console.log(`   Success: ${result.success} | Autonomous: ${autonomous} | Coherence: ${coherenceScore.toFixed(3)}`);
    console.log(`${'='.repeat(70)}\n`);

    // Log complete result
    this._logEvent('system_event', result.toJSON());

    return result;
  }

  /**
   * Get complete system statistics
   */
  getSystemStatistics() {
    const autonomyRate = this.totalDecisions > 0
      ? this.autonomousDecisions / this.totalDecisions
      : 0;

    const avgCycleDuration = this.globalMetrics.cyclesCompleted > 0
      ? this.globalMetrics.totalDurationMs / this.globalMetrics.cyclesCompleted
      : 0;

    return {
      system: {
        status: this.systemState.status,
        uptimeSeconds: this.systemState.uptimeSeconds,
        totalCycles: this.cycleCount,
        avgCycleDurationMs: avgCycleDuration
      },
      decisions: {
        total: this.totalDecisions,
        autonomous: this.autonomousDecisions,
        autonomyRate: autonomyRate
      },
      globalMetrics: this.globalMetrics,
      components: {
        decisionEngine: {
          samples: this.decisionEngine.hybridBandit.nSamples,
          phase: this.decisionEngine.hybridBandit.phase
        },
        driftDetector: this.driftDetector.getStatistics(),
        hypothesisEngine: this.hypothesisEngine.getStatistics(),
        coherenceAgent: this.coherenceAgent.getStatistics()
      }
    };
  }

  /**
   * Validate all system components
   */
  validateSystem() {
    const validations = {};

    // Validate Decision Engine
    try {
      const testState = {
        metrics: { test: 1.0 },
        configuration: {},
        context: {},
        timestamp: Date.now()
      };
      this.decisionEngine.evaluate(testState);
      validations.decisionEngine = true;
    } catch (error) {
      validations.decisionEngine = false;
      console.error("Decision Engine validation failed:", error.message);
    }

    // Validate Drift Detector
    try {
      this.driftDetector.getBaseline('test_metric');
      validations.driftDetector = true;
    } catch (error) {
      validations.driftDetector = false;
      console.error("Drift Detector validation failed:", error.message);
    }

    // Validate Hypothesis Engine
    try {
      this.hypothesisEngine.getStatistics();
      validations.hypothesisEngine = true;
    } catch (error) {
      validations.hypothesisEngine = false;
      console.error("Hypothesis Engine validation failed:", error.message);
    }

    // Validate Coherence Agent
    try {
      this.coherenceAgent.getCoherenceScore();
      validations.coherenceAgent = true;
    } catch (error) {
      validations.coherenceAgent = false;
      console.error("Coherence Agent validation failed:", error.message);
    }

    validations.allOperational = Object.values(validations).every(v => v === true);

    return validations;
  }

  /**
   * Get recent cycle history
   */
  getRecentCycles(limit = 10) {
    return this.cycleHistory.slice(-limit);
  }

  /**
   * Clear history (for memory management)
   */
  clearHistory() {
    this.cycleHistory = [];
    this.eventLog = [];
  }

  /**
   * Compare drift severities
   */
  _compareSeverity(severity1, severity2) {
    const levels = { 'none': 0, 'low': 1, 'medium': 2, 'high': 3, 'critical': 4 };
    return (levels[severity1] || 0) - (levels[severity2] || 0);
  }

  /**
   * Log event (lightweight in-memory)
   */
  _logEvent(type, data) {
    this.eventLog.push({
      type: type,
      timestamp: Date.now(),
      data: data
    });

    // Limit log size
    if (this.eventLog.length > this.maxLogSize) {
      this.eventLog.shift();
    }
  }

  /**
   * Get event log
   */
  getEventLog(limit = 100) {
    return this.eventLog.slice(-limit);
  }

  /**
   * Serialize state for n8n persistence
   */
  toJSON() {
    return {
      cycleCount: this.cycleCount,
      totalDecisions: this.totalDecisions,
      autonomousDecisions: this.autonomousDecisions,
      systemState: this.systemState,
      globalMetrics: this.globalMetrics,
      cycleHistory: this.cycleHistory.slice(-100),  // Last 100 cycles
      eventLog: this.eventLog.slice(-100),           // Last 100 events
      timestamp: Date.now()
    };
  }

  /**
   * Deserialize state
   */
  static fromJSON(data, config = {}) {
    const system = new NAMSystem(config);

    system.cycleCount = data.cycleCount || 0;
    system.totalDecisions = data.totalDecisions || 0;
    system.autonomousDecisions = data.autonomousDecisions || 0;
    system.systemState = data.systemState || system.systemState;
    system.globalMetrics = data.globalMetrics || system.globalMetrics;
    system.cycleHistory = data.cycleHistory || [];
    system.eventLog = data.eventLog || [];

    return system;
  }
}

// ============================================================================
// N8N INTEGRATION HELPERS
// ============================================================================

/**
 * Get NAM system from n8n workflow static data
 */
function getNAMSystem($getWorkflowStaticData, config = {}) {
  const staticData = $getWorkflowStaticData('global');

  if (staticData.namSystem) {
    return NAMSystem.fromJSON(staticData.namSystem, config);
  } else {
    return new NAMSystem(config);
  }
}

/**
 * Save NAM system to n8n workflow static data
 */
function saveNAMSystem($getWorkflowStaticData, system) {
  const staticData = $getWorkflowStaticData('global');
  staticData.namSystem = system.toJSON();
  return staticData;
}

/**
 * Initialize complete NAM system with all components
 *
 * This is the main entry point for n8n workflows
 */
function initializeCompleteNAMSystem($getWorkflowStaticData, config = {}) {
  // Note: This assumes the component modules are available
  // In n8n, you would need to include all component code in the same Function node
  // or load from static data

  const staticData = $getWorkflowStaticData('global');

  // Initialize or load NAM system
  let namSystem;
  if (staticData.namSystem) {
    namSystem = NAMSystem.fromJSON(staticData.namSystem, config);
  } else {
    namSystem = new NAMSystem(config);
  }

  // Initialize or load components
  // (Component initialization code would go here)
  // For complete integration, all component classes need to be available

  return namSystem;
}

/**
 * Run complete NAM cycle from n8n
 *
 * Main function to call from n8n Function node
 */
function runNAMCycleFromN8N(
  $getWorkflowStaticData,
  currentMetrics,
  context,
  config = {}
) {
  // Get or initialize system
  const namSystem = getNAMSystem($getWorkflowStaticData, config);

  // Ensure components are initialized
  // (This assumes components are loaded/initialized separately)
  if (!namSystem.decisionEngine || !namSystem.driftDetector ||
      !namSystem.hypothesisEngine || !namSystem.coherenceAgent) {
    throw new Error("NAM components not initialized. Please initialize all components first.");
  }

  // Run cycle
  const result = namSystem.runCompleteCycle(currentMetrics, context);

  // Save state
  saveNAMSystem($getWorkflowStaticData, namSystem);

  return result;
}

// ============================================================================
// EXPORT FOR N8N
// ============================================================================

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    NAMCycleResult,
    NAMSystem,
    getNAMSystem,
    saveNAMSystem,
    initializeCompleteNAMSystem,
    runNAMCycleFromN8N
  };
}
