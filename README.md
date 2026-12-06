# Universal Data Extractor

A multi-agent AI-powered data analysis platform that lets you upload **any file** (CSV, Excel, PDF, Text) and query it using natural language. Built with a hierarchical agent architecture that automatically routes your data to the right specialist agent for analysis.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-121212?style=flat&logo=chainlink&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green.svg)

---

## Features

### Core Capabilities
- **📂 Universal File Support** - Upload CSV, Excel (.xlsx/.xls), PDF, and Text/Log/Markdown files
- **🤖 Multi-Agent Architecture** - Hierarchical agent system with 7 specialized AI agents
- **⚡ Parallel Processing** - Multiple agents analyze data simultaneously (2.7x faster)
- **🗣️ Natural Language Queries** - Ask questions in plain English, get SQL-powered answers
- **📊 Auto-Visualization** - Charts and tables generated automatically from query results
- **🎨 Agent Canvas** - Visual interface showing agent hierarchy and workflow
- **🔄 Auto-Categorization** - Files automatically routed to correct specialist agent
- **🔌 Multi-Provider LLM Support** - Google Gemini, Groq, and NVIDIA APIs (free tiers available)

### 🆕 Advanced Agentic Features (NEW!)
- **🧠 ReAct Pattern** - Agents use Reason-Act-Observe loops for autonomous problem-solving
- **💭 Agent Memory** - Conversation history and context retention across queries
- **📈 Confidence Scoring** - Each answer includes confidence metrics (0-95%)
- **🔍 Query Decomposition** - Complex questions automatically split into sub-tasks
- **👁️ Thought Chains** - View agent reasoning steps and decision processes
- **📊 Performance Metrics** - Real-time tracking of latency, success rates, and more
- **💬 Inter-Agent Communication** - Structured messaging protocol for agent collaboration

## Architecture

```
                    ┌──────────────────┐
                    │  Data Extractor  │  ← Top-level Orchestrator
                    │   (Orchestrator) │
                    └────────┬─────────┘
                             │
              ┌──────────────┼──────────────┐
              │                             │
    ┌─────────▼──────────┐       ┌─────────▼──────────┐
    │  Structured Data   │       │ Unstructured Data   │
    │    (Manager)       │       │    (Manager)        │
    └────────┬───────────┘       └────────┬────────────┘
             │                            │
      ┌──────┴──────┐             ┌──────┴──────┐
      │             │             │             │
  ┌───▼───┐   ┌────▼──┐    ┌────▼───┐   ┌────▼───┐
  │  CSV  │   │  XLS  │    │  PDF   │   │  Text  │
  │ Agent │   │ Agent │    │ Agent  │   │ Agent  │
  └───────┘   └───────┘    └────────┘   └────────┘
```

Each specialist agent has SQL access to the database and uses LLM-powered reasoning to analyze your data.

## Quick Start

### Prerequisites

- Python 3.11+
- At least one LLM API key (all have free tiers):
  - [Google Gemini](https://aistudio.google.com/apikey) (Recommended — Free)
  - [Groq](https://console.groq.com/keys) (Free)
  - [NVIDIA](https://build.nvidia.com) (Free BUILD program)

### Installation

```bash
# Clone the repository
git clone https://github.com/Samearth17/Multi-agent-Data-extractor.git
cd Multi-agent-Data-extractor

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env and add at least one API key
```

### Run Locally

```bash
# Start the server
uvicorn backend.main:app --reload --port 8000

# Open in browser
open http://localhost:8000
```

The app will be available at `http://localhost:8000` with the Agent Canvas at `http://localhost:8000/canvas`.

## Usage

1. **Upload a file** — Drag & drop or click to upload any CSV, Excel, PDF, or text file
2. **Ask a question** — Type a natural language question about your data
3. **Get insights** — The AI agents analyze your data and return tables, charts, and explanations
4. **Use the Canvas** — Visit `/canvas` to see the multi-agent workflow visually

### Example Questions

- *"What are the top 5 rows?"*
- *"Show me a summary of the numeric columns with min, max, and average"*
- *"How many unique categories are there?"*
- *"Create a bar chart comparing sales by region"*

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | FastAPI, Python 3.11+ |
| **Database** | SQLite (via SQLAlchemy) |
| **AI/ML** | LangChain, LangGraph, SQL Toolkit |
| **LLM Providers** | Google Gemini, Groq, NVIDIA |
| **Frontend** | Vanilla HTML/CSS/JS, Chart.js |
| **File Parsing** | Pandas, PyPDF2, openpyxl |

## API Endpoints

### Core Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Main chat interface |
| `GET` | `/canvas` | Agent canvas visualization |
| `POST` | `/api/upload` | Upload a file (auto-categorization enabled) |
| `POST` | `/api/query` | Query data with natural language (parallel agents) |
| `GET` | `/api/datasets` | List all uploaded datasets |
| `DELETE` | `/api/datasets/{name}` | Delete a dataset |
| `GET` | `/api/agents` | List all agents and connections |
| `POST` | `/api/parallel-analysis` | Run multi-agent parallel analysis |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/setup` | Check provider configuration |
| `POST` | `/api/set-key` | Configure an API key |

### 🆕 Agentic AI Endpoints (NEW!)
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/query/enhanced` | Enhanced query with ReAct, memory, confidence scoring |
| `GET` | `/api/metrics` | Get agent performance metrics (success rate, latency, etc.) |
| `GET` | `/api/memory/{session_id}` | Retrieve conversation memory for a session |

#### Enhanced Query Example
```bash
curl -X POST "http://localhost:8000/api/query/enhanced" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What are the top 5 products by sales?",
    "session_id": "user123",
    "use_react": true,
    "include_thought_chain": true,
    "agent_id": "csv_agent"
  }'
```

Response includes:
- `answer`: Natural language response
- `confidence`: Confidence score (0.0-0.95)
- `thought_chain`: Step-by-step reasoning
- `elapsed`: Query execution time
- `session_id`: For conversation continuity


### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GOOGLE_API_KEY` | At least one | Google Gemini API key |
| `GROQ_API_KEY` | At least one | Groq API key |
| `NVIDIA_API_KEY` | Optional | NVIDIA API key |

## Project Structure

```
universal-data-extractor/
├── backend/
│   ├── __init__.py       # Package init
│   ├── main.py           # FastAPI app & routes
│   ├── db.py             # SQLite database operations
│   ├── agents.py         # Multi-agent system & registry
│   ├── graph.py          # LLM integration & SQL agent
│   └── util.py           # SQL cleaning & validation
├── frontend/
│   ├── index.html        # Main chat interface
│   ├── style.css         # Chat UI styles
│   ├── script.js         # Chat logic
│   ├── canvas.html       # Agent canvas page
│   ├── canvas.css        # Canvas styles
│   └── canvas.js         # Canvas interaction logic
├── .env.example          # Environment template
├── requirements.txt      # Python dependencies
├── Procfile              # Deployment config
├── ARCHITECTURE.md       # Detailed architecture docs
├── LICENSE               # MIT License
└── README.md             # This file
```

## License

This project is licensed under the MIT License , see the [LICENSE](LICENSE) file for details.

---

Built with FastAPI, LangChain, and multi-agent AI

## Upload reliability and tests

Uploads are validated before replacing stored data. Invalid CSV, Excel and PDF
content returns HTTP 422. CSV rows with inconsistent field counts are rejected
rather than silently dropped. Successful ingestion returns `status: "ok"` with
the dataset schema and row count. `.xls` files use xlrd; `.xlsx` files use openpyxl.

Replacement tables share an explicit SQLite transaction. The source file is
staged beside the data directory, and previous files are restored when a handled
write or commit error occurs. Workbook sheets are committed together; colliding
normalized sheet names are rejected. This coordinates ordinary errors; it is not
a distributed transaction guaranteeing recovery from a power loss between the
filesystem and database commits. Re-uploading a workbook replaces its current
sheet names; sheets omitted from the new workbook are not automatically deleted.

Set `EXTRACTOR_DATA_DIR` before starting the app to choose its data directory.
Tests use temporary storage and never call an external LLM provider:

```bash
pip install -r requirements.txt -r requirements-test.txt
python -m pytest -q
```

For ingestion tests alone, install `requirements-test.txt` and run
`python -m pytest -q tests/test_ingestion.py tests/test_upload_recovery.py`.
GitHub Actions runs the full suite on Python 3.11 and 3.13.
