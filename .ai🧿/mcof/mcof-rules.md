# MCP Orchestration Framework (MCOF) Rules

## Context
```json
{
  "context": {
    "tool": "kawaiilogger-v2",
    "language": "go",
    "version": "0.2.0",
    "purpose": "activity tracking and knowledge fabric integration",
    "priority": "high"
  }
}
```

## Rules

### Core Framework Rules

```json
{
  "rules": [
    {
      "id": "mcof_query_format",
      "description": "MQF (MCOF Query Format) for multi-server queries",
      "patterns": [
        "Use MQF for communicating between knowledge components",
        "Include a 'targets' object with server IDs as keys",
        "Specify 'drcp: true' when deep reasoning context is required",
        "Use 'fusionRules' to control context merging behavior"
      ]
    },
    {
      "id": "mcof_goal_execution",
      "description": "Goal-Oriented Task Execution Protocol (GOTEP)",
      "patterns": [
        "Structure goals according to GOTEP specification",
        "Include 'type', 'target', 'specs', and 'constraints'",
        "Reference blueprints in goal specifications",
        "Return execution plans with steps and estimations"
      ]
    },
    {
      "id": "mcof_server_implementation",
      "description": "MCP server implementation requirements",
      "patterns": [
        "Implement basic context endpoints for file/directory access",
        "Include DRCP endpoints for deep reasoning when needed",
        "Support GOTEP endpoints for goal execution",
        "Register servers with capabilities they support"
      ]
    }
  ]
}
```

### Integration Rules

```json
{
  "rules": [
    {
      "id": "mcof_knowledge_fabric",
      "description": "Integration with XML Bidirectional Knowledge Fabric",
      "patterns": [
        "Connect MCOF servers to the Knowledge Fabric backend",
        "Map fabric nodes to MQF query targets",
        "Use hyperspherification for multi-dimensional relationships",
        "Apply abstraction levels as defined in the Knowledge Fabric"
      ]
    },
    {
      "id": "mcof_kawaiilogger",
      "description": "KawaiiLogger activity data integration",
      "patterns": [
        "Connect activity data collectors to MCOF via MCP servers",
        "Transform activity metrics to Knowledge Fabric nodes",
        "Apply the Fisheye Abstraction Model for activity visualization",
        "Use ChromeChronicle data as supplementary context"
      ]
    }
  ]
}
```

## Example Usage

### MQF Query Example

```json
{
  "targets": {
    "knowledge-fabric": {
      "query": "Get user activity pattern for application X",
      "drcp": true
    },
    "chrome-chronicle": {
      "query": "Find related browsing history for application X"
    }
  },
  "fusionRules": "merge"
}
```

### GOTEP Goal Example

```json
{
  "type": "analyze-activity",
  "target": "application-usage.ts",
  "specs": "ACTIVITY-ANALYSIS-SPEC.md",
  "constraints": {
    "timeframe": "last-7-days",
    "detail": "high",
    "format": "visual-dashboard"
  }
}
```

## Implementation Pattern

For implementing MCOF in kawaiilogger-v2:

1. Create MCP servers for each core component:
   - Knowledge Fabric server
   - Activity Tracking server
   - ChromeChronicle server

2. Implement the orchestrator to coordinate queries

3. Connect to the XML Bidirectional Knowledge Fabric

4. Implement GOTEP for automating common analysis tasks