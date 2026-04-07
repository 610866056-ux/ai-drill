# Project Master Context

## Mission
Build a one-person AI Drill System that can discover monetizable market holes, turn them into paid offers, and minimize operating pressure through agent workflows.

## Locked constraints
- Budget ceiling: 10,000 RMB
- Main machine: Windows 11
- CPU: Intel i5-13600KF
- GPU: RTX 4070
- Primary dev assistant: Codex
- Canonical repo path: `~/code/ai-drill`

## Locked technical direction
- FastAPI backend
- LangGraph orchestration
- PydanticAI typed agents
- FastMCP / MCP tool layer
- PostgreSQL structured storage
- Qdrant vector storage
- Langfuse observability
- n8n peripheral automation
- Browser Use browser fallback
- Docling document parsing

## Environment decisions
- Windows is the shell
- WSL2 Ubuntu is the real development workspace
- VS Code should open the repo through WSL
- Python environment strategy is `venv` first

## Completed phases
### Phase 0 - Environment Baseline
- WSL2 installed and verified
- Ubuntu running as WSL2
- Git initialized
- memory tree created

### Phase 1 - Repo Skeleton
- repo structure created
- root placeholder files created

### Phase 2 - Python Runtime Bootstrap
- `.venv` repaired and activated
- FastAPI runtime installed

### Phase 3 - First Runnable API
- `apps/api/src/main.py` created
- FastAPI service ran successfully
- `/` and `/health` verified in browser

## Current next step
Fill baseline project files and create the first git commit.