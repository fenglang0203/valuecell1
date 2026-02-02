# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## ValueCell Overview

ValueCell is a community-driven, multi-agent platform for financial applications. It provides investment agents for stock research, market analysis, news tracking, and automated trading. Sensitive data is stored locally for security.

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, SQLAlchemy, agno SDK
- **Frontend**: React 19, TypeScript, Tailwind CSS, Radix UI, Zustand, TanStack Query
- **Desktop**: Tauri (Rust-based)
- **Protocol**: A2A (Agent-to-Agent) for agent communication

## Development Commands

### Starting the Application

```bash
# Full stack (frontend + backend)
bash start.sh

# Options
bash start.sh --no-frontend    # Backend only
bash start.sh --no-backend     # Frontend only
```

### Frontend Development

```bash
cd frontend
bun install                    # Install dependencies
bun run dev                    # Start dev server (http://localhost:1420)
bun run build                  # Build for production
bun run typecheck              # TypeScript type checking
bun run check:fix              # Auto-fix Biome issues
bun run lint:fix               # Auto-fix lint issues
bun run format:fix             # Auto-format code
```

### Backend Development

```bash
cd python
uv sync                       # Install dependencies
uv sync --extra dev           # Install with dev dependencies
uv run python -m valuecell.server.main  # Run API server

# Debug mode (verbose agent traces)
AGENT_DEBUG_MODE=true uv run python -m valuecell.server.main
```

### Testing

```bash
cd python
uv run pytest                 # Run all tests
uv run pytest -v              # Verbose output
uv run pytest path/to/test.py # Run specific test file
uv run pytest -k "test_name"  # Run tests matching pattern
```

### Linting and Formatting

```bash
cd python
uv run ruff check .           # Check linting issues
uv run ruff check --fix .     # Auto-fix linting issues
uv run isort .                # Sort imports
```

## Architecture

### Core Orchestration Flow

```
User Input → Orchestrator → Super Agent (triage)
                                  ↓
                         ┌────────┴────────┐
                         ↓                 ↓
                   Direct Answer      Planner (with HITL)
                         ↓                 ↓
                   ResponseBuffer     Task Executor
                         ↓                 ↓
                      UI/Store      A2A Remote Agents
```

### Key Modules

- `valuecell/core/orchestrator.py`: Main orchestrator (`AgentOrchestrator.process_user_input`)
- `valuecell/core/super_agent/`: Triage layer - decides if query can be answered directly or needs planning
- `valuecell/core/plan/`: Planner with Human-in-the-Loop (HITL) support
- `valuecell/core/task/`: Task execution and scheduling
- `valuecell/core/event/`: Response routing and buffering
- `valuecell/core/conversation/`: Conversation and item stores (in-memory/SQLite)

### Agent System

Agents are A2A-compatible services registered via agent cards:

1. **Agent Implementation**: Subclass `BaseAgent` and implement `async def stream()`
2. **Agent Card**: JSON file in `python/configs/agent_cards/` with `name` matching class name
3. **Standalone Serve**: Wrap with `create_wrapped_agent(YourAgent)` for standalone execution

```python
# valuecell/agents/research_agent/core.py
from valuecell.core.types import BaseAgent, StreamResponse

class ResearchAgent(BaseAgent):
    async def stream(self, query, conversation_id, task_id, dependencies=None):
        yield {"event": "message_chunk", "content": "Processing..."}
        # ... agent logic
        yield {"event": "done"}

# Serve: python -m valuecell.agents.research_agent
```

### Response Streaming

Events flow through: `A2A events → ResponseRouter → ResponseBuffer → Store/UI`

- `streaming.message_chunk()`: Text output
- `streaming.tool_call_started/completed()`: Tool execution status
- `streaming.reasoning_started/completed()`: Intermediate reasoning
- `streaming.done()`: Completion signal

### Model Configuration

Models are resolved via `get_model("MODEL_ID")` from environment:

```python
from valuecell.utils.model import get_model
model = get_model("RESEARCH_AGENT_MODEL_ID")
```

Supported model IDs are configured in `python/configs/providers/`.

## Project Structure

```
valuecell/
├── agents/           # Financial agents (research, news, grid, strategy)
├── core/             # Orchestration, planning, events, conversation
│   ├── agent/        # BaseAgent, decorator, A2A wiring
│   ├── coordinate/   # Orchestrator
│   ├── plan/         # Planner with HITL
│   ├── task/         # Task executor
│   └── conversation/ # Memory stores
├── server/           # FastAPI backend (api/, db/, services/)
├── utils/            # Utilities (model, logging, etc.)
└── adapters/         # External integrations
frontend/src/
├── components/       # React components
├── api/              # API client
├── store/            # Zustand state
├── hooks/            # Custom hooks
├── types/            # TypeScript types
└── i18n/             # Internationalization
python/configs/
├── agent_cards/      # Agent capability cards (JSON)
├── providers/        # LLM provider configurations
└── locales/          # i18n files
```

## Data Storage

Local storage paths (auto-created in system app directory):
- macOS: `~/Library/Application Support/ValueCell/`
- Linux: `~/.config/valuecell/`
- Windows: `%APPDATA%\ValueCell\`

Includes: SQLite database, LanceDB, knowledge base, and .env file

## Key Documentation

- [Core Architecture](../docs/CORE_ARCHITECTURE.md): Detailed orchestrator and event flow
- [Agent Development](../docs/CONTRIBUTE_AN_AGENT.md): Creating new agents
- [Configuration Guide](../docs/CONFIGURATION_GUIDE.md): Provider setup