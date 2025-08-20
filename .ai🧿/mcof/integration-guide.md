# MCOF Integration Guide

## Timestamp
- **Creation Time**: 2025-04-01 14:40:00 UTC
- **Last Updated**: 2025-04-01 14:40:00 UTC
- **Contributors**: AI assistant, @maximvs
- **Related Sessions**: [2025-04-01-mcof-integration.md](../session/2025-04-01-mcof-integration.md)

## Overview

This guide provides step-by-step instructions for integrating the MCP Orchestration Framework (MCOF) with kawaiilogger-v2 and other meta-project components.

## Prerequisites

Before beginning integration, ensure you have:

1. Go 1.18+ installed
2. Basic understanding of the XML Bidirectional Knowledge Fabric
3. kawaiilogger-v2 project set up locally
4. Access to ChromeChronicle components (if applicable)

## Step 1: Set Up MCOF Core Components

Start by implementing the core MCOF components:

```go
// mcof/orchestrator.go
package mcof

import (
    "github.com/kawaiilogger/knowledgefabric"
)

// MCOFOrchestrator coordinates communication between MCP servers
type MCOFOrchestrator struct {
    discovery *MCPDiscovery
    queryEngine *MCPQueryEngine
    goalEngine *GoalEngine
}

// NewMCOFOrchestrator creates a new orchestrator instance
func NewMCOFOrchestrator() *MCOFOrchestrator {
    return &MCOFOrchestrator{
        discovery: NewMCPDiscovery(),
        queryEngine: NewMCPQueryEngine(),
        goalEngine: NewGoalEngine(),
    }
}

// ExecuteQuery sends a query to multiple MCP servers and fuses results
func (o *MCOFOrchestrator) ExecuteQuery(query MQFQuery) (*FusedContext, error) {
    // Implementation details...
}

// GetReasoningContext retrieves deep reasoning context
func (o *MCOFOrchestrator) GetReasoningContext(serverID string, query DRCPQuery) (*ReasoningContext, error) {
    // Implementation details...
}

// ExecuteGoal executes a high-level goal using GOTEP
func (o *MCOFOrchestrator) ExecuteGoal(goal GoalSpec) (*ExecutionResult, error) {
    // Implementation details...
}
```

## Step 2: Implement MCP Server for Knowledge Fabric

Next, create an MCP server for the XML Knowledge Fabric:

```go
// mcof/servers/knowledge_fabric_server.go
package servers

import (
    "github.com/kawaiilogger/knowledgefabric"
    "github.com/kawaiilogger/mcof"
)

// KnowledgeFabricServer provides MCP access to the XML Knowledge Fabric
type KnowledgeFabricServer struct {
    fabric *knowledgefabric.Fabric
    capabilities []string
}

// NewKnowledgeFabricServer creates a new server instance
func NewKnowledgeFabricServer(fabric *knowledgefabric.Fabric) *KnowledgeFabricServer {
    return &KnowledgeFabricServer{
        fabric: fabric,
        capabilities: []string{"context", "drcp", "gotep"},
    }
}

// HandleContextQuery processes a basic context query
func (s *KnowledgeFabricServer) HandleContextQuery(query string) (interface{}, error) {
    // Implementation details...
}

// HandleDRCPQuery processes a deep reasoning query
func (s *KnowledgeFabricServer) HandleDRCPQuery(query mcof.DRCPQuery) (*mcof.ReasoningContext, error) {
    // Implementation details...
}

// HandleGOTEPGoal processes a GOTEP goal
func (s *KnowledgeFabricServer) HandleGOTEPGoal(goal mcof.GoalSpec) (*mcof.ExecutionPlan, error) {
    // Implementation details...
}
```

## Step 3: Implement Activity Data Server

Create an MCP server for KawaiiLogger activity data:

```go
// mcof/servers/activity_server.go
package servers

import (
    "github.com/kawaiilogger/activity"
    "github.com/kawaiilogger/mcof"
)

// ActivityServer provides MCP access to KawaiiLogger activity data
type ActivityServer struct {
    activityStore *activity.Store
    capabilities []string
}

// NewActivityServer creates a new server instance
func NewActivityServer(store *activity.Store) *ActivityServer {
    return &ActivityServer{
        activityStore: store,
        capabilities: []string{"context", "drcp"},
    }
}

// HandleContextQuery processes a basic context query
func (s *ActivityServer) HandleContextQuery(query string) (interface{}, error) {
    // Implementation details...
}

// HandleDRCPQuery processes a deep reasoning query
func (s *ActivityServer) HandleDRCPQuery(query mcof.DRCPQuery) (*mcof.ReasoningContext, error) {
    // Implementation details...
}
```

## Step 4: Register Servers with Orchestrator

Register the implemented servers with the MCOF orchestrator:

```go
// main.go or setup.go
import (
    "github.com/kawaiilogger/knowledgefabric"
    "github.com/kawaiilogger/activity"
    "github.com/kawaiilogger/mcof"
    "github.com/kawaiilogger/mcof/servers"
)

func setupMCOF(fabric *knowledgefabric.Fabric, activityStore *activity.Store) *mcof.MCOFOrchestrator {
    orchestrator := mcof.NewMCOFOrchestrator()
    
    // Create and register Knowledge Fabric server
    kfServer := servers.NewKnowledgeFabricServer(fabric)
    orchestrator.Discovery().RegisterServer("knowledge-fabric", kfServer)
    
    // Create and register Activity server
    activityServer := servers.NewActivityServer(activityStore)
    orchestrator.Discovery().RegisterServer("activity", activityServer)
    
    // Optionally register other servers
    
    return orchestrator
}
```

## Step 5: Create CLI for MCOF Interaction

Implement a CLI for interacting with the MCOF:

```go
// cmd/mcof/main.go
package main

import (
    "flag"
    "fmt"
    "os"
    
    "github.com/kawaiilogger/mcof"
    "github.com/kawaiilogger/mcof/cli"
)

func main() {
    // Parse command-line flags
    queryCmd := flag.NewFlagSet("query", flag.ExitOnError)
    queryServer := queryCmd.String("server", "all", "Server ID to query")
    queryText := queryCmd.String("q", "", "Query text")
    
    goalCmd := flag.NewFlagSet("goal", flag.ExitOnError)
    goalType := goalCmd.String("type", "", "Goal type")
    goalTarget := goalCmd.String("target", "", "Goal target")
    
    // Initialize MCOF
    orchestrator := cli.InitializeMCOF()
    
    // Handle commands
    if len(os.Args) < 2 {
        fmt.Println("Expected 'query' or 'goal' subcommand")
        os.Exit(1)
    }
    
    switch os.Args[1] {
    case "query":
        queryCmd.Parse(os.Args[2:])
        cli.HandleQuery(orchestrator, *queryServer, *queryText)
    case "goal":
        goalCmd.Parse(os.Args[2:])
        cli.HandleGoal(orchestrator, *goalType, *goalTarget)
    default:
        fmt.Println("Expected 'query' or 'goal' subcommand")
        os.Exit(1)
    }
}
```

## Step 6: Integrate with UI Components

If applicable, integrate MCOF with UI components using the Fisheye Abstraction Model:

```go
// ui/mcof_panel.go
package ui

import (
    "github.com/kawaiilogger/mcof"
    "github.com/kawaiilogger/ui/fisheye"
)

// MCOFPanel provides a UI for interacting with MCOF
type MCOFPanel struct {
    orchestrator *mcof.MCOFOrchestrator
    fisheyeView *fisheye.View
}

// NewMCOFPanel creates a new UI panel
func NewMCOFPanel(orchestrator *mcof.MCOFOrchestrator) *MCOFPanel {
    return &MCOFPanel{
        orchestrator: orchestrator,
        fisheyeView: fisheye.NewView(),
    }
}

// ExecuteQuery sends a query and displays results
func (p *MCOFPanel) ExecuteQuery(query string) {
    // Implementation details...
    
    // Format the result using Fisheye Model
    result, err := p.orchestrator.ExecuteQuery(mqfQuery)
    if err != nil {
        // Handle error
        return
    }
    
    // Apply Fisheye visualization
    p.fisheyeView.RenderResult(result)
}
```

## Step 7: Create Blueprint for Common Tasks

Create blueprints for common tasks that use MCOF:

```markdown
# Activity Analysis Blueprint

This blueprint provides steps for analyzing user activity patterns:

1. Collect activity data using KawaiiLogger
2. Query data through MCOF using:
   ```go
   query := mcof.MQFQuery{
       Targets: map[string]mcof.TargetQuery{
           "activity": {
               Query: "Get activity patterns for last 7 days",
               DRCP: true,
           },
       },
   }
   ```
3. Apply the Fisheye Model to visualize results at different abstraction levels
4. Connect findings to the Knowledge Fabric for future reference
```

## Step 8: Document Integration

Finally, document the integration in the project status:

```markdown
# MCOF Integration Status

- Core components implemented
- Knowledge Fabric server integrated
- Activity server integrated
- CLI implemented
- Blueprints created for common tasks
- UI integration complete
- Documentation updated

## Next Steps

1. Integrate ChromeChronicle server
2. Implement advanced GOTEP features
3. Create additional blueprints
```

## Testing MCOF Integration

To test your MCOF integration:

1. **Basic Query Test**
   ```bash
   go run cmd/mcof/main.go query -server=knowledge-fabric -q="Get recent user activities"
   ```

2. **Multi-Server Query Test**
   ```bash
   go run cmd/mcof/main.go query -server=all -q="Analyze productivity patterns"
   ```

3. **Goal Execution Test**
   ```bash
   go run cmd/mcof/main.go goal -type=analyze-activity -target=productivity
   ```

## Troubleshooting

- **Server Connection Issues**: Ensure all server dependencies are initialized
- **Query Format Errors**: Verify MQF queries follow the correct format
- **Integration Errors**: Check logs for detailed error messages

## Conclusion

By following this guide, you've integrated MCOF with kawaiilogger-v2, enabling powerful cross-component communication and unified knowledge access. This integration forms a critical part of the meta-project architecture, connecting the XML Knowledge Fabric, activity tracking, and user interface components into a cohesive system.