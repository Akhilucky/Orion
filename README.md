# Obsidian — AI Control Plane for MCP Orchestration

> Intelligent infrastructure that dynamically routes LLM tasks to the correct MCP servers using semantic reasoning, policy enforcement, and adaptive learning.

We are not building agents. We are building the infrastructure agents depend on.

---

## Architecture

```
┌─────────────┐     ┌──────────────────────────────────────────────┐
│  LLM Agent  │────▶│               Obsidian API                   │
└─────────────┘     │                                              │
                    │  ┌────────────┐  ┌─────────────────────────┐ │
                    │  │  Registry   │  │  Semantic Routing Engine │ │
                    │  │  Service    │  │  (Embeddings + Policies) │ │
                    │  └────────────┘  └─────────────────────────┘ │
                    │  ┌────────────┐  ┌─────────────────────────┐ │
                    │  │  Policy     │  │  Decision Trace /       │ │
                    │  │  Engine     │  │  Observability          │ │
                    │  └────────────┘  └─────────────────────────┘ │
                    └──────────────────┬───────────────────────────┘
                                       │
                    ┌──────────┬───────┴──────┬──────────┐
                    │          │              │          │
               ┌────▼───┐ ┌───▼────┐  ┌─────▼────┐ ┌──▼───┐
               │ MCP #1 │ │ MCP #2 │  │  MCP #3  │ │ ...  │
               └────────┘ └────────┘  └──────────┘ └──────┘
```

### Components

| Component | Purpose |
|---|---|
| **MCP Registry** | Central metadata store — capabilities, cost, latency, trust scores, geo constraints |
| **Semantic Routing Engine** | Hybrid scoring: vector similarity (50%) + policy validation (25%) + historical performance (25%) |
| **Policy Enforcement** | Region-locking, cost ceilings, trust gates, data isolation, rate limits |
| **Decision Trace** | Full explainability — why an MCP was selected, alternatives, risk assessment |
| **Adaptive Learning** | Feedback loop refining routing via success signals, latency, and cost |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI, Python 3.11+, async SQLAlchemy 2.0 |
| Vector Store | pgvector (384-dim, `all-MiniLM-L6-v2`) |
| Database | PostgreSQL 16 |
| Cache | Redis 7 |
| Policy Engine | Built-in + OPA (Open Policy Agent) |
| Frontend | Next.js 14, React 18, Tailwind CSS, TypeScript |
| Telemetry | OpenTelemetry (OTLP gRPC) |
| Containerization | Docker, docker-compose |

---

## Quick Start

### Prerequisites

- Docker & Docker Compose
- (Optional) Python 3.11+ and Node.js 20+ for local development

### Run with Docker

```bash
# Clone the repo
git clone <repo-url> && cd MCPer

# Copy environment config
cp backend/.env.example backend/.env

# Start all services
docker compose up --build
```

Services will be available at:

| Service | URL |
|---|---|
| API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| Frontend | http://localhost:3000 |
| OPA | http://localhost:8181 |

### Local Development (Backend)

```bash
cd backend

# Create virtual environment
python -m venv .venv && source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"

# Set up environment
cp .env.example .env
# Edit .env with your database URL

# Run migrations
alembic upgrade head

# Start the dev server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Local Development (Frontend)

```bash
cd frontend
npm install
npm run dev
```

---

## API Overview

### MCP Registry

```
POST   /api/v1/registry/             # Register an MCP server
GET    /api/v1/registry/             # List all MCPs (filterable)
GET    /api/v1/registry/{id}         # Get MCP details
PATCH  /api/v1/registry/{id}         # Update MCP
DELETE /api/v1/registry/{id}         # Remove MCP
POST   /api/v1/registry/{id}/reindex # Recompute embeddings
```

### Routing

```
POST   /api/v1/routing/route         # Route a query to the best MCP
POST   /api/v1/routing/feedback      # Submit feedback on a routing decision
GET    /api/v1/routing/decisions/{id} # Get decision trace
GET    /api/v1/routing/decisions      # List recent decisions
```

### Policies

```
POST   /api/v1/policies/             # Create a policy
GET    /api/v1/policies/             # List all policies
GET    /api/v1/policies/{id}         # Get policy details
PATCH  /api/v1/policies/{id}         # Update policy
DELETE /api/v1/policies/{id}         # Delete policy
```

### Health

```
GET    /api/v1/health/               # Health check
GET    /api/v1/health/info           # System info
```

---

## Example: Register an MCP and Route a Query

```bash
# 1. Register an MCP server
curl -X POST http://localhost:8000/api/v1/registry/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "code-executor",
    "endpoint_url": "https://mcp.example.com/code",
    "capabilities": ["code_execution", "python", "sandboxed_runtime"],
    "data_classification": "internal",
    "cost_per_call": 0.002,
    "trust_score": 0.95,
    "allowed_regions": ["us-east-1", "eu-west-1"],
    "tags": ["compute", "code"]
  }'

# 2. Route a query
curl -X POST http://localhost:8000/api/v1/routing/route \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Execute this Python script in a sandbox",
    "preferred_region": "us-east-1",
    "min_trust": 0.8
  }'

# 3. Submit feedback
curl -X POST http://localhost:8000/api/v1/routing/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "decision_id": "<uuid-from-route-response>",
    "outcome": "success",
    "latency_ms": 142,
    "feedback_score": 0.95
  }'
```

---

## Testing

```bash
cd backend
pip install -e ".[dev]"
pytest -v
```

---

## Project Structure

```
MCPer/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI routers
│   │   ├── core/            # Config, DB, logging, telemetry
│   │   ├── middleware/       # Request logging
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   └── services/        # Business logic
│   ├── alembic/             # Database migrations
│   ├── tests/               # Test suite
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/             # Next.js pages (App Router)
│   │   └── lib/             # API client
│   ├── Dockerfile
│   └── package.json
├── scripts/
│   ├── init-db.sql
│   ├── otel-config.yaml
│   └── opa-policies/
├── docker-compose.yml
└── README.md
```

---

## MVP Goals

- [x] MCP self-registration API
- [x] Capability embedding + indexing (sentence-transformers / pgvector)
- [x] Query-to-MCP routing service (hybrid scoring)
- [x] Decision trace output (full explainability)
- [x] Basic policy constraints (region, cost, trust, data, rate)

---

## License

MIT
