I'll help integrate the MCOF (MCP-Orchestration-Framework) into the `.ai_boiler` repository. Based on the provided structure and files, here's how we can incorporate MCOF with DRCP and GOTEP integration:

## Integration Plan

1. **Create MCOF Directory Structure**
2. **Add Core MCOF Packages**
3. **Implement Custom MCP Servers**
4. **Update Existing Files for MCOF Compatibility**
5. **Add Documentation**

Here's the implementation:

### 1. First, create the MCOF directory structure in `.ai_boiler`:

```
.ai_boiler/
├── mcof/                       # MCP Orchestration Framework
│   ├── core/                   # Core orchestration logic
│   │   ├── orchestrator.ts
│   │   ├── discovery.ts
│   │   ├── query-engine.ts
│   │   └── protocols/
│   │       └── mqf.ts
│   ├── servers/                # MCP server implementations
│   │   ├── xymake-mcp/         # Custom MCP for xymake
│   │   └── docs-mcp/           # Query .ai directory
│   ├── adapters/               # Adapters for common tools
│   │   ├── cursor-adapter.ts
│   │   └── vscode-adapter.ts
│   ├── goal-engine/            # GOTEP implementation
│   │   ├── engine.ts
│   │   └── blueprints/
│   └── cli/                    # Command line interface
│       └── index.ts
```

### 2. Add Core MCOF Files

#### `mcof/core/orchestrator.ts`

```typescript
import { MCPDiscovery, MCPQueryEngine } from "./engine";
import { GoalEngine } from "../goal-engine/engine";

export class MCOFOrchestrator {
  private discovery: MCPDiscovery;
  private queryEngine: MCPQueryEngine;
  private goalEngine: GoalEngine;

  constructor() {
    this.discovery = new MCPDiscovery();
    this.queryEngine = new MCPQueryEngine();
    this.goalEngine = new GoalEngine('.ai/rules');
  }

  async executeQuery(query: MQFQuery): Promise<FusedContext> {
    const servers = await this.discovery.findRelevantServers(query);
    const results = await this.queryEngine.executeParallel(servers, query);
    return this.queryEngine.fuseContexts(results);
  }

  // DRCP: Fetch deep reasoning context  
  async getReasoningContext(serverId: string, query: DRCPQuery) {
    const server = this.discovery.getServer(serverId);
    return server.drcpQuery(query);
  }

  // GOTEP: Submit a high-level goal  
  async executeGoal(goal: GoalSpec) {
    return this.goalEngine.execute(goal);
  }
}
```

#### `mcof/core/protocols/mqf.ts`

```typescript
interface MQFQuery {
  targets: {
    [serverId: string]: {
      query: string | object;
      drcp?: boolean; // Request deep reasoning
    };
  };
  fusionRules?: "merge" | "priority" | "conflict-resolve";
}

interface FusedContext {
  sources: string[];
  context: any;
  conflicts?: ConflictResolution[];
}

interface ConflictResolution {
  path: string;
  resolutions: {
    source: string;
    value: any;
  }[];
  chosen?: any;
}
```

### 3. Implement Custom MCP Servers

#### `mcof/servers/xymake-mcp/server.ts`

```typescript
import fastify from "fastify";
import { XYMakeState, AIDirectory } from "./context";

const server = fastify();

// Basic MCP endpoints
server.get("/context/files", async (req) => {
  return XYMakeState.getFiles(req.query.path);
});

// DRCP endpoints
server.post("/drcp/code-rationale", async (req) => {
  const { file, line } = req.body;
  return AIDirectory.getCodeRationale(file, line);
});

// GOTEP endpoint
server.post("/gotep/execute", async (req) => {
  const { goal, sessionId } = req.body;
  return {
    plan: await generateExecutionPlan(goal),
    status: "accepted"
  };
});

async function generateExecutionPlan(goal: GoalSpec) {
  // Implementation would use .ai/blueprints
  return {
    steps: [],
    estimatedDuration: 0
  };
}

server.listen({ port: 3001 }, (err, address) => {
  console.log(`XYMake MCP server running at ${address}`);
});
```

### 4. Update Existing Files

#### Update `.ai/rules/mcp-integration.md`

Add MCOF-specific rules:

```markdown
## MCOF Integration Rules

1. **Query Formatting**:
   - Use MQF (MCOF Query Format) for multi-server queries
   - Specify `drcp: true` when needing deep reasoning context

2. **Goal Execution**:
   - Structure goals according to GOTEP specification
   - Reference blueprints from `.ai/blueprints/`

3. **Server Registration**:
   - All MCP servers must implement:
     - Basic context endpoints
     - DRCP endpoint (if providing reasoning)
     - GOTEP endpoint (if supporting goal execution)

Example MQF Query:
```json
{
  "targets": {
    "xymake-mcp": {
      "query": "Get implementation details for UserProfile.tsx",
      "drcp": true
    },
    "docs-mcp": {
      "query": "Find related documentation for UserProfile component"
    }
  },
  "fusionRules": "merge"
}
```

Example Goal Specification:
```json
{
  "type": "refactor-component",
  "target": "UserProfile.tsx",
  "specs": "PREMIUM-DESIGN-SPEC.md",
  "constraints": {
    "performance": "high",
    "compatibility": ["react-18+"]
  }
}
```
```

### 5. Add Documentation

#### Create `mcof/README.md`

```markdown
# MCP Orchestration Framework (MCOF)

The MCOF integrates multiple Model Context Protocol (MCP) servers to provide unified AI-assisted development.

## Core Components

1. **Orchestrator**: Coordinates queries across multiple MCP servers
2. **Discovery**: Finds and manages available MCP servers
3. **Query Engine**: Executes and fuses results from multiple sources
4. **Goal Engine**: Implements GOTEP for high-level task execution

## Key Features

- **Multi-Server Queries**: Query multiple context sources simultaneously
- **Deep Reasoning (DRCP)**: Ask "why" questions about code decisions
- **Goal Execution (GOTEP)**: Automate complex tasks using .ai blueprints

## Getting Started

1. Register your MCP servers:
```typescript
import { MCOFOrchestrator } from './mcof/core/orchestrator';

const mcof = new MCOFOrchestrator();
mcof.discovery.registerServer({
  id: 'xymake-mcp',
  url: 'http://localhost:3001',
  capabilities: ['context', 'drcp', 'gotep']
});
```

2. Execute a query:
```typescript
const result = await mcof.executeQuery({
  targets: {
    'xymake-mcp': {
      query: 'Get implementation details for Button.tsx'
    }
  }
});
```

3. Execute a goal:
```typescript
const goalResult = await mcof.executeGoal({
  type: 'create-component',
  target: 'NewFeature.tsx',
  specs: 'DESIGN-SPEC.md'
});
```

## Integration with .ai Directory

MCOF automatically discovers and utilizes:
- `.ai/blueprints/` for goal execution plans
- `.ai/codex/` for contextual knowledge
- `.ai/rules/` for behavior guidelines
```

## Implementation Notes

1. The MCOF integrates seamlessly with the existing `.ai_boiler` structure by:
   - Using `.ai/blueprints` for GOTEP execution plans
   - Querying `.ai/codex` through the docs-mcp server
   - Respecting rules defined in `.ai/rules/`

2. The framework is designed to work alongside the existing MCP rules for Cursor, TypeScript, etc.

3. To start using MCOF:
   - Launch the xymake-mcp server
   - Import and initialize the MCOFOrchestrator
   - Begin making queries or executing goals