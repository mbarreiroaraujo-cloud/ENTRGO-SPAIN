#!/usr/bin/env node
/**
 * NAM INTEGRATED WORKFLOW BUILDER
 *
 * This script generates a complete n8n workflow JSON file with ALL NAM
 * JavaScript code embedded and ready to import.
 *
 * Usage:
 *   node build_integrated_workflow.js
 *
 * Output:
 *   NAM_COMPLETE_INTEGRATED_SYSTEM.json (ready for n8n import)
 */

const fs = require('fs');
const path = require('path');

console.log('\n=( Building NAM Complete Integrated System...\n');

// ============================================================================
// READ ALL COMPONENT FILES
// ============================================================================

const componentFiles = [
  'javascript/decision_engine.js',
  'javascript/drift_detection.js',
  'javascript/hypothesis_engine.js',
  'javascript/coherence_agent.js',
  'javascript/nam_system.js'
];

console.log('=� Reading component files...');

let allCode = '';
let totalLines = 0;

for (const file of componentFiles) {
  const filePath = path.join(__dirname, file);

  if (!fs.existsSync(filePath)) {
    console.error(`L Error: File not found: ${filePath}`);
    process.exit(1);
  }

  const code = fs.readFileSync(filePath, 'utf8');
  const lines = code.split('\n').length;

  console.log(`   ${file.padEnd(45)} ${lines.toLocaleString().padStart(6)} lines`);

  allCode += `\n// ============================================================================\n`;
  allCode += `// ${file.toUpperCase()}\n`;
  allCode += `// ============================================================================\n\n`;
  allCode += code;
  allCode += '\n\n';

  totalLines += lines;
}

console.log(`\n=� Total code: ${totalLines.toLocaleString()} lines\n`);

// ============================================================================
// ADD EXECUTION CODE
// ============================================================================

console.log('�  Adding execution code...');

const executionCode = `
// ============================================================================
// EXECUTION CODE - NAM COMPLETE CYCLE
// ============================================================================

// Parse input from n8n
const inputData = $input.item.json.body || $input.item.json;

const metrics = inputData.metrics || {
  cpu: Math.random() * 0.8 + 0.2,
  memory: Math.random() * 0.7 + 0.3,
  latency: Array.from({length: 10}, () => Math.random() * 100 + 80),
  error_rate: Math.random() * 0.05,
  request_rate: Math.random() * 200 + 100
};

const context = inputData.context || {
  hour: new Date().getHours(),
  day_of_week: new Date().getDay(),
  load: Math.random() * 0.6 + 0.3,
  timestamp: Date.now()
};

const config = inputData.config || {
  decision_engine: {
    n_actions: 10,
    n_features: 50,
    transition_threshold: 1000,
    autonomous_threshold: 0.70,
    review_threshold: 0.55
  },
  drift_detection: {
    consensus_threshold: 0.5,
    baseline_window: 10000
  },
  hypothesis_engine: {
    max_hypotheses: 100,
    min_probability: 0.3,
    evolution_rate: 0.1
  },
  coherence_agent: {
    severity_threshold: 0.7
  },
  nam_system: {
    evolution_frequency: 50,
    max_history_size: 1000
  }
};

// Get workflow static data for persistence
const staticData = $getWorkflowStaticData('global');

console.log('=� Initializing NAM components...');

// Initialize or load Decision Engine
let decisionEngine;
if (staticData.decisionEngine) {
  console.log('  � Loading Decision Engine from state...');
  decisionEngine = DecisionEngine.fromJSON(staticData.decisionEngine, config.decision_engine);
} else {
  console.log('  � Creating new Decision Engine...');
  decisionEngine = new DecisionEngine(config.decision_engine);
}

// Initialize or load Drift Detector
let driftDetector;
if (staticData.driftDetector) {
  console.log('  � Loading Drift Detector from state...');
  driftDetector = DriftDetector.fromJSON(staticData.driftDetector, config.drift_detection);
} else {
  console.log('  � Creating new Drift Detector...');
  driftDetector = new DriftDetector(config.drift_detection);
}

// Initialize or load Hypothesis Engine
let hypothesisEngine;
if (staticData.hypothesisEngine) {
  console.log('  � Loading Hypothesis Engine from state...');
  hypothesisEngine = HypothesisEngine.fromJSON(staticData.hypothesisEngine, config.hypothesis_engine);
} else {
  console.log('  � Creating new Hypothesis Engine...');
  hypothesisEngine = new HypothesisEngine(config.hypothesis_engine);
}

// Initialize or load Coherence Agent
let coherenceAgent;
if (staticData.coherenceAgent) {
  console.log('  � Loading Coherence Agent from state...');
  coherenceAgent = CoherenceAgent.fromJSON(staticData.coherenceAgent, config.coherence_agent);
} else {
  console.log('  � Creating new Coherence Agent...');
  coherenceAgent = new CoherenceAgent(config.coherence_agent);
}

// Initialize or load NAM System
let namSystem;
if (staticData.namSystem) {
  console.log('  � Loading NAM System from state...');
  namSystem = NAMSystem.fromJSON(staticData.namSystem, config.nam_system);
} else {
  console.log('  � Creating new NAM System...');
  namSystem = new NAMSystem(config.nam_system);
}

// Connect all components
console.log('= Connecting components...');
namSystem.setComponents({
  decisionEngine: decisionEngine,
  driftDetector: driftDetector,
  hypothesisEngine: hypothesisEngine,
  coherenceAgent: coherenceAgent
});

// Run complete NAM cycle
console.log('= Running complete NAM cycle...');
const startTime = Date.now();
const result = namSystem.runCompleteCycle(metrics, context);
const executionTime = Date.now() - startTime;

console.log(\` Cycle completed in \${executionTime}ms\`);

// Save all component states back to workflow static data
console.log('=� Saving state...');
staticData.decisionEngine = decisionEngine.toJSON();
staticData.driftDetector = driftDetector.toJSON();
staticData.hypothesisEngine = hypothesisEngine.toJSON();
staticData.coherenceAgent = coherenceAgent.toJSON();
staticData.namSystem = namSystem.toJSON();

// Get system statistics
const stats = namSystem.getSystemStatistics();

console.log(\`=� System Stats: Autonomy=\${(stats.decisions.autonomyRate * 100).toFixed(1)}%, Cycles=\${stats.system.totalCycles}\`);

// Return complete result
return {
  // Cycle result
  ...result.toJSON(),

  // Request metadata
  request_id: inputData.request_id || \`req_\${Date.now()}\`,
  execution_time_ms: executionTime,

  // System stats
  system_stats: {
    total_cycles: stats.system.totalCycles,
    autonomy_rate: stats.decisions.autonomyRate,
    avg_coherence: stats.globalMetrics.avgCoherenceScore
  },

  // Timestamp
  timestamp: Date.now(),

  // Version
  version: '2.0.0',
  platform: 'n8n-cloud-javascript'
};
`;

allCode += executionCode;

// ============================================================================
// ESCAPE CODE FOR JSON
// ============================================================================

console.log('Preparing code for JSON embedding...');

// Escape the code for JSON (escape backslashes and quotes)
const escapedCode = allCode
  .replace(/\\/g, '\\\\')  // Escape backslashes
  .replace(/"/g, '\\"')     // Escape double quotes
  .replace(/\n/g, '\\n')    // Escape newlines
  .replace(/\r/g, '\\r')    // Escape carriage returns
  .replace(/\t/g, '\\t');   // Escape tabs

// ============================================================================
// CREATE WORKFLOW JSON
// ============================================================================

console.log('=� Creating workflow JSON...');

const workflow = {
  "name": "NAM Complete Integrated System - All Code Embedded",
  "nodes": [
    {
      "parameters": {
        "path": "nam/complete/execute",
        "options": {
          "rawBody": true
        },
        "responseMode": "responseNode"
      },
      "id": "webhook_nam_complete",
      "name": "NAM Webhook - Complete System",
      "type": "n8n-nodes-base.webhook",
      "typeVersion": 1.1,
      "position": [250, 600],
      "webhookId": "nam-complete-integrated"
    },
    {
      "parameters": {
        "jsCode": escapedCode
      },
      "id": "nam_complete_execution",
      "name": "NAM Complete Execution (ALL CODE EMBEDDED)",
      "type": "n8n-nodes-base.code",
      "typeVersion": 2,
      "position": [500, 600],
      "notes": `This node contains ALL NAM system code (~${totalLines} lines):\n- DecisionEngine (Thompson Sampling + LinUCB)\n- DriftDetector (KS, Chi-Square, MMD, Wasserstein)\n- HypothesisEngine (Genetic Algorithm)\n- CoherenceAgent (CTL* Logic)\n- NAMSystem (Master Orchestrator)\n\nGenerated automatically by build_integrated_workflow.js`
    },
    {
      "parameters": {
        "conditions": {
          "options": {
            "caseSensitive": true,
            "leftValue": "",
            "typeValidation": "strict"
          },
          "conditions": [
            {
              "leftValue": "={{ $json.driftDetected }}",
              "rightValue": true,
              "operator": {
                "type": "boolean",
                "operation": "equals"
              }
            }
          ],
          "combinator": "and"
        }
      },
      "id": "check_drift",
      "name": "Drift Detected?",
      "type": "n8n-nodes-base.if",
      "typeVersion": 2,
      "position": [750, 600]
    },
    {
      "parameters": {
        "jsCode": "const result = $input.item.json;\\n\\nconst alert = {\\n  type: 'DRIFT_ALERT',\\n  severity: result.driftSeverity,\\n  cycle: result.cycleId,\\n  timestamp: result.timestamp,\\n  priority: result.driftSeverity === 'critical' ? 'P1' : result.driftSeverity === 'high' ? 'P2' : 'P3'\\n};\\n\\nconsole.log('� DRIFT DETECTED:', JSON.stringify(alert));\\n\\nreturn { ...result, drift_alert: alert };"
      },
      "id": "alert_drift",
      "name": "Alert: Drift Detected",
      "type": "n8n-nodes-base.code",
      "typeVersion": 2,
      "position": [1000, 500]
    },
    {
      "parameters": {
        "conditions": {
          "options": {
            "caseSensitive": true,
            "leftValue": "",
            "typeValidation": "strict"
          },
          "conditions": [
            {
              "leftValue": "={{ $json.autonomous }}",
              "rightValue": true,
              "operator": {
                "type": "boolean",
                "operation": "equals"
              }
            }
          ],
          "combinator": "and"
        }
      },
      "id": "check_autonomous",
      "name": "Autonomous Decision?",
      "type": "n8n-nodes-base.if",
      "typeVersion": 2,
      "position": [750, 800]
    },
    {
      "parameters": {
        "jsCode": "const result = $input.item.json;\\n\\nconst execution = {\\n  type: 'AUTONOMOUS_ACTION',\\n  action: result.decision.action,\\n  confidence: result.confidence,\\n  outcome: result.outcome,\\n  timestamp: Date.now()\\n};\\n\\nconsole.log(' AUTONOMOUS ACTION:', JSON.stringify(execution));\\n\\nreturn { ...result, action_execution: execution };"
      },
      "id": "execute_autonomous",
      "name": "Execute Autonomous Action",
      "type": "n8n-nodes-base.code",
      "typeVersion": 2,
      "position": [1000, 700]
    },
    {
      "parameters": {
        "jsCode": "const result = $input.item.json;\\n\\nconst review = {\\n  type: 'HUMAN_REVIEW_REQUIRED',\\n  confidence: result.confidence,\\n  decision: result.decision.action,\\n  justification: result.decision.justification,\\n  priority: result.confidence < 0.4 ? 'HIGH' : 'MEDIUM',\\n  timestamp: Date.now()\\n};\\n\\nconsole.log('=d REVIEW REQUIRED:', JSON.stringify(review));\\n\\nreturn { ...result, review_request: review };"
      },
      "id": "request_review",
      "name": "Request Human Review",
      "type": "n8n-nodes-base.code",
      "typeVersion": 2,
      "position": [1000, 900]
    },
    {
      "parameters": {},
      "id": "merge_all",
      "name": "Merge All Paths",
      "type": "n8n-nodes-base.merge",
      "typeVersion": 2.1,
      "position": [1250, 700]
    },
    {
      "parameters": {
        "jsCode": "const result = $input.item.json;\\n\\nconst metrics = {\\n  cycle_id: result.cycleId,\\n  timestamp: result.timestamp,\\n  performance: {\\n    duration_ms: result.durationMs,\\n    execution_time_ms: result.execution_time_ms\\n  },\\n  decisions: {\\n    confidence: result.confidence,\\n    autonomous: result.autonomous\\n  },\\n  quality: {\\n    coherence_score: result.coherenceScore,\\n    drift_detected: result.driftDetected,\\n    violations: result.violations\\n  },\\n  learning: {\\n    hypotheses: result.hypothesesGenerated,\\n    evolved: result.generationEvolved\\n  },\\n  outcome: {\\n    success: result.success,\\n    improvement: result.outcome.improvement || 0\\n  },\\n  system: result.system_stats\\n};\\n\\nconsole.log('=� METRICS COLLECTED:', JSON.stringify(metrics));\\n\\nreturn { ...result, collected_metrics: metrics };"
      },
      "id": "collect_metrics",
      "name": "Collect System Metrics",
      "type": "n8n-nodes-base.code",
      "typeVersion": 2,
      "position": [1500, 700]
    },
    {
      "parameters": {
        "respondWith": "json",
        "responseBody": "={{ $json }}"
      },
      "id": "respond_webhook",
      "name": "Respond to Webhook",
      "type": "n8n-nodes-base.respondToWebhook",
      "typeVersion": 1,
      "position": [1750, 700]
    },
    {
      "parameters": {
        "jsCode": "return $input.item.json;"
      },
      "id": "no_drift",
      "name": "No Drift",
      "type": "n8n-nodes-base.code",
      "typeVersion": 2,
      "position": [1000, 600]
    }
  ],
  "connections": {
    "webhook_nam_complete": {
      "main": [[{"node": "nam_complete_execution", "type": "main", "index": 0}]]
    },
    "nam_complete_execution": {
      "main": [[
        {"node": "check_drift", "type": "main", "index": 0},
        {"node": "check_autonomous", "type": "main", "index": 0}
      ]]
    },
    "check_drift": {
      "main": [
        [{"node": "alert_drift", "type": "main", "index": 0}],
        [{"node": "no_drift", "type": "main", "index": 0}]
      ]
    },
    "check_autonomous": {
      "main": [
        [{"node": "execute_autonomous", "type": "main", "index": 0}],
        [{"node": "request_review", "type": "main", "index": 0}]
      ]
    },
    "alert_drift": {
      "main": [[{"node": "merge_all", "type": "main", "index": 0}]]
    },
    "no_drift": {
      "main": [[{"node": "merge_all", "type": "main", "index": 0}]]
    },
    "execute_autonomous": {
      "main": [[{"node": "merge_all", "type": "main", "index": 1}]]
    },
    "request_review": {
      "main": [[{"node": "merge_all", "type": "main", "index": 1}]]
    },
    "merge_all": {
      "main": [[{"node": "collect_metrics", "type": "main", "index": 0}]]
    },
    "collect_metrics": {
      "main": [[{"node": "respond_webhook", "type": "main", "index": 0}]]
    }
  },
  "pinData": {},
  "settings": {
    "executionOrder": "v1"
  },
  "staticData": null,
  "tags": ["NAM", "Complete", "Integrated", "Production", "JavaScript"],
  "triggerCount": 0,
  "updatedAt": new Date().toISOString(),
  "versionId": "2.0.0",
  "meta": {
    "templateCreatedBy": "NAM Build Script",
    "description": `Complete NAM system with all ${totalLines} lines of JavaScript embedded`,
    "components": [
      "DecisionEngine (Thompson Sampling + LinUCB)",
      "DriftDetector (KS, Chi-Square, MMD, Wasserstein)",
      "HypothesisEngine (Genetic Algorithm)",
      "CoherenceAgent (CTL* Logic)",
      "NAMSystem (Master Orchestrator)"
    ],
    "features": [
      "Zero external dependencies",
      "n8n Cloud optimized",
      "Complete state persistence",
      "Auto-scaling learning",
      "Multi-method drift detection",
      "Evolutionary hypotheses",
      "Temporal consistency checks"
    ]
  }
};

// ============================================================================
// WRITE OUTPUT FILE
// ============================================================================

const outputPath = path.join(__dirname, 'NAM_COMPLETE_INTEGRATED_SYSTEM.json');

console.log(`\n=� Writing output file: ${outputPath}`);

fs.writeFileSync(outputPath, JSON.stringify(workflow, null, 2));

const fileSize = fs.statSync(outputPath).size;
const fileSizeMB = (fileSize / 1024 / 1024).toFixed(2);

console.log(`\n Build complete!`);
console.log(`\n=� Output:`);
console.log(`   File: ${outputPath}`);
console.log(`   Size: ${fileSizeMB} MB`);
console.log(`   Code: ${totalLines.toLocaleString()} lines`);
console.log(`   Nodes: ${workflow.nodes.length}`);
console.log(`\n=� Ready to import into n8n!`);
console.log(`\n=� To use:`);
console.log(`   1. Open n8n`);
console.log(`   2. Go to Workflows > Import from File`);
console.log(`   3. Select: ${path.basename(outputPath)}`);
console.log(`   4. Activate the workflow`);
console.log(`   5. Test with: POST /webhook/nam/complete/execute`);
console.log(`\n`);

process.exit(0);
