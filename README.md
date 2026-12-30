# Local AI-Powered CRUD API

A beginner-friendly, fully local REST API built with **FastAPI**, **SQLite**, **SQLAlchemy**, **Ollama**, **Uvicorn**, **systemd**, and **Pytest**.

It lets you create, read, update, and delete notes while also asking questions to a locally running Large Language Model (LLM) — with **zero paid API keys** and **no external cloud AI services**.

---

## 1. Project Introduction

Modern backend applications often combine persistent data storage with AI capabilities. This project demonstrates how to build that stack entirely on your own Ubuntu Linux machine:

- Notes are stored permanently in a local SQLite database (`database.db`).
- AI questions are answered locally by **Ollama** running **Llama 3.2** (`llama3.2:1b` recommended for limited RAM).
- Every AI question and answer is saved in the database so you can review past interactions.
- Linux **systemd** keeps the FastAPI server running continuously in the background, restarts it after crashes, and starts it automatically on boot.

---

## 2. Project Objectives

- Implement complete RESTful CRUD operations (`POST`, `GET`, `PUT`, `DELETE`) for notes.
- Validate all incoming requests and return clear HTTP status codes and error messages.
- Integrate a local open-source LLM via Ollama without paid API keys.
- Automatically create and initialize the SQLite database and tables on startup.
- Persist both notes and AI Q&A history in SQLite.
- Provide interactive API documentation using Swagger UI.
- Include automated tests with Pytest and FastAPI `TestClient`.
- Run the application reliably as a Linux `systemd` background service.

---

## 3. Features

- **Notes Management (CRUD):** Create, list, view by ID, update, and delete notes with automatic timestamps (`created_at`, `updated_at`).
- **Local AI Assistant:** Send questions to Ollama (`POST /ai/ask`) and view stored history (`GET /ai/history`).
- **Graceful Offline Handling:** The API starts normally even if Ollama is not installed or stopped. Only `/ai/ask` returns a clear `503 Service Unavailable` message explaining how to start Ollama.
- **Health Monitoring:** `GET /health` checks application status, SQLite connectivity, Ollama reachability, and whether the configured model is installed.
- **Input Validation:** Rejects missing fields, empty strings, and whitespace-only values using Pydantic v2.
- **Interactive Docs:** Built-in Swagger UI at `http://127.0.0.1:8000/docs`.
- **Automated Testing:** Uses an isolated temporary SQLite database and mocked Ollama responses so tests never modify `database.db` or require downloading a model.
- **Production-Ready Linux Service:** Hardened `systemd` unit file with automatic restarts and `journalctl` logging.

---

## 4. Technologies Used

| Layer | Technology | Purpose |
| --- | --- | --- |
| Language | Python 3.10+ | Backend development |
| Web Framework | FastAPI | REST API routing, validation, and Swagger UI |
| ASGI Server | Uvicorn | Runs the FastAPI application |
| Database | SQLite (`database.db`) | Lightweight file-based relational database |
| ORM | SQLAlchemy 2.x | Maps Python classes to SQLite tables |
| Validation | Pydantic v2 | Validates request bodies and shapes responses |
| Local AI Runtime | Ollama | Runs LLMs locally over HTTP (`127.0.0.1:11434`) |
| AI Model | Llama 3.2 (`llama3.2:1b` or `llama3.2:3b`) | Generates local AI answers |
| HTTP Client | HTTPX | Calls Ollama's local REST API |
| Process Manager | systemd | Runs FastAPI as a background Linux service |
| Testing | Pytest & FastAPI `TestClient` | Automated endpoint and database tests |

---

## 5. System Architecture

```text
+------------------+       HTTP (port 8000)       +-------------------------+
|  Client / User   | ---------------------------> |   FastAPI + Uvicorn     |
| Swagger UI/curl  | <--------------------------- |   (systemd service)     |
+------------------+        JSON responses        +------------+------------+
                                                               |
                                  +----------------------------+----------------------------+
                                  |                                                         |
                                  v                                                         v
                     +-------------------------+                              +-------------------------+
                     |   SQLAlchemy ORM        |                              |   ai_service.py (HTTPX) |
                     |   database.db (SQLite)  |                              |   http://127.0.0.1:11434|
                     |   - notes               |                              +------------+------------+
                     |   - ai_history          |                                           |
                     +-------------------------+                                           v
                                                                              +-------------------------+
                                                                              |   Local Ollama Server   |
                                                                              |   Model: llama3.2:1b    |
                                                                              +-------------------------+
```

---

## 6. Project Folder Structure

```text
local-ai-crud-api/
├── app/
│   ├── __init__.py       # Marks app as a Python package
│   ├── main.py           # FastAPI app, routes, lifespan, error handling
│   ├── config.py         # Environment & default settings loader
│   ├── database.py       # SQLAlchemy engine, session, DB init, health check
│   ├── models.py         # ORM models: Note (notes) and AIHistory (ai_history)
│   ├── schemas.py        # Pydantic request/response schemas & validation
│   ├── crud.py           # Database CRUD functions for notes & AI history
│   └── ai_service.py     # Local Ollama HTTP client & error mapping
├── tests/
│   ├── __init__.py
│   └── test_api.py       # Automated pytest tests (isolated DB + mocked AI)
├── systemd/
│   └── local-ai-crud-api.service  # Linux systemd service definition
├── requirements.txt      # Python dependencies
├── .env.example          # Example configuration variables
├── .gitignore            # Files ignored by Git
├── database.db           # Auto-created SQLite database (after first run)
└── README.md             # Project documentation
```

---

## 7. Installation Requirements

Check your system resources **before** downloading a local AI model:

```bash
python3 --version
free -h
df -h .
nproc
```

### Model Recommendation Based on RAM & Disk

| Model | Approx. Download | Approx. RAM Needed | Recommendation |
| --- | --- | --- | --- |
| `llama3.2:1b` | ~1.3 GB | ~1.5–2.0 GB free | **Default & recommended** for laptops/VMs with 3–6 GB free RAM or CPU-only systems |
| `llama3.2:3b` | ~2.0 GB | ~3.0–4.0 GB free | Better answer quality if you have 8+ GB total RAM (and 4+ GB free) |

> On the development machine checked during setup (Ubuntu 22.04.5 LTS, 7.4 GiB total RAM, ~3.2 GiB available RAM, 4 CPU cores, 387 GB free disk), **`llama3.2:1b`** is configured as the default so it runs comfortably without exhausting memory.

### Ubuntu System Packages

If Python 3 or `venv` is missing, install them:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip curl
```

---

## 8. Python Environment Setup

Navigate to the project directory, check Python, create a virtual environment, and activate it:

```bash
cd /home/user/.gemini/antigravity/scratch/local-ai-crud-api

# Verify Python 3 installation
python3 --version

# Create a virtual environment inside .venv
python3 -m venv .venv

# Activate the virtual environment
source .venv/bin/activate
```

When activated, your terminal prompt starts with `(.venv)`.

*(Optional)* Copy `.env.example` to `.env` if you want to customize the port, database path, or AI model:

```bash
cp .env.example .env
```

---

## 9. Dependency Installation

With `.venv` activated:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Verify installed packages:

```bash
pip list
```

---

## 10. SQLite Database Explanation

The project uses **SQLite** with **SQLAlchemy**. No separate database server is required — everything is stored in a single file named `database.db` in the project root.

When the FastAPI app starts, the `lifespan` handler calls `init_db()`, which automatically runs `Base.metadata.create_all(bind=engine)` and creates two tables:

### Table 1: `notes`

| Column | Type | Description |
| --- | --- | --- |
| `id` | `INTEGER` (Primary Key) | Auto-incrementing unique note ID |
| `title` | `VARCHAR(200)` | Note title (required, non-blank) |
| `content` | `TEXT` | Note body content (required, non-blank) |
| `created_at` | `DATETIME` | UTC creation timestamp |
| `updated_at` | `DATETIME` | UTC last-updated timestamp |

### Table 2: `ai_history`

| Column | Type | Description |
| --- | --- | --- |
| `id` | `INTEGER` (Primary Key) | Auto-incrementing record ID |
| `question` | `TEXT` | User question sent to Ollama |
| `answer` | `TEXT` | Answer returned by the local AI model |
| `created_at` | `DATETIME` | UTC timestamp when saved |

You can inspect the database directly with Python or `sqlite3`:

```bash
python3 -c "import sqlite3; conn=sqlite3.connect('database.db'); print(conn.execute(\"SELECT name FROM sqlite_master WHERE type='table'\").fetchall())"
```

---

## 11. Ollama Installation

Install Ollama on Ubuntu Linux using the official install script *(requires administrator/sudo privileges and internet access)*:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Verify installation:

```bash
ollama --version
```

---

## 12. Local AI Model Setup

Download the lightweight Llama 3.2 model (`llama3.2:1b`):

```bash
ollama pull llama3.2:1b
```

*(If you have 8+ GB free RAM and prefer higher quality answers, you can pull `llama3.2:3b` and set `OLLAMA_MODEL=llama3.2:3b` in `.env`.)*

Start the Ollama server (if the systemd service installed by Ollama isn't already running):

```bash
ollama serve
```

Check that Ollama is running and lists your downloaded model:

```bash
ollama list
curl http://127.0.0.1:11434/api/tags
```

---

## 13. How to Run the Application

Activate the virtual environment and start FastAPI with Uvicorn:

```bash
cd /home/user/.gemini/antigravity/scratch/local-ai-crud-api
source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open interactive Swagger UI in your browser:

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **Health Check:** `http://127.0.0.1:8000/health`

Endpoints in Swagger UI are grouped into three sections:
1. **Notes Management**
2. **AI Assistant**
3. **System Health**

### Running Automated Tests

Tests use an isolated temporary SQLite database and mocked Ollama calls, so they run safely anytime without modifying `database.db` or starting Ollama:

```bash
pytest -v
```

---

## 14. How to Test CRUD Endpoints

Use **Swagger UI** (`http://127.0.0.1:8000/docs`) or `curl`:

```bash
# 1. Create a note (POST /notes)
curl -X POST http://127.0.0.1:8000/notes \
  -H "Content-Type: application/json" \
  -d '{"title": "Learn FastAPI", "content": "Build a local REST API with SQLite."}'

# 2. Get all notes (GET /notes)
curl http://127.0.0.1:8000/notes

# 3. Get a note by ID (GET /notes/1)
curl http://127.0.0.1:8000/notes/1

# 4. Update a note (PUT /notes/1)
curl -X PUT http://127.0.0.1:8000/notes/1 \
  -H "Content-Type: application/json" \
  -d '{"title": "Learn FastAPI (Updated)", "content": "Added Ollama and pytest tests."}'

# 5. Delete a note (DELETE /notes/1)
curl -X DELETE http://127.0.0.1:8000/notes/1
```

---

## 15. How to Test the AI Endpoint

Make sure Ollama is running (`ollama serve`) and `llama3.2:1b` is downloaded:

```bash
# Ask the local AI model a question
curl -X POST http://127.0.0.1:8000/ai/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is Python?"}'

# Retrieve saved AI question/answer history
curl http://127.0.0.1:8000/ai/history
```

Check the health endpoint at any time:

```bash
curl http://127.0.0.1:8000/health
```

---

## 16. How to Configure systemd

A ready-to-use service file is provided at:

```text
systemd/local-ai-crud-api.service
```

It is configured with:
- **Project directory:** `/home/user/.gemini/antigravity/scratch/local-ai-crud-api`
- **Virtual environment Uvicorn binary:** `/home/user/.gemini/antigravity/scratch/local-ai-crud-api/.venv/bin/uvicorn`
- **Auto-restart on failure:** `Restart=on-failure`, `RestartSec=5`
- **Optional environment file:** `EnvironmentFile=-.../.env`
- **Boot dependency:** `Wants=ollama.service` (starts even if Ollama is unavailable)
- **Journal logging:** `StandardOutput=journal`, `StandardError=journal`
- **Security hardening:** `NoNewPrivileges=true`, `PrivateTmp=true`, `PrivateDevices=true`, `ProtectSystem=strict`, `ProtectHome=read-only`, with `ReadWritePaths` granting write access only to the project folder for `database.db`.

> If you move this project to another directory or username, update `User`, `Group`, `WorkingDirectory`, `EnvironmentFile`, `ExecStart`, and `ReadWritePaths` in `systemd/local-ai-crud-api.service` before installing it.

### Install and Validate the Service *(requires sudo)*

```bash
# 1. Verify the unit file syntax
systemd-analyze verify systemd/local-ai-crud-api.service

# 2. Copy the service file to systemd's directory
sudo cp systemd/local-ai-crud-api.service /etc/systemd/system/local-ai-crud-api.service

# 3. Reload systemd so it reads the new unit file
sudo systemctl daemon-reload

# 4. Enable on boot and start the service
sudo systemctl enable local-ai-crud-api
sudo systemctl start local-ai-crud-api
```

### Everyday systemd Management Commands

Start service:
```bash
sudo systemctl start local-ai-crud-api
```

Stop service:
```bash
sudo systemctl stop local-ai-crud-api
```

Restart service:
```bash
sudo systemctl restart local-ai-crud-api
```

Check status:
```bash
sudo systemctl status local-ai-crud-api
```

Enable on boot:
```bash
sudo systemctl enable local-ai-crud-api
```

View logs:
```bash
sudo journalctl -u local-ai-crud-api -f
```

---

## 17. How to View System Logs

Follow live logs:
```bash
sudo journalctl -u local-ai-crud-api -f
```

Show the last 50 log entries:
```bash
sudo journalctl -u local-ai-crud-api -n 50 --no-pager
```

Show logs since the last system boot:
```bash
sudo journalctl -u local-ai-crud-api -b --no-pager
```

---

## 18. Troubleshooting Common Errors

| Issue | Cause | Fix |
| --- | --- | --- |
| `Could not connect to Ollama at http://127.0.0.1:11434` (HTTP 503) | Ollama is not installed or not running | Install Ollama and run `ollama serve` (or `sudo systemctl start ollama`) |
| `Model 'llama3.2:1b' is not available in Ollama` (HTTP 503) | Model hasn't been pulled yet | Run `ollama pull llama3.2:1b` |
| `Ollama did not respond within 120 seconds` (HTTP 504) | Slow CPU inference or large model | Switch to `llama3.2:1b` or increase `OLLAMA_TIMEOUT_SECONDS` in `.env` |
| `Address already in use` when starting Uvicorn | Port `8000` is already occupied | Stop the existing process (`sudo systemctl stop local-ai-crud-api`) or pass `--port 8001` |
| `No module named 'fastapi'` | Virtual environment is not activated | Run `source .venv/bin/activate` and `pip install -r requirements.txt` |
| `systemd` service fails with `status=203/EXEC` | Wrong `ExecStart` path or missing `.venv` | Confirm `.venv/bin/uvicorn` exists and matches the unit file |
| SQLite `readonly database` error under `systemd` | `ReadWritePaths` doesn't match project folder | Ensure `ReadWritePaths` in the `.service` file equals the folder containing `database.db` |
| `422 Unprocessable Entity` | Invalid/blank JSON fields or wrong ID type | Check the required request schema in Swagger UI (`/docs`) |

---

## 19. Sample API Requests and Responses

### Create Note — Success (`201 Created`)

**Request:** `POST /notes`
```json
{
  "title": "Learn FastAPI",
  "content": "Build a local REST API with SQLite and SQLAlchemy."
}
```

**Response:**
```json
{
  "title": "Learn FastAPI",
  "content": "Build a local REST API with SQLite and SQLAlchemy.",
  "id": 1,
  "created_at": "2026-12-29T16:30:00.123456Z",
  "updated_at": "2026-12-29T16:30:00.123456Z"
}
```

### Get Note by ID — Not Found (`404 Not Found`)

**Request:** `GET /notes/9999`

**Response:**
```json
{
  "detail": "Note with ID 9999 not found."
}
```

### Create Note — Validation Error (`422 Unprocessable Entity`)

**Request:** `POST /notes`
```json
{
  "title": "",
  "content": "   "
}
```

**Response:**
```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "title"],
      "msg": "String should have at least 1 character",
      "input": ""
    },
    {
      "type": "value_error",
      "loc": ["body", "content"],
      "msg": "Value error, Field cannot be empty or whitespace only.",
      "input": "   "
    }
  ]
}
```

### Ask AI — Success (`200 OK`)

**Request:** `POST /ai/ask`
```json
{
  "question": "What is Python?"
}
```

**Response:**
```json
{
  "id": 1,
  "question": "What is Python?",
  "answer": "Python is a high-level, interpreted programming language known for its readable syntax and large ecosystem.",
  "model": "llama3.2:1b",
  "created_at": "2026-12-29T16:35:00.654321Z"
}
```

### Ask AI — Ollama Offline (`503 Service Unavailable`)

**Request:** `POST /ai/ask`
```json
{
  "question": "What is Python?"
}
```

**Response:**
```json
{
  "detail": "Could not connect to Ollama at http://127.0.0.1:11434. Make sure Ollama is installed and running (run 'ollama serve')."
}
```

### Health Check — Ollama Offline (`200 OK`, `degraded`)

**Request:** `GET /health`

**Response:**
```json
{
  "status": "degraded",
  "app": "Local AI-Powered CRUD API",
  "version": "1.0.0",
  "database": {
    "status": "connected",
    "detail": "Database connection is healthy."
  },
  "ollama": {
    "available": false,
    "base_url": "http://127.0.0.1:11434",
    "configured_model": "llama3.2:1b",
    "model_available": false,
    "installed_models": [],
    "message": "Ollama is not running or unreachable at http://127.0.0.1:11434. Start it with 'ollama serve' or install it first."
  }
}
```

---

## 20. Conclusion

You now have a complete, modular, and well-tested backend API that demonstrates:
- Clean separation of concerns across `config`, `database`, `models`, `schemas`, `crud`, `ai_service`, and `main`.
- Persistent storage with SQLite and SQLAlchemy.
- Private, zero-cost local LLM inference using Ollama.
- Automated testing with isolated databases and mocked AI services.
- Reliable background execution and logging using Linux `systemd`.
