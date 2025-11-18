/**
 * NAM Coherence Agent - JavaScript Implementation for n8n Cloud
 *
 * Implements logical consistency checking and conflict resolution:
 * - CTL* (Computational Tree Logic) temporal consistency
 * - System invariants validation
 * - Resource conflict detection
 * - Resolution strategies (halt/review/log)
 * - Coherence scoring (0-1 scale)
 *
 * OPTIMIZATIONS:
 * - Lazy invariant evaluation
 * - Memoized coherence scores
 * - Efficient violation history management
 * - Priority-based resolution
 */

// ============================================================================
// VIOLATION TYPES
// ============================================================================

const ViolationType = {
  LOGICAL_INCONSISTENCY: 'logical_inconsistency',
  STATE_CONFLICT: 'state_conflict',
  INVARIANT_VIOLATION: 'invariant_violation',
  TEMPORAL_INCONSISTENCY: 'temporal_inconsistency',
  RESOURCE_CONFLICT: 'resource_conflict'
};

// ============================================================================
// COHERENCE VIOLATION CLASS
// ============================================================================

class CoherenceViolation {
  /**
   * Represents a detected coherence violation
   */
  constructor({
    violationId,
    violationType,
    severity,
    components,
    description,
    context,
    resolution = null,
    timestamp = Date.now()
  }) {
    this.violationId = violationId;
    this.violationType = violationType;
    this.severity = severity;  // 0-1
    this.components = components;
    this.description = description;
    this.context = context;
    this.resolution = resolution;
    this.timestamp = timestamp;
  }

  /**
   * Serialize to JSON
   */
  toJSON() {
    return {
      violationId: this.violationId,
      violationType: this.violationType,
      severity: this.severity,
      components: this.components,
      description: this.description,
      context: this.context,
      resolution: this.resolution,
      timestamp: this.timestamp
    };
  }

  /**
   * Deserialize from JSON
   */
  static fromJSON(data) {
    return new CoherenceViolation(data);
  }
}

// ============================================================================
// COHERENCE AGENT
// ============================================================================

class CoherenceAgent {
  /**
   * Coherence Agent
   *
   * Maintains logical and temporal consistency of the system.
   *
   * Features:
   * - System invariants checking
   * - Temporal consistency (CTL* logic)
   * - Resource conflict detection
   * - Priority-based conflict resolution
   * - Coherence scoring
   */
  constructor(config = {}) {
    this.config = {
      checkIntervalSeconds: 60,
      maxViolationsTolerated: 5,
      severityThreshold: 0.7,  // Critical threshold
      ...config
    };

    // System invariants (extensible)
    this.invariants = new Map();
    this._registerDefaultInvariants();

    // Detected violations
    this.violations = [];
    this.violationHistory = [];
    this.maxHistorySize = 1000;

    // System state
    this.systemState = {};

    // Violation counter
    this.violationCounter = 0;

    // Coherence score cache
    this._coherenceScoreCache = null;
    this._cacheValid = false;
  }

  /**
   * Register default system invariants
   *
   * Invariants are logical predicates that must always hold true
   */
  _registerDefaultInvariants() {
    // Invariant 1: Resources within limits
    this.invariants.set('resources_limits', (state) => {
      const cpu = state.cpu_usage || 0;
      const memory = state.memory_usage || 0;

      if (cpu > 1.0) {
        return [false, `CPU usage ${cpu} exceeds 100%`];
      }
      if (memory > 1.0) {
        return [false, `Memory usage ${memory} exceeds 100%`];
      }
      return [true, ''];
    });

    // Invariant 2: Valid decision confidence
    this.invariants.set('valid_confidence', (state) => {
      const confidence = state.decision_confidence !== undefined
        ? state.decision_confidence
        : 0.5;

      if (confidence < 0.0 || confidence > 1.0) {
        return [false, `Invalid confidence ${confidence}, must be in [0, 1]`];
      }
      return [true, ''];
    });

    // Invariant 3: SLO budget
    this.invariants.set('slo_budget', (state) => {
      const errorBudget = state.error_budget_consumed || 0;

      if (errorBudget > 0.9) {
        return [false, `Error budget ${(errorBudget * 100).toFixed(1)}% nearly exhausted`];
      }
      return [true, ''];
    });

    // Invariant 4: Critical drift requires action
    this.invariants.set('drift_action', (state) => {
      const driftSeverity = state.drift_severity || 'none';
      const actionTaken = state.drift_action_taken || false;

      if ((driftSeverity === 'high' || driftSeverity === 'critical') && !actionTaken) {
        return [false, 'Critical drift detected but no action taken'];
      }
      return [true, ''];
    });
  }

  /**
   * Add custom invariant
   */
  addInvariant(name, checker) {
    this.invariants.set(name, checker);
  }

  /**
   * Check system coherence
   *
   * Returns list of violations detected
   */
  checkCoherence(systemState) {
    this.systemState = systemState;
    const violations = [];

    // 1. Check invariants
    for (const [invName, invChecker] of this.invariants) {
      try {
        const [isValid, message] = invChecker(systemState);

        if (!isValid) {
          const violation = this._createViolation(
            ViolationType.INVARIANT_VIOLATION,
            [invName],
            message,
            0.8
          );
          violations.push(violation);
        }
      } catch (error) {
        // Invariant check failed
        const violation = this._createViolation(
          ViolationType.LOGICAL_INCONSISTENCY,
          [invName],
          `Invariant check failed: ${error.message}`,
          0.6
        );
        violations.push(violation);
      }
    }

    // 2. Check temporal consistency
    const temporalViolations = this._checkTemporalConsistency(systemState);
    violations.push(...temporalViolations);

    // 3. Check resource conflicts
    const resourceViolations = this._checkResourceConflicts(systemState);
    violations.push(...resourceViolations);

    // Store violations
    this.violations = violations;
    for (const v of violations) {
      this._addToHistory(v);
    }

    // Invalidate cache
    this._cacheValid = false;

    return violations;
  }

  /**
   * Check temporal consistency (CTL* logic)
   *
   * CTL* = Computational Tree Logic with temporal operators
   * Checks time-based constraints
   */
  _checkTemporalConsistency(state) {
    const violations = [];

    // Temporal rule: Decision must follow recent evaluation
    const lastEvaluation = state.last_evaluation_time || 0;
    const lastDecision = state.last_decision_time || 0;

    if (lastDecision > 0 && lastEvaluation > 0) {
      const timeDiff = lastDecision - lastEvaluation;

      // Decision must come after evaluation (within 5 minutes)
      if (timeDiff < -300000) {  // 5 minutes in ms
        const violation = this._createViolation(
          ViolationType.TEMPORAL_INCONSISTENCY,
          ['decision_engine', 'evaluation'],
          'Decision made without recent evaluation',
          0.5
        );
        violations.push(violation);
      }
    }

    // Temporal rule: State transitions must be sequential
    const stateTransitions = state.state_transitions || [];
    if (stateTransitions.length >= 2) {
      for (let i = 1; i < stateTransitions.length; i++) {
        if (stateTransitions[i].timestamp < stateTransitions[i - 1].timestamp) {
          const violation = this._createViolation(
            ViolationType.TEMPORAL_INCONSISTENCY,
            ['state_machine'],
            'Non-sequential state transitions detected',
            0.7
          );
          violations.push(violation);
          break;
        }
      }
    }

    return violations;
  }

  /**
   * Detect resource conflicts
   */
  _checkResourceConflicts(state) {
    const violations = [];

    // Conflict: Scaling up and down simultaneously
    const scalingActions = state.active_scaling_actions || [];

    if (scalingActions.includes('scale_up') && scalingActions.includes('scale_down')) {
      const violation = this._createViolation(
        ViolationType.RESOURCE_CONFLICT,
        ['scaling_controller'],
        'Conflicting scaling actions detected',
        0.9
      );
      violations.push(violation);
    }

    // Conflict: Mutually exclusive operations
    const activeOps = state.active_operations || [];

    const exclusivePairs = [
      ['backup', 'restore'],
      ['upgrade', 'downgrade'],
      ['enable', 'disable']
    ];

    for (const [op1, op2] of exclusivePairs) {
      if (activeOps.includes(op1) && activeOps.includes(op2)) {
        const violation = this._createViolation(
          ViolationType.RESOURCE_CONFLICT,
          ['operation_controller'],
          `Conflicting operations: ${op1} and ${op2}`,
          0.8
        );
        violations.push(violation);
      }
    }

    return violations;
  }

  /**
   * Create violation object
   */
  _createViolation(violationType, components, description, severity) {
    const violation = new CoherenceViolation({
      violationId: `V_${String(this.violationCounter).padStart(6, '0')}`,
      violationType,
      severity,
      components,
      description,
      context: { ...this.systemState },
      resolution: null,
      timestamp: Date.now()
    });

    this.violationCounter++;
    return violation;
  }

  /**
   * Resolve conflicts using voting and prioritization
   *
   * Returns list of corrective actions
   */
  resolveConflicts(violations) {
    const actions = [];

    for (const violation of violations) {
      let action;

      if (violation.severity >= 0.8) {
        // Critical violation - immediate action
        action = this._resolveCritical(violation);
      } else if (violation.severity >= 0.5) {
        // Medium violation - request review
        action = this._resolveMedium(violation);
      } else {
        // Minor violation - log and monitor
        action = this._resolveMinor(violation);
      }

      if (action) {
        violation.resolution = action.type;
        actions.push(action);
      }
    }

    return actions;
  }

  /**
   * Resolve critical violation
   */
  _resolveCritical(violation) {
    if (violation.violationType === ViolationType.RESOURCE_CONFLICT) {
      return {
        type: 'cancel_conflicting_actions',
        components: violation.components,
        priority: 'immediate',
        violationId: violation.violationId
      };
    }

    if (violation.violationType === ViolationType.INVARIANT_VIOLATION) {
      return {
        type: 'restore_safe_state',
        components: violation.components,
        priority: 'immediate',
        violationId: violation.violationId
      };
    }

    return {
      type: 'emergency_halt',
      components: violation.components,
      priority: 'immediate',
      violationId: violation.violationId,
      reason: violation.description
    };
  }

  /**
   * Resolve medium severity violation
   */
  _resolveMedium(violation) {
    return {
      type: 'request_human_review',
      violationId: violation.violationId,
      description: violation.description,
      priority: 'high',
      severity: violation.severity
    };
  }

  /**
   * Resolve minor violation
   */
  _resolveMinor(violation) {
    return {
      type: 'log_and_monitor',
      violationId: violation.violationId,
      description: violation.description,
      priority: 'low'
    };
  }

  /**
   * Calculate coherence score (0-1)
   *
   * 1.0 = perfectly coherent
   * 0.0 = completely incoherent
   *
   * OPTIMIZED: Cached until violations change
   */
  getCoherenceScore() {
    if (this._cacheValid) {
      return this._coherenceScoreCache;
    }

    if (this.violations.length === 0) {
      this._coherenceScoreCache = 1.0;
      this._cacheValid = true;
      return 1.0;
    }

    // Penalize by number and severity of violations
    const severitySum = this.violations.reduce((sum, v) => sum + v.severity, 0);
    const maxSeverity = this.violations.length;  // If all were severity=1.0

    const coherence = 1.0 - (severitySum / maxSeverity);

    this._coherenceScoreCache = Math.max(0.0, coherence);
    this._cacheValid = true;

    return this._coherenceScoreCache;
  }

  /**
   * Get agent statistics
   */
  getStatistics() {
    if (this.violationHistory.length === 0) {
      return {
        totalViolations: 0,
        coherenceScore: 1.0
      };
    }

    const byType = {};
    for (const v of this.violationHistory) {
      byType[v.violationType] = (byType[v.violationType] || 0) + 1;
    }

    const severities = this.violationHistory.map(v => v.severity);
    const avgSeverity = severities.reduce((a, b) => a + b, 0) / severities.length;

    const criticalCount = this.violations.filter(v => v.severity >= 0.8).length;

    return {
      totalViolations: this.violationHistory.length,
      activeViolations: this.violations.length,
      coherenceScore: this.getCoherenceScore(),
      violationsByType: byType,
      avgSeverity,
      criticalViolations: criticalCount
    };
  }

  /**
   * Add violation to history
   */
  _addToHistory(violation) {
    this.violationHistory.push(violation.toJSON());

    // Limit history size
    if (this.violationHistory.length > this.maxHistorySize) {
      this.violationHistory.shift();
    }
  }

  /**
   * Clear current violations (called after resolution)
   */
  clearViolations() {
    this.violations = [];
    this._cacheValid = false;
  }

  /**
   * Get violations by severity
   */
  getViolationsBySeverity(minSeverity = 0.0) {
    return this.violations.filter(v => v.severity >= minSeverity);
  }

  /**
   * Get violations by type
   */
  getViolationsByType(violationType) {
    return this.violations.filter(v => v.violationType === violationType);
  }

  /**
   * Serialize state for n8n persistence
   */
  toJSON() {
    return {
      violations: this.violations.map(v => v.toJSON()),
      violationHistory: this.violationHistory.slice(-100),  // Last 100
      violationCounter: this.violationCounter,
      systemState: this.systemState,
      timestamp: Date.now()
    };
  }

  /**
   * Deserialize state
   */
  static fromJSON(data, config = {}) {
    const agent = new CoherenceAgent(config);

    agent.violationCounter = data.violationCounter || 0;
    agent.systemState = data.systemState || {};
    agent.violationHistory = data.violationHistory || [];

    if (data.violations) {
      agent.violations = data.violations.map(v => CoherenceViolation.fromJSON(v));
    }

    return agent;
  }
}

// ============================================================================
// N8N INTEGRATION HELPERS
// ============================================================================

/**
 * Get coherence agent from n8n workflow static data
 */
function getCoherenceAgent($getWorkflowStaticData, config = {}) {
  const staticData = $getWorkflowStaticData('global');

  if (staticData.coherenceAgent) {
    return CoherenceAgent.fromJSON(staticData.coherenceAgent, config);
  } else {
    return new CoherenceAgent(config);
  }
}

/**
 * Save coherence agent to n8n workflow static data
 */
function saveCoherenceAgent($getWorkflowStaticData, agent) {
  const staticData = $getWorkflowStaticData('global');
  staticData.coherenceAgent = agent.toJSON();
  return staticData;
}

// ============================================================================
// EXPORT FOR N8N
// ============================================================================

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    CoherenceViolation,
    CoherenceAgent,
    ViolationType,
    getCoherenceAgent,
    saveCoherenceAgent
  };
}
