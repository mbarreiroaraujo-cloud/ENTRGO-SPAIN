/**
 * NAM COMPLETE SYSTEM - MASTER VALIDATION SCRIPT
 *
 * Orchestrates all tests and generates comprehensive validation reports
 *
 * Features:
 * - Runs all 10 critical tests
 * - Generates detailed HTML/JSON reports
 * - Validates against success criteria
 * - Produces executive summary
 * - Performance profiling
 * - Error analysis
 *
 * SUCCESS CRITERIA:
 *  Overall score >= 90%
 *  Test pass rate >= 95%
 *  Autonomy rate >= 80% (within 1000 cycles)
 *  Memory growth < 10% (100,000 cycles)
 *  Zero critical failures
 */

const fs = require('fs');
const path = require('path');

// Import test suite
const {
  TestRunner,
  test1_Convergence,
  test2_MemoryLeak,
  test3_DriftDetectionAccuracy,
  test4_HypothesisEvolution,
  test5_CoherenceUnderStress,
  test6_ConcurrentDecisions,
  test7_CircuitBreaker,
  test8_PerformanceBenchmarks,
  test9_CatastrophicRecovery,
  test10_BusinessMetrics
} = require('./test_complete_system');

// ============================================================================
// VALIDATION REPORT GENERATOR
// ============================================================================

class ValidationReportGenerator {
  constructor() {
    this.startTime = Date.now();
    this.results = null;
  }

  /**
   * Run complete validation
   */
  async runCompleteValidation() {
    console.log('\n' + 'P'.repeat(80));
    console.log('  NAM COMPLETE SYSTEM - MASTER VALIDATION');
    console.log('P'.repeat(80) + '\n');

    console.log('=Ë Validation Scope:');
    console.log('  " 10 Critical Tests');
    console.log('  " Performance Benchmarking');
    console.log('  " Business Metrics Analysis');
    console.log('  " System Stability Verification');
    console.log('  " Comprehensive Reporting\n');

    // Run all tests
    const runner = new TestRunner();

    runner.test('Test 1: Convergence (10,000 cycles)', test1_Convergence, { timeout: 600000, critical: true });
    runner.test('Test 2: Memory Leak (100,000 cycles)', test2_MemoryLeak, { timeout: 900000, critical: true });
    runner.test('Test 3: Drift Detection Accuracy', test3_DriftDetectionAccuracy, { timeout: 60000, critical: true });
    runner.test('Test 4: Hypothesis Evolution (100 generations)', test4_HypothesisEvolution, { timeout: 120000, critical: true });
    runner.test('Test 5: Coherence Under Stress (1000 states)', test5_CoherenceUnderStress, { timeout: 60000, critical: true });
    runner.test('Test 6: Concurrent Decisions (1000 simultaneous)', test6_ConcurrentDecisions, { timeout: 120000, critical: true });
    runner.test('Test 7: Circuit Breaker (50% failures)', test7_CircuitBreaker, { timeout: 60000, critical: true });
    runner.test('Test 8: Performance Benchmarks', test8_PerformanceBenchmarks, { timeout: 120000, critical: true });
    runner.test('Test 9: Catastrophic Recovery', test9_CatastrophicRecovery, { timeout: 60000, critical: true });
    runner.test('Test 10: Business Metrics (ROI/Precision/Recall)', test10_BusinessMetrics, { timeout: 120000, critical: true });

    this.results = await runner.runAll();

    // Generate reports
    await this.generateAllReports();

    return this.results;
  }

  /**
   * Generate all report formats
   */
  async generateAllReports() {
    console.log('\n=Ä Generating Reports...\n');

    // 1. Console summary (already printed)
    console.log('   Console summary generated');

    // 2. JSON report
    const jsonReport = this.generateJSONReport();
    const jsonPath = path.join(__dirname, 'validation_report.json');
    fs.writeFileSync(jsonPath, JSON.stringify(jsonReport, null, 2));
    console.log(`   JSON report: ${jsonPath}`);

    // 3. HTML report
    const htmlReport = this.generateHTMLReport();
    const htmlPath = path.join(__dirname, 'validation_report.html');
    fs.writeFileSync(htmlPath, htmlReport);
    console.log(`   HTML report: ${htmlPath}`);

    // 4. Markdown summary
    const mdReport = this.generateMarkdownReport();
    const mdPath = path.join(__dirname, 'validation_summary.md');
    fs.writeFileSync(mdPath, mdReport);
    console.log(`   Markdown summary: ${mdPath}`);

    // 5. Executive summary
    const execSummary = this.generateExecutiveSummary();
    const execPath = path.join(__dirname, 'executive_summary.txt');
    fs.writeFileSync(execPath, execSummary);
    console.log(`   Executive summary: ${execPath}`);

    console.log('\n All reports generated successfully!\n');
  }

  /**
   * Generate JSON report
   */
  generateJSONReport() {
    return {
      validation: {
        timestamp: new Date().toISOString(),
        duration_seconds: (Date.now() - this.startTime) / 1000,
        version: '1.0.0',
        system: 'NAM Complete System - JavaScript'
      },
      results: {
        overall_score: this.results.overallScore,
        pass_rate: this.results.passRate,
        passed: this.results.passed,
        total_tests: this.results.results.length,
        passed_tests: this.results.results.filter(r => r.passed).length,
        failed_tests: this.results.results.filter(r => !r.passed).length
      },
      success_criteria: {
        overall_score_target: 90,
        overall_score_actual: this.results.overallScore,
        overall_score_met: this.results.overallScore >= 90,
        pass_rate_target: 0.95,
        pass_rate_actual: this.results.passRate,
        pass_rate_met: this.results.passRate >= 0.95,
        all_criteria_met: this.results.passed
      },
      tests: this.results.results.map(r => ({
        name: r.name,
        passed: r.passed,
        score: r.score,
        duration_ms: r.duration,
        details: r.details,
        error: r.error
      })),
      analysis: this.analyzeResults()
    };
  }

  /**
   * Generate HTML report
   */
  generateHTMLReport() {
    const passRate = (this.results.passRate * 100).toFixed(1);
    const overallScore = this.results.overallScore.toFixed(1);

    let html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>NAM Complete System - Validation Report</title>
  <style>
    body {
      font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
      line-height: 1.6;
      max-width: 1200px;
      margin: 0 auto;
      padding: 20px;
      background: #f5f5f5;
    }
    .header {
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      color: white;
      padding: 30px;
      border-radius: 10px;
      margin-bottom: 30px;
    }
    .header h1 {
      margin: 0;
      font-size: 2.5em;
    }
    .header p {
      margin: 10px 0 0 0;
      opacity: 0.9;
    }
    .summary {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
      gap: 20px;
      margin-bottom: 30px;
    }
    .card {
      background: white;
      padding: 20px;
      border-radius: 8px;
      box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .card h3 {
      margin: 0 0 10px 0;
      color: #333;
    }
    .metric {
      font-size: 2.5em;
      font-weight: bold;
      margin: 10px 0;
    }
    .metric.pass { color: #10b981; }
    .metric.fail { color: #ef4444; }
    .tests {
      background: white;
      padding: 20px;
      border-radius: 8px;
      box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .test-item {
      padding: 15px;
      margin: 10px 0;
      border-left: 4px solid #ddd;
      background: #f9f9f9;
    }
    .test-item.pass {
      border-left-color: #10b981;
      background: #ecfdf5;
    }
    .test-item.fail {
      border-left-color: #ef4444;
      background: #fef2f2;
    }
    .test-item h4 {
      margin: 0 0 10px 0;
    }
    .test-details {
      font-size: 0.9em;
      color: #666;
      margin-top: 10px;
    }
    .badge {
      display: inline-block;
      padding: 4px 12px;
      border-radius: 20px;
      font-size: 0.85em;
      font-weight: bold;
    }
    .badge.pass {
      background: #10b981;
      color: white;
    }
    .badge.fail {
      background: #ef4444;
      color: white;
    }
  </style>
</head>
<body>
  <div class="header">
    <h1><¯ NAM Complete System</h1>
    <p>Validation Report - ${new Date().toLocaleDateString()} ${new Date().toLocaleTimeString()}</p>
  </div>

  <div class="summary">
    <div class="card">
      <h3>Overall Score</h3>
      <div class="metric ${this.results.overallScore >= 90 ? 'pass' : 'fail'}">${overallScore}%</div>
      <p>Target: e 90%</p>
    </div>

    <div class="card">
      <h3>Pass Rate</h3>
      <div class="metric ${this.results.passRate >= 0.95 ? 'pass' : 'fail'}">${passRate}%</div>
      <p>Target: e 95%</p>
    </div>

    <div class="card">
      <h3>Tests Passed</h3>
      <div class="metric pass">${this.results.results.filter(r => r.passed).length}/${this.results.results.length}</div>
      <p>${this.results.results.filter(r => r.passed).length} successful tests</p>
    </div>

    <div class="card">
      <h3>Overall Status</h3>
      <div class="metric ${this.results.passed ? 'pass' : 'fail'}">${this.results.passed ? ' PASS' : 'L FAIL'}</div>
      <p>${this.results.passed ? 'All criteria met' : 'Some criteria not met'}</p>
    </div>
  </div>

  <div class="tests">
    <h2>Test Results</h2>
`;

    for (const result of this.results.results) {
      html += `
    <div class="test-item ${result.passed ? 'pass' : 'fail'}">
      <h4>
        ${result.name}
        <span class="badge ${result.passed ? 'pass' : 'fail'}">${result.passed ? 'PASS' : 'FAIL'}</span>
      </h4>
      <div>Score: <strong>${result.score.toFixed(1)}%</strong></div>
      <div>Duration: ${result.duration}ms</div>
      ${result.error ? `<div class="test-details">Error: ${result.error}</div>` : ''}
      ${result.details ? `<div class="test-details"><pre>${JSON.stringify(result.details, null, 2)}</pre></div>` : ''}
    </div>
`;
    }

    html += `
  </div>
</body>
</html>
`;

    return html;
  }

  /**
   * Generate Markdown report
   */
  generateMarkdownReport() {
    let md = `# NAM Complete System - Validation Summary\n\n`;
    md += `**Date:** ${new Date().toISOString()}\n`;
    md += `**Duration:** ${((Date.now() - this.startTime) / 1000).toFixed(1)}s\n\n`;

    md += `## Overall Results\n\n`;
    md += `| Metric | Target | Actual | Status |\n`;
    md += `|--------|--------|--------|--------|\n`;
    md += `| Overall Score | e 90% | ${this.results.overallScore.toFixed(1)}% | ${this.results.overallScore >= 90 ? '' : 'L'} |\n`;
    md += `| Pass Rate | e 95% | ${(this.results.passRate * 100).toFixed(1)}% | ${this.results.passRate >= 0.95 ? '' : 'L'} |\n`;
    md += `| Tests Passed | - | ${this.results.results.filter(r => r.passed).length}/${this.results.results.length} | ${this.results.passRate >= 0.95 ? '' : 'L'} |\n\n`;

    md += `## Individual Test Results\n\n`;
    for (const result of this.results.results) {
      md += `### ${result.passed ? '' : 'L'} ${result.name}\n\n`;
      md += `- **Score:** ${result.score.toFixed(1)}%\n`;
      md += `- **Duration:** ${result.duration}ms\n`;
      if (result.error) {
        md += `- **Error:** ${result.error}\n`;
      }
      md += `\n`;
    }

    return md;
  }

  /**
   * Generate executive summary
   */
  generateExecutiveSummary() {
    const summary = [];

    summary.push('TPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPW');
    summary.push('Q                NAM COMPLETE SYSTEM - EXECUTIVE SUMMARY                       Q');
    summary.push('ZPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPP]');
    summary.push('');

    summary.push(`Date: ${new Date().toLocaleDateString()} ${new Date().toLocaleTimeString()}`);
    summary.push(`Duration: ${((Date.now() - this.startTime) / 1000).toFixed(1)} seconds`);
    summary.push('');

    summary.push('  OVERALL STATUS                                                              ');
    summary.push(` Overall Score:    ${this.results.overallScore.toFixed(1)}% ${this.results.overallScore >= 90 ? '' : 'L'} (Target: e 90%)                              `);
    summary.push(` Pass Rate:        ${(this.results.passRate * 100).toFixed(1)}% ${this.results.passRate >= 0.95 ? '' : 'L'} (Target: e 95%)                               `);
    summary.push(` Tests Passed:     ${this.results.results.filter(r => r.passed).length}/${this.results.results.length} ${this.results.passRate >= 0.95 ? '' : 'L'}                                                     `);
    summary.push(` Final Verdict:    ${this.results.passed ? ' SYSTEM VALIDATED' : 'L VALIDATION FAILED'}                                `);
    summary.push('                                                                              ');
    summary.push('');

    summary.push('  TEST RESULTS                                                                ');
    for (const result of this.results.results) {
      const status = result.passed ? '' : 'L';
      const name = result.name.padEnd(60);
      const score = `${result.score.toFixed(1)}%`.padStart(6);
      summary.push(` ${status} ${name} ${score} `);
    }
    summary.push('                                                                              ');
    summary.push('');

    // Analysis
    const analysis = this.analyzeResults();
    summary.push('  KEY FINDINGS                                                                ');
    for (const finding of analysis.key_findings) {
      summary.push(` " ${finding.padEnd(75)} `);
    }
    summary.push('                                                                              ');
    summary.push('');

    if (!this.results.passed) {
      summary.push('  RECOMMENDATIONS                                                             ');
      for (const rec of analysis.recommendations) {
        summary.push(` " ${rec.padEnd(75)} `);
      }
      summary.push('                                                                              ');
      summary.push('');
    }

    summary.push('PPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPP');

    return summary.join('\n');
  }

  /**
   * Analyze results
   */
  analyzeResults() {
    const analysis = {
      key_findings: [],
      recommendations: [],
      strengths: [],
      weaknesses: []
    };

    // Overall performance
    if (this.results.overallScore >= 90) {
      analysis.key_findings.push('System meets all performance criteria');
      analysis.strengths.push('Excellent overall score');
    } else {
      analysis.key_findings.push('System does not meet minimum score requirement');
      analysis.weaknesses.push('Overall score below 90%');
      analysis.recommendations.push('Review failed tests and improve implementation');
    }

    // Pass rate
    if (this.results.passRate >= 0.95) {
      analysis.strengths.push('High test pass rate');
    } else {
      analysis.weaknesses.push('Test pass rate below 95%');
      analysis.recommendations.push('Investigate and fix failing tests');
    }

    // Individual test analysis
    for (const result of this.results.results) {
      if (!result.passed) {
        analysis.weaknesses.push(`Failed: ${result.name}`);
        analysis.recommendations.push(`Fix issues in: ${result.name}`);
      } else if (result.score >= 95) {
        analysis.strengths.push(`Excellent: ${result.name}`);
      }
    }

    return analysis;
  }
}

// ============================================================================
// MAIN EXECUTION
// ============================================================================

async function main() {
  console.log('\n=€ Starting NAM Complete System Validation...\n');

  const validator = new ValidationReportGenerator();

  try {
    const results = await validator.runCompleteValidation();

    console.log('\n' + 'P'.repeat(80));
    console.log('  VALIDATION COMPLETE');
    console.log('P'.repeat(80));
    console.log(`\nFinal Verdict: ${results.passed ? ' SYSTEM VALIDATED' : 'L VALIDATION FAILED'}`);
    console.log(`Overall Score: ${results.overallScore.toFixed(1)}%`);
    console.log(`Pass Rate: ${(results.passRate * 100).toFixed(1)}%\n`);

    // Exit with appropriate code
    process.exit(results.passed ? 0 : 1);

  } catch (error) {
    console.error('\nL Fatal validation error:', error);
    process.exit(1);
  }
}

// Run if called directly
if (require.main === module) {
  main().catch(error => {
    console.error('\nL Fatal error:', error);
    process.exit(1);
  });
}

// Export for use in other scripts
module.exports = {
  ValidationReportGenerator
};
