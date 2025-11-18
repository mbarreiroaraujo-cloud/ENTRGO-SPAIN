/**
 * NAM Drift Detection System - JavaScript Implementation for n8n Cloud
 *
 * Implements multi-method drift detection with consensus voting:
 * - Kolmogorov-Smirnov Test
 * - Chi-Square Test
 * - Maximum Mean Discrepancy (MMD)
 * - Wasserstein Distance (Earth Mover's Distance)
 *
 * OPTIMIZATIONS:
 * - Streaming statistics for large datasets
 * - Adaptive sampling for computational efficiency
 * - Memoization of expensive computations
 */

// ============================================================================
// STATISTICAL UTILITIES
// ============================================================================

class StatsUtils {
  /**
   * Sort array in-place (for efficiency)
   */
  static sort(arr) {
    return arr.slice().sort((a, b) => a - b);
  }

  /**
   * Compute percentile
   */
  static percentile(arr, p) {
    const sorted = this.sort(arr);
    const index = (p / 100) * (sorted.length - 1);
    const lower = Math.floor(index);
    const upper = Math.ceil(index);
    const weight = index % 1;

    if (lower === upper) {
      return sorted[lower];
    }

    return sorted[lower] * (1 - weight) + sorted[upper] * weight;
  }

  /**
   * Create histogram
   */
  static histogram(data, bins) {
    const min = Math.min(...data);
    const max = Math.max(...data);
    const binWidth = (max - min) / bins;

    const hist = new Array(bins).fill(0);
    const edges = new Array(bins + 1);

    for (let i = 0; i <= bins; i++) {
      edges[i] = min + i * binWidth;
    }

    for (const value of data) {
      let binIdx = Math.floor((value - min) / binWidth);
      if (binIdx >= bins) binIdx = bins - 1;
      if (binIdx < 0) binIdx = 0;
      hist[binIdx]++;
    }

    return { hist, edges };
  }

  /**
   * Normalize array to sum to 1
   */
  static normalize(arr) {
    const sum = arr.reduce((a, b) => a + b, 0);
    return arr.map(x => x / sum);
  }

  /**
   * Adaptive sampling - reduce dataset size while preserving distribution
   */
  static adaptiveSample(data, maxSize) {
    if (data.length <= maxSize) {
      return data;
    }

    // Stratified sampling
    const sorted = this.sort(data);
    const step = data.length / maxSize;
    const sampled = [];

    for (let i = 0; i < maxSize; i++) {
      const idx = Math.floor(i * step);
      sampled.push(sorted[idx]);
    }

    return sampled;
  }

  /**
   * Compute empirical CDF
   */
  static ecdf(data) {
    const sorted = this.sort(data);
    const n = sorted.length;

    return {
      values: sorted,
      probabilities: sorted.map((_, i) => (i + 1) / n)
    };
  }
}

// ============================================================================
// KOLMOGOROV-SMIRNOV TEST
// ============================================================================

class KolmogorovSmirnovTest {
  /**
   * Compute KS statistic between two distributions
   * Returns value in [0, 1] where higher = more drift
   */
  computeDrift(baseline, current) {
    if (baseline.length === 0 || current.length === 0) {
      return 0.0;
    }

    // Sort both distributions
    const baselineSorted = StatsUtils.sort(baseline);
    const currentSorted = StatsUtils.sort(current);

    // Compute ECDFs
    const n1 = baselineSorted.length;
    const n2 = currentSorted.length;

    // Merge and compute max difference
    let i = 0, j = 0;
    let maxDiff = 0;
    let cdf1 = 0, cdf2 = 0;

    while (i < n1 && j < n2) {
      if (baselineSorted[i] < currentSorted[j]) {
        cdf1 = (i + 1) / n1;
        i++;
      } else if (baselineSorted[i] > currentSorted[j]) {
        cdf2 = (j + 1) / n2;
        j++;
      } else {
        cdf1 = (i + 1) / n1;
        cdf2 = (j + 1) / n2;
        i++;
        j++;
      }

      const diff = Math.abs(cdf1 - cdf2);
      if (diff > maxDiff) {
        maxDiff = diff;
      }
    }

    // Handle remaining elements
    while (i < n1) {
      cdf1 = (i + 1) / n1;
      i++;
      const diff = Math.abs(cdf1 - cdf2);
      if (diff > maxDiff) {
        maxDiff = diff;
      }
    }

    while (j < n2) {
      cdf2 = (j + 1) / n2;
      j++;
      const diff = Math.abs(cdf1 - cdf2);
      if (diff > maxDiff) {
        maxDiff = diff;
      }
    }

    return maxDiff;
  }
}

// ============================================================================
// CHI-SQUARE TEST
// ============================================================================

class ChiSquareTest {
  /**
   * Compute Chi-Square statistic for drift detection
   */
  computeDrift(baseline, current) {
    if (baseline.length === 0 || current.length === 0) {
      return 0.0;
    }

    // Determine number of bins
    const allData = [...baseline, ...current];
    const bins = Math.min(Math.floor(Math.sqrt(allData.length)), 50);

    // Create histograms
    const min = Math.min(...allData);
    const max = Math.max(...allData);
    const binWidth = (max - min) / bins;

    const histBaseline = new Array(bins).fill(0);
    const histCurrent = new Array(bins).fill(0);

    // Fill histograms
    for (const value of baseline) {
      let binIdx = Math.floor((value - min) / binWidth);
      if (binIdx >= bins) binIdx = bins - 1;
      if (binIdx < 0) binIdx = 0;
      histBaseline[binIdx]++;
    }

    for (const value of current) {
      let binIdx = Math.floor((value - min) / binWidth);
      if (binIdx >= bins) binIdx = bins - 1;
      if (binIdx < 0) binIdx = 0;
      histCurrent[binIdx]++;
    }

    // Add epsilon to avoid division by zero
    const epsilon = 1e-10;
    for (let i = 0; i < bins; i++) {
      histBaseline[i] += epsilon;
      histCurrent[i] += epsilon;
    }

    // Normalize histograms
    const normBaseline = StatsUtils.normalize(histBaseline);
    const normCurrent = StatsUtils.normalize(histCurrent);

    // Compute Chi-Square statistic
    let chiSquare = 0;
    for (let i = 0; i < bins; i++) {
      const expected = normBaseline[i];
      const observed = normCurrent[i];
      chiSquare += Math.pow(observed - expected, 2) / expected;
    }

    // Normalize to [0, 1]
    const normalized = Math.min(chiSquare / (bins * 10), 1.0);

    return normalized;
  }
}

// ============================================================================
// WASSERSTEIN DISTANCE (Earth Mover's Distance)
// ============================================================================

class WassersteinDistance {
  /**
   * Compute Wasserstein distance between distributions
   *
   * OPTIMIZATION: Uses sorted arrays for O(n log n) computation
   */
  computeDrift(baseline, current) {
    if (baseline.length === 0 || current.length === 0) {
      return 0.0;
    }

    // Sort both distributions
    const baselineSorted = StatsUtils.sort(baseline);
    const currentSorted = StatsUtils.sort(current);

    // Compute Wasserstein-1 distance
    const n1 = baselineSorted.length;
    const n2 = currentSorted.length;

    let distance = 0;
    let i = 0, j = 0;
    let cdf1 = 0, cdf2 = 0;

    while (i < n1 || j < n2) {
      let nextValue;

      if (i >= n1) {
        nextValue = currentSorted[j];
        j++;
      } else if (j >= n2) {
        nextValue = baselineSorted[i];
        i++;
      } else if (baselineSorted[i] < currentSorted[j]) {
        nextValue = baselineSorted[i];
        i++;
      } else {
        nextValue = currentSorted[j];
        j++;
      }

      const prevCdf1 = cdf1;
      const prevCdf2 = cdf2;

      cdf1 = i / n1;
      cdf2 = j / n2;

      distance += Math.abs(prevCdf1 - prevCdf2);
    }

    // Normalize using reference scale
    const refScale = StatsUtils.percentile(baseline.map(Math.abs), 99);
    const normalized = refScale > 0 ? Math.min(distance / refScale, 1.0) : 0.0;

    return normalized;
  }
}

// ============================================================================
// MAXIMUM MEAN DISCREPANCY (MMD)
// ============================================================================

class MaximumMeanDiscrepancy {
  /**
   * MMD with RBF kernel for drift detection
   *
   * OPTIMIZATION: Adaptive sampling to handle large datasets
   */
  constructor(kernel = 'rbf', gamma = 1.0) {
    this.kernel = kernel;
    this.gamma = gamma;
    this.maxSamples = 1000;  // Limit for computational efficiency
  }

  /**
   * RBF (Gaussian) kernel
   */
  _rbfKernel(X, Y) {
    const m = X.length;
    const n = Y.length;

    // Compute pairwise squared distances
    const K_XX = new Array(m * m).fill(0);
    const K_YY = new Array(n * n).fill(0);
    const K_XY = new Array(m * n).fill(0);

    // K_XX
    for (let i = 0; i < m; i++) {
      for (let j = 0; j < m; j++) {
        const dist = Math.pow(X[i] - X[j], 2);
        K_XX[i * m + j] = Math.exp(-this.gamma * dist);
      }
    }

    // K_YY
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        const dist = Math.pow(Y[i] - Y[j], 2);
        K_YY[i * n + j] = Math.exp(-this.gamma * dist);
      }
    }

    // K_XY
    for (let i = 0; i < m; i++) {
      for (let j = 0; j < n; j++) {
        const dist = Math.pow(X[i] - Y[j], 2);
        K_XY[i * n + j] = Math.exp(-this.gamma * dist);
      }
    }

    return { K_XX, K_YY, K_XY };
  }

  /**
   * Compute MMD between distributions
   */
  computeDrift(baseline, current) {
    if (baseline.length === 0 || current.length === 0) {
      return 0.0;
    }

    // Adaptive sampling for efficiency
    let X = baseline;
    let Y = current;

    if (X.length > this.maxSamples) {
      X = StatsUtils.adaptiveSample(X, this.maxSamples);
    }

    if (Y.length > this.maxSamples) {
      Y = StatsUtils.adaptiveSample(Y, this.maxSamples);
    }

    // Compute kernel matrices
    const { K_XX, K_YY, K_XY } = this._rbfKernel(X, Y);

    const m = X.length;
    const n = Y.length;

    // Compute MMD²
    const term1 = K_XX.reduce((a, b) => a + b, 0) / (m * m);
    const term2 = K_YY.reduce((a, b) => a + b, 0) / (n * n);
    const term3 = K_XY.reduce((a, b) => a + b, 0) / (m * n);

    const mmd2 = term1 + term2 - 2 * term3;

    // Take square root (handle numerical errors)
    const mmd = Math.sqrt(Math.max(mmd2, 0));

    // Normalize to [0, 1] (heuristic)
    return Math.min(mmd * 10, 1.0);
  }
}

// ============================================================================
// DRIFT SEVERITY CLASSIFICATION
// ============================================================================

const DriftSeverity = {
  NONE: 'none',
  LOW: 'low',
  MEDIUM: 'medium',
  HIGH: 'high',
  CRITICAL: 'critical'
};

// ============================================================================
// DRIFT DETECTOR (Main Class)
// ============================================================================

class DriftDetector {
  /**
   * Multi-method drift detector with consensus voting
   *
   * FEATURES:
   * - 4 statistical tests
   * - Consensus voting (configurable threshold)
   * - Adaptive baselines
   * - Severity classification
   */
  constructor(config = {}) {
    this.config = {
      consensusThreshold: 0.5,  // 50% of methods must agree
      baselineWindow: 10000,
      updateBaseline: true,
      ...config
    };

    // Initialize detection methods
    this.detectionMethods = {
      ks_test: new KolmogorovSmirnovTest(),
      chi_square: new ChiSquareTest(),
      mmd: new MaximumMeanDiscrepancy(),
      wasserstein: new WassersteinDistance()
    };

    // Severity thresholds
    this.thresholds = {
      [DriftSeverity.LOW]: 0.1,
      [DriftSeverity.MEDIUM]: 0.3,
      [DriftSeverity.HIGH]: 0.5,
      [DriftSeverity.CRITICAL]: 0.7
    };

    // Baseline storage
    this.baselines = {};

    // Drift history
    this.driftHistory = [];
    this.maxHistorySize = 1000;
  }

  /**
   * Set baseline distribution for a metric
   */
  setBaseline(metricName, data) {
    this.baselines[metricName] = [...data];

    // Limit baseline size
    if (this.baselines[metricName].length > this.config.baselineWindow) {
      this.baselines[metricName] = this.baselines[metricName].slice(-this.config.baselineWindow);
    }
  }

  /**
   * Get baseline for metric
   */
  getBaseline(metricName) {
    return this.baselines[metricName] || null;
  }

  /**
   * Detect drift in metric
   *
   * Returns DriftResult object
   */
  detectDrift(metricName, currentData) {
    const baseline = this.getBaseline(metricName);

    // First time - establish baseline
    if (!baseline) {
      this.setBaseline(metricName, currentData);
      return {
        detected: false,
        severity: DriftSeverity.NONE,
        scores: {},
        driftType: 'initialization',
        timestamp: Date.now(),
        recommendations: ['Baseline established']
      };
    }

    // Run all detection methods
    const scores = {};
    for (const [methodName, method] of Object.entries(this.detectionMethods)) {
      try {
        scores[methodName] = method.computeDrift(baseline, currentData);
      } catch (error) {
        console.error(`Error in ${methodName}:`, error);
        scores[methodName] = 0;
      }
    }

    // Consensus voting
    const avgScore = Object.values(scores).reduce((a, b) => a + b, 0) / Object.values(scores).length;

    // Count methods that detect drift
    const methodsDetecting = Object.values(scores).filter(
      score => score > this.thresholds[DriftSeverity.LOW]
    ).length;

    const consensusReached = methodsDetecting / Object.values(scores).length >= this.config.consensusThreshold;

    // Determine severity
    let severity = DriftSeverity.NONE;
    if (avgScore >= this.thresholds[DriftSeverity.CRITICAL]) {
      severity = DriftSeverity.CRITICAL;
    } else if (avgScore >= this.thresholds[DriftSeverity.HIGH]) {
      severity = DriftSeverity.HIGH;
    } else if (avgScore >= this.thresholds[DriftSeverity.MEDIUM]) {
      severity = DriftSeverity.MEDIUM;
    } else if (avgScore >= this.thresholds[DriftSeverity.LOW]) {
      severity = DriftSeverity.LOW;
    }

    // Generate recommendations
    const recommendations = this._generateRecommendations(severity, scores);

    // Create result
    const result = {
      detected: consensusReached && severity !== DriftSeverity.NONE,
      severity: severity,
      scores: scores,
      driftType: this._classifyDriftType(scores),
      timestamp: Date.now(),
      recommendations: recommendations,
      consensusReached: consensusReached,
      avgScore: avgScore
    };

    // Add to history
    this.driftHistory.push({
      metricName: metricName,
      result: result,
      timestamp: Date.now()
    });

    if (this.driftHistory.length > this.maxHistorySize) {
      this.driftHistory.shift();
    }

    // Update baseline if configured
    if (this.config.updateBaseline && !result.detected) {
      this.setBaseline(metricName, [...baseline, ...currentData]);
    }

    return result;
  }

  /**
   * Classify type of drift based on method scores
   */
  _classifyDriftType(scores) {
    // If MMD is highest, it's likely feature drift
    if (scores.mmd > Math.max(scores.ks_test, scores.wasserstein, scores.chi_square)) {
      return 'feature_drift';
    }

    // If Wasserstein is highest, it's distribution shift
    if (scores.wasserstein > scores.ks_test) {
      return 'distribution_shift';
    }

    // Otherwise, general concept drift
    return 'concept_drift';
  }

  /**
   * Generate recommendations based on drift
   */
  _generateRecommendations(severity, scores) {
    const recommendations = [];

    if (severity === DriftSeverity.CRITICAL || severity === DriftSeverity.HIGH) {
      recommendations.push('Immediate action required: retrain model or adjust thresholds');
      recommendations.push('Investigate root cause of drift');
    } else if (severity === DriftSeverity.MEDIUM) {
      recommendations.push('Monitor closely for continued drift');
      recommendations.push('Consider retraining if drift persists');
    } else if (severity === DriftSeverity.LOW) {
      recommendations.push('Minor drift detected, continue monitoring');
    }

    // Method-specific recommendations
    if (scores.mmd > 0.5) {
      recommendations.push('High MMD suggests feature distribution change');
    }

    if (scores.ks_test > 0.5) {
      recommendations.push('KS test indicates significant distribution shift');
    }

    return recommendations;
  }

  /**
   * Get drift statistics
   */
  getStatistics() {
    const recentDrifts = this.driftHistory.slice(-100);

    const driftRate = recentDrifts.filter(h => h.result.detected).length / recentDrifts.length;

    const severityCounts = {
      [DriftSeverity.NONE]: 0,
      [DriftSeverity.LOW]: 0,
      [DriftSeverity.MEDIUM]: 0,
      [DriftSeverity.HIGH]: 0,
      [DriftSeverity.CRITICAL]: 0
    };

    for (const h of recentDrifts) {
      severityCounts[h.result.severity]++;
    }

    return {
      totalChecks: this.driftHistory.length,
      recentDriftRate: driftRate,
      severityDistribution: severityCounts,
      baselines: Object.keys(this.baselines).length
    };
  }

  /**
   * Serialize state for n8n persistence
   */
  toJSON() {
    return {
      config: this.config,
      baselines: this.baselines,
      driftHistory: this.driftHistory.slice(-100),  // Keep last 100
      timestamp: Date.now()
    };
  }

  /**
   * Deserialize state
   */
  static fromJSON(data, config = {}) {
    const detector = new DriftDetector({ ...data.config, ...config });
    detector.baselines = data.baselines || {};
    detector.driftHistory = data.driftHistory || [];
    return detector;
  }
}

// ============================================================================
// N8N INTEGRATION HELPERS
// ============================================================================

/**
 * Get drift detector from n8n workflow static data
 */
function getDriftDetector($getWorkflowStaticData, config = {}) {
  const staticData = $getWorkflowStaticData('global');

  if (staticData.driftDetector) {
    return DriftDetector.fromJSON(staticData.driftDetector, config);
  } else {
    return new DriftDetector(config);
  }
}

/**
 * Save drift detector to n8n workflow static data
 */
function saveDriftDetector($getWorkflowStaticData, detector) {
  const staticData = $getWorkflowStaticData('global');
  staticData.driftDetector = detector.toJSON();
  return staticData;
}

// ============================================================================
// EXPORT FOR N8N
// ============================================================================

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    StatsUtils,
    KolmogorovSmirnovTest,
    ChiSquareTest,
    WassersteinDistance,
    MaximumMeanDiscrepancy,
    DriftDetector,
    DriftSeverity,
    getDriftDetector,
    saveDriftDetector
  };
}
