# Orbit

**LLM-powered Graph Intelligence for Legacy System Migration and Decommission**

Orbit is an intelligent system that connects Large Language Models (LLMs) with graph databases to manage metadata from legacy enterprise tools like MicroStrategy, Power BI, and Tableau. It provides automated knowledge graph enrichment and natural language querying capabilities to support decommission and migration work with clear status tracking, impact analysis, and lineage tracing.

---

## Table of Contents

- [Overview](#overview)
- [Core Concepts](#core-concepts)
- [Architecture](#architecture)
  - [Design Principles](#design-principles)
  - [Directory Structure](#directory-structure)
- [Configuration System](#configuration-system)
  - [1. Core Configuration](#1-core-configuration)
  - [2. Modernisation Programs Configuration](#2-modernisation-programs-configuration)
  - [3. Graph Configuration](#3-graph-configuration-per-modernisation-program)
  - [4. Tools Configuration](#4-tools-configuration-per-modernisation-program)
- [Modernisation Program Modules](#modernisation-program-modules)
  - [Module Structure](#module-structure)
  - [Component Details](#component-details)
- [LLM-Driven Loops](#llm-driven-loops)
  - [process() Loop](#process-loop)
  - [Chat Interface](#chat-interface)
- [Tool System and ReAct Pattern](#tool-system-and-react-pattern)
  - [Tool Registry](#tool-registry)
  - [Tool Interface](#tool-interface)
  - [Dynamic Tool Loading](#dynamic-tool-loading)
- [Runtime Behavior](#runtime-behavior)
- [Use Cases](#use-cases)
- [Getting Started](#getting-started)
- [Development Roadmap](#development-roadmap)

---

## Overview

Orbit addresses the challenges of managing complex enterprise systems during migration and decommission projects by:

1. **Automatically ingesting and enriching metadata** from various enterprise tools into a structured graph database
2. **Enabling natural language queries** against this knowledge graph using LLM-powered reasoning
3. **Providing clear lineage tracking** to understand dependencies and impacts
4. **Supporting multiple modernisation programs** through a modular, pluggable architecture

The system maintains long-term memory of your enterprise architecture in a graph database, allowing you to ask questions like:
- "What reports depend on this database table?"
- "Which dashboards will be affected if we decommission this data source?"
- "Show me the complete lineage from source modernisation program to end-user reports"

---

## Core Concepts

### Natural Language Querying

Orbit provides natural language querying through interactive chat sessions:

- **`chat`** - Interactive question-answering
  - Accepts natural language questions
  - Uses chain-of-thought reasoning
  - Queries the graph for answers
  - Returns detailed, contextual responses

The system automatically discovers the graph schema (ontology) from your existing Neo4j database, eliminating the need for manual schema definition.

### Program-Agnostic Core

Orbit's core is completely agnostic to specific modernisation programs:
- **orbit-core** has zero knowledge of MicroStrategy, Power BI, Tableau, etc.
- All program-specific logic lives in isolated modules
- Each modernisation program defines its own ontology, tools, and processing rules
- New modernisation programs can be added without modifying core code

---

## Architecture

### Design Principles

1. **Separation of Concerns**: Core functionality is separate from program-specific implementations
2. **Plugin Architecture**: Modernisation programs are loaded dynamically based on configuration
3. **Configuration-Driven**: Behavior is controlled through YAML configuration files
4. **Modular Tools**: Each modernisation program provides its own set of tools for the LLM agent
5. **Multi-Tenancy Ready**: Each modernisation program can have its own graph database instance

### Directory Structure

```
orbit/
├── app/
│   ├── api/              # API endpoints and HTTP handlers
│   └── worker/           # Background job workers
│
├── core/
│   ├── llm/              # LLM integration and orchestration
│   ├── graph/            # Core graph database abstractions
│   ├── tools/            # Generic tool interfaces, loader, registries
│   └── config/           # Core configuration management (no program-specific data)
│
├── modernisation_programs/              # System-specific modules
│   ├── microstrategy/
│   │   ├── config.yml        # Combined config: graph connection + tool definitions
│   │   ├── prompt.md         # System-specific prompt instructions
│   │   ├── tools/
│   │   │   ├── graph_retrieval.py    # Graph query operations
│   │   │   ├── lineage.py            # Lineage exploration
│   │   │   └── usage_stats.py        # Usage analytics
│   │
│   ├── powerbi/
│   │   └── ... (same structure as microstrategy)
│   │
│   └── tableau/
│       └── ... (same structure as microstrategy)
│
├── config/
│   ├── orbit.yml         # Global configuration (LLM, logging, features)
│   └── config.yml        # Main config (includes modernisation programs registry)
│
└── prompts/
    └── global/
        └── process.md    # Base processing instructions (all modernisation programs)
```

---

## Configuration System

Orbit uses a hierarchical configuration system:

### 1. Core Configuration

**Purpose**: Global application settings and modernisation programs registry

**Contents**:
- LLM provider and model configuration
- Default timeouts and retry policies
- Logging and tracing configuration
- Feature flags

**Example**:

```yaml
llm:
  provider: "openai"
  model: "gpt-5.1"
  temperature: 0.7
  max_tokens: 4096
  timeout: 30
  retries: 3

logging:
  level: "INFO"
  format: "json"

# Modernisation Programs Configuration
modernisation_programs:
  - id: "microstrategy"
    label: "MicroStrategy"
    path: "modernisation_programs/microstrategy"
    enabled: true
```

### 2. Modernisation Program Configuration

**Contents**:
- Modernisation Program ID and label
- Path to modernisation program module
- Enabled/disabled status

Orbit reads this file at startup and loads each enabled modernisation program module.

**Example**:

```yaml
modernisation_programs:
  - id: "microstrategy"
    label: "MicroStrategy"
    path: "modernisation_programs/microstrategy"
    enabled: true
    
  - id: "powerbi"
    label: "Power BI"
    path: "modernisation_programs/powerbi"
    enabled: false
    
  - id: "tableau"
    label: "Tableau"
    path: "modernisation_programs/tableau"
    enabled: false
    
  - id: "sqlserver"
    label: "SQL Server"
    path: "modernisation_programs/sqlserver"
    enabled: false
```

### 3. Graph Configuration (Per Modernisation Program)

**Purpose**: Graph database connection details for each modernisation program

**Location**: `modernisation_programs/<modernisation_program_id>/config.yml`

**Contents**:
- Neo4j connection URI
- Authentication credentials
- Database name
- Ontology discovery settings

Each modernisation program can use its own graph database instance for isolation. The ontology (schema) is automatically discovered from the database.

**Example** (`modernisation_programs/microstrategy/config.yml`):

```yaml
  uri: "bolt://neo4j:7687"
  user: "orbit_microstrategy"
  password_env: "ORBIT_MSTR_GRAPH_PASSWORD"  # Environment variable name
  database: "orbit_microstrategy"
  
  # Optional connection pool settings
  max_connection_lifetime: 3600
  max_connection_pool_size: 50
  connection_acquisition_timeout: 60
```

### 4. Tools Configuration (Per Modernisation Program)

**Purpose**: Define what tools each modernisation program provides to the LLM agent

**Location**: Tools are now defined within `modernisation_programs/<modernisation_program_id>/config.yml`

**Contents**:
- Tool ID and exposed name
- Description for the LLM
- Python entrypoint (class path)

**Example** (tools section in `modernisation_programs/microstrategy/config.yml`):

```yaml
modernisation_program_id: "microstrategy"

tools:
  - id: "mstr_graph_processor"
    exposed_name: "graph_processor"
    description: "Apply create/update operations to the MicroStrategy graph. Use this to process incoming text and extract entities, relationships, and metadata."
    entrypoint: "modernisation_programs.microstrategy.tools.graph_processor:GraphProcessorTool"
    
  - id: "mstr_graph_retrieval"
    exposed_name: "graph_retrieval"
    description: "Query the MicroStrategy graph for nodes, relationships and paths. Use this to find information about reports, datasets, users, and their connections."
    entrypoint: "modernisation_programs.microstrategy.tools.graph_retrieval:GraphRetrievalTool"
    
  - id: "mstr_lineage"
    exposed_name: "lineage_explorer"
    description: "Explore upstream and downstream lineage for a given object. Shows dependencies and impacts."
    entrypoint: "modernisation_programs.microstrategy.tools.lineage:LineageTool"
    
  - id: "mstr_usage_stats"
    exposed_name: "usage_statistics"
    description: "Retrieve usage statistics and access patterns for MicroStrategy objects."
    entrypoint: "modernisation_programs.microstrategy.tools.usage_stats:UsageStatsTool"
```

---

## Modernisation Program Modules

Each modernisation program (MicroStrategy, Power BI, Tableau, etc.) is a self-contained module that follows a standard structure.

### Module Structure

Every modernisation program module contains:

1. **config.yml** - Combined configuration (graph database connection, settings, and tool definitions)
2. **prompt.md** - System-specific prompt template
3. **tools/** - Tool implementations

The ontology (domain model) is automatically discovered from the graph database.

Optional:
4. **rules/** - Validation and business rules
5. **tests/** - Unit and integration tests

### Component Details

#### 1. Ontology (Auto-Discovered)

The ontology is automatically discovered from your Neo4j database by sampling nodes and relationships. This eliminates manual schema definition.

**Example** (conceptual):

```yaml
node_types:
  - name: "Report"
    properties:
      - name: "report_id"
        type: "string"
        required: true
      - name: "report_name"
        type: "string"
      - name: "owner"
        type: "string"
      - name: "last_modified"
        type: "datetime"
        
  - name: "Dataset"
    properties:
      - name: "dataset_id"
        type: "string"
        required: true
      - name: "dataset_name"
        type: "string"
        
relationship_types:
  - name: "USES_DATASET"
    from: "Report"
    to: "Dataset"
    properties:
      - name: "usage_count"
        type: "integer"
```

#### 2. Tools Directory (`tools/`)

Contains Python implementations of tools that the LLM can invoke.

**Standard Tools**:
- **graph_processor.py** - Processes text and updates the graph
- **graph_retrieval.py** - Queries the graph
- **lineage.py** - Traces lineage relationships
- **usage_stats.py** - Provides usage analytics

Each tool inherits from `OrbitTool` base class.

#### 3. Prompts Directory (`prompts/`)

Contains markdown files with program-specific instructions for the LLM.

- **process.md** - Instructions for processing this modernisation program's metadata

These prompts are combined with global prompts from `prompts/global/`.

---

## LLM-Driven Query Loop

### Chat Interface

**Purpose**: Answer natural language questions using the knowledge graph

**How it works**:
1. Receives natural language question
2. LLM uses chain-of-thought reasoning to break down the question
3. LLM invokes **GraphRetrieval** tool(s) to query the graph
4. LLM synthesizes results into a natural language answer
5. Returns detailed response with citations

**Example Flow**:
```
Question: "What reports will be affected if we decommission the Sales_Data dataset?"

LLM Reasoning (Chain-of-Thought):
- Need to find all Reports that use Sales_Data dataset
- Should also check for indirect dependencies
- May need to check access frequency

Tool Invocations:
1. graph_retrieval: Find Reports with USES_DATASET -> Sales_Data
2. lineage_explorer: Check downstream impacts
3. usage_statistics: Get access patterns

Answer Synthesis:
"Based on the graph data, 5 reports will be directly affected:
1. Q4 Sales Dashboard (accessed 150 times/month)
2. Regional Sales Analysis (accessed 45 times/month)
... etc"
```

---

## Tool System and ReAct Pattern

Orbit uses a ReAct (Reasoning + Acting) pattern where the LLM can:
1. **Reason** about what needs to be done
2. **Act** by invoking tools
3. **Observe** the results
4. **Continue** reasoning and acting until the task is complete

### Tool Registry

**Location**: `core/tools/registry.py`

**Responsibilities**:
- Read `config.yml` to find enabled modernisation programs
- For each enabled modernisation program, read `modernisation_programs/<id>/config.yml`
- Dynamically load tool classes from entrypoints
- Auto-discover ontology from graph database
- Instantiate tools with modernisation_program_id, graph_config, and ontology
- Provide tools to the LLM agent as callable functions

**Runtime Process**:
```
Startup:
  1. Registry reads config.yml for modernisation programs
  2. For each enabled modernisation program:
     a. Load modernisation_programs/<id>/config.yml (contains tools and graph config)
     b. Import Python class from entrypoint
     d. Auto-discover ontology from graph database
     e. Instantiate tool with configs
     f. Register tool with exposed_name
  3. Build tool specification for LLM
```

### Tool Interface

**Location**: `core/tools/base.py`

All modernisation program tools must subclass `OrbitTool` which defines:

**Abstract Base Class** (conceptual):
```python
class OrbitTool:
    def __init__(self, modernisation_program_id: str, graph_config: dict, ontology: dict):
        """Initialize tool with modernisation program context"""
        pass
        
    def get_specification(self) -> dict:
        """Return OpenAI function calling specification"""
        pass
        
    def execute(self, **kwargs) -> dict:
        """Execute the tool with given parameters"""
        pass
        
    def validate_input(self, **kwargs) -> bool:
        """Validate input parameters"""
        pass
```

### Dynamic Tool Loading

Tools are loaded at startup and made available to the LLM agent:

1. **Discovery**: Registry scans all enabled modernisation programs
2. **Loading**: Python classes are imported using entrypoint strings
3. **Instantiation**: Each tool is created with its modernisation program context
4. **Registration**: Tools are registered by their exposed_name
5. **Exposure**: Tool specifications are provided to the LLM

The LLM sees tools with their exposed names and descriptions, and can invoke them during reasoning loops.

---

## Runtime Behavior

### System Initialization

1. Load `config.yml` (LLM settings, features, modernisation programs)
2. For each **enabled** modernisation program:
   - Load `modernisation_programs/<id>/config.yml` (includes tools definitions)
   - Auto-discover ontology from graph database
   - Initialize graph client for this modernisation program
   - Load and register all tools
3. Initialize LLM client
4. Load global prompts from `prompts/global/`
5. CLI is ready for commands

### Request Processing

#### For chat requests:
1. Receive question + modernisation_program_id
2. Load program-specific prompts (merge with global)
3. Create LLM context with available tools for that modernisation program
4. Run ReAct loop:
   - LLM reasons about question
   - LLM calls graph_retrieval/lineage/other tools
   - LLM synthesizes answer
   - LLM provides response
5. Return answer with sources

### Multi-Program Queries

For questions spanning multiple modernisation programs:
1. Detect which modernisation programs are relevant
2. Query each modernisation program's graph independently
3. Merge results
4. Provide unified answer

---

## Getting Started

### Installation

1. **Clone the repository**:
```bash
git clone <repository-url>
cd orbit
```

2. **Create and activate virtual environment**:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

4. **Set up environment variables**:
```bash
export ORBIT_LLM_API_KEY="your-llm-api-key"
export ORBIT_MSTR_GRAPH_PASSWORD="your-neo4j-password"
```

5. **Configure your modernisation programs** in `config.yml`:
```yaml
modernisation_programs:
  - id: "microstrategy"
    label: "MicroStrategy"
    path: "modernisation_programs/microstrategy"
    enabled: true
```

### CLI Usage

The Orbit CLI provides several commands for interacting with your modernisation programs:

#### List Available Modernisation Programs

```bash
python orbit.py modernisation-programs
```

#### Interactive Chat Session

```bash
# Using short form (recommended)
python orbit.py chat -s microstrategy

# Using long form
python orbit.py chat --modernisation-program microstrategy
```

#### Discover Ontology

```bash
# Discover and display ontology
python orbit.py discover-ontology -s microstrategy

# Save ontology to file
python orbit.py discover-ontology -s microstrategy --save ontology.yml
```

#### Interactive Question Session

```bash
python orbit.py interactive -s microstrategy
```

---

## Use Cases

### 1. Migration Planning
- **Question**: "What's the full dependency chain for the Finance Dashboard?"
- **Action**: Trace lineage from source databases through transformations to reports
- **Outcome**: Complete impact assessment before migration

### 2. Decommission Analysis
- **Question**: "Can we safely decommission the legacy Sales database?"
- **Action**: Find all downstream consumers, check usage patterns
- **Outcome**: Risk assessment with affected assets listed

### 3. Documentation Automation
- **Action**: Process exported metadata from MicroStrategy
- **Outcome**: Automatically populated knowledge graph showing all reports, datasets, and relationships

### 4. Access Audit
- **Question**: "Who has access to sensitive customer data?"
- **Action**: Query user permissions and data lineage
- **Outcome**: Compliance report showing access paths

### 5. Cost Optimization
- **Question**: "Which reports haven't been accessed in 6 months?"
- **Action**: Query usage statistics combined with object metadata
- **Outcome**: Candidates for archival or decommission

---

## Technical Design Decisions

### Why Graph Database?
- **Natural fit** for lineage and dependency tracking
- **Flexible schema** for diverse enterprise systems
- **Powerful queries** for traversal and pattern matching
- **Visualization** capabilities for understanding relationships

### Why LLM-Powered?
- **Natural language interface** lowers barrier to entry
- **Context-aware reasoning** provides better answers
- **Adaptable** to new modernisation programs without retraining
- **Chain-of-thought** improves answer quality

### Why Modular Architecture?
- **Extensibility**: Add new modernisation programs without core changes
- **Maintainability**: Program-specific code is isolated
- **Flexibility**: Enable/disable modernisation programs as needed

### Why ReAct Pattern?
- **Transparency**: See the reasoning process
- **Accuracy**: Tools provide grounded facts
- **Flexibility**: LLM chooses appropriate tools
- **Debuggability**: Clear audit trail of decisions

---

## Appendix: Configuration Reference

### Environment Variables

Required environment variables:
- `ORBIT_LLM_API_KEY` - LLM provider API key
- `ORBIT_MSTR_GRAPH_PASSWORD` - MicroStrategy Neo4j password
- `ORBIT_PBI_GRAPH_PASSWORD` - Power BI Neo4j password
- (Additional per modernisation program as configured)

### API Endpoints

- `WebSocket /chat` - Real-time interactive chat for natural language questions
- `GET /modernisation-programs` - List available modernisation programs
- `GET /health` - Health check
- `GET /metrics` - Application metrics

### Tool Specification Format

Tools expose themselves to the LLM using OpenAI function calling format:

```json
{
  "name": "graph_processor",
  "description": "Apply create/update operations to the MicroStrategy graph.",
  "parameters": {
    "type": "object",
    "properties": {
      "operations": {
        "type": "array",
        "description": "List of graph operations to execute"
      }
    },
    "required": ["operations"]
  }
}
```

---

This README provides a comprehensive blueprint for building Orbit. The next steps would be to implement the core components, starting with the foundation (configuration, tool registry, graph abstraction) and then building out the first modernisation program module.

