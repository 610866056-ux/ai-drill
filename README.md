# AI Drill

AI Drill is a one-person, agent-powered micro-intelligence system.

## Current goal
Build a low-ops system that can:
- discover high-value market holes
- turn signals into paid offers
- automate first-pass delivery
- compound reusable assets over time

## Current stack
- FastAPI
- LangGraph
- PydanticAI
- FastMCP / MCP
- PostgreSQL
- Qdrant
- Langfuse
- n8n

## Current status
- WSL2 Ubuntu environment ready
- Python virtual environment ready
- First FastAPI service is running
- Project skeleton created

## Run locally

```bash
cd ~/code/ai-drill
source .venv/bin/activate
uvicorn apps.api.src.main:app --reload

## Project structure
apps/           application entrypoints
packages/       reusable business modules
infra/          infrastructure and deployment files
memory/         project memory and decision context
n8n/            automation workflows
prompts/        prompt assets
tests/          tests
scripts/        helper scripts
docs/           project documentation