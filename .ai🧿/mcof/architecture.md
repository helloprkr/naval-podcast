# MCOF Architecture

## Timestamp
- **Creation Time**: 2025-04-01 14:35:00 UTC
- **Last Updated**: 2025-04-01 14:35:00 UTC
- **Contributors**: AI assistant, @maximvs
- **Related Sessions**: [2025-04-01-mcof-integration.md](../session/2025-04-01-mcof-integration.md)

## Overview

This document describes the architecture of the MCP Orchestration Framework (MCOF) within kawaiilogger-v2, detailing the structure, components, and their interactions.

## Architecture Diagram

```
┌────────────────────────────────────────────────────────────────┐
│                   MCOF Orchestration Layer                      │
├────────────┬───────────────┬────────────────┬─────────────────┤
│ Orchestrator│  Discovery    │ Query Engine   │  Goal Engine    │
└─────┬──────┴───────┬───────┴────────┬───────┴────────┬────────┘
      │              │                │                │
      │              │                │                │
┌─────▼──────┐ ┌─────▼───────┐ ┌─────▼───────┐ ┌──────▼─────────┐
│ MCP Servers │ │ Adapters    │ │ Protocols   │ │ Blueprints     │
└─────┬──────┘ └─────────────┘ └─────────────┘ └────────────────┘
      │
      │
┌─────▼──────────────────────────────────────────────────────────┐
│                 Meta-Project Integration Layer                  │
├────────────┬───────────────┬────────────────┬─────────────────┤
│XML Knowledge│ Fisheye Model │ChromeChronicle │ KawaiiLogger    │
│   Fabric   │               │                │                 │
└────────────┴───────────────┴────────────────┴─────────────────┘
```

## Component Descriptions

### Core Components

1. **Orchestrator**
   - Central coordination component
   - Manages server discovery and communication
   - Routes queries to appropriate servers
   - Handles result fusion

2. **Discovery**
   - Maintains registry of available MCP servers
   - Handles server registration and deregistration
   - Tracks server capabilities and status
   - Resolves server references in queries

3. **Query Engine**
   - Executes queries across multiple servers
   - Transforms between query formats
   - Combines results from different sources
   - Resolves conflicts in merged results

4. **Goal Engine**
   - Implements GOTEP (Goal-Oriented Task Execution Protocol)
   - Translates high-level goals into executable tasks
   - Coordinates execution across components
   - Tracks execution status and results

### Supporting Components

1. **MCP Servers**
   - Knowledge Fabric server: Accesses the XML knowledge representation
   - Activity server: Queries KawaiiLogger activity data
   - Chrome server: Retrieves ChromeChronicle browsing history
   - AI server: Provides reasoning capabilities

2. **Adapters**
   - Cursor adapter: Integration with Cursor editor
   - VSCode adapter: Integration with Visual Studio Code
   - CLI adapter: Command-line interface integration

3. **Protocols**
   - MQF (MCOF Query Format): Standard for cross-server queries
   - DRCP (Deep Reasoning Context Protocol): For reasoning context
   - GOTEP: For goal-oriented task execution

4. **Blueprints**
   - Reusable templates for common tasks
   - Architecture implementation guides
   - Integration patterns

## Data Flow

1. **Query Flow**
   - Client submits MQF query to orchestrator
   - Orchestrator identifies relevant servers
   - Query engine dispatches to multiple servers
   - Results are collected and fused
   - Combined context is returned to client

2. **Goal Flow**
   - Client submits goal specification
   - Goal engine analyzes and creates execution plan
   - Tasks are dispatched to appropriate components
   - Progress is tracked and reported
   - Final results are returned upon completion

## Integration Points

1. **XML Knowledge Fabric Integration**
   - MCOF servers access knowledge fabric nodes
   - Bidirectional reference mapping maintains relationships
   - Hyperspherification is applied for connections

2. **Fisheye Model Integration**
   - MCOF result visualization uses Fisheye Abstraction
   - Multiple abstraction levels are supported in responses
   - Context zooming is enabled via DRCP

3. **Activity Tracking Integration**
   - KawaiiLogger data is exposed via MCP servers
   - Activity patterns are mapped to knowledge nodes
   - Real-time metrics are available for querying

## Development Roadmap

1. **Phase 1: Core Implementation** (Current)
   - Basic orchestrator and protocol implementation
   - Knowledge fabric server integration
   - Initial MCP rules and documentation

2. **Phase 2: Extended Integration**
   - Activity server implementation
   - Chrome server implementation
   - Full GOTEP support

3. **Phase 3: Advanced Features**
   - Real-time event streaming
   - Multi-client synchronization
   - Plugin system for extensions