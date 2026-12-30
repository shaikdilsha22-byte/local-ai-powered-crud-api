"""FastAPI application entry point for the Local AI-Powered CRUD API."""

from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import crud
from app.ai_service import (
    OllamaConnectionError,
    OllamaModelNotFoundError,
    OllamaResponseError,
    OllamaTimeoutError,
    ask_ollama,
    check_ollama_status,
)
from app.config import settings
from app.database import check_database_connection, get_db, init_db
from app.schemas import (
    AIAskRequest,
    AIAskResponse,
    AIHistoryResponse,
    DatabaseHealth,
    DeleteNoteResponse,
    HealthResponse,
    NoteCreate,
    NoteResponse,
    NoteUpdate,
    OllamaHealth,
)

# Configure structured logging suitable for both terminal output and systemd journald
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

TAGS_METADATA = [
    {
        "name": "Notes Management",
        "description": "Create, read, update, and delete notes stored in the local SQLite database.",
    },
    {
        "name": "AI Assistant",
        "description": (
            "Ask questions to a locally running Ollama LLM and retrieve past Q&A history. "
            "No paid API keys or external cloud services are used."
        ),
    },
    {
        "name": "System Health",
        "description": "Check application, database, and local Ollama service availability.",
    },
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables on startup without requiring Ollama to be online."""
    init_db()
    logger.info("%s v%s started.", settings.APP_NAME, settings.APP_VERSION)
    yield
    logger.info("%s shutting down.", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "A beginner-friendly REST API combining full CRUD operations on Notes "
        "(SQLite + SQLAlchemy) with a local AI assistant powered by Ollama."
    ),
    version=settings.APP_VERSION,
    openapi_tags=TAGS_METADATA,
    lifespan=lifespan,
)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Return a clean JSON error if an unexpected database failure occurs."""
    logger.error("Unhandled database error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "A database error occurred while processing your request."},
    )


@app.get("/", tags=["System Health"], summary="API Welcome Message")
def read_root() -> dict[str, str]:
    """Return basic API metadata and helpful documentation links."""
    return {
        "message": f"Welcome to {settings.APP_NAME}!",
        "docs": "/docs",
        "health": "/health",
    }


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System Health"],
    summary="Check System Health",
)
def health_check() -> HealthResponse | JSONResponse:
    """Verify database connectivity and check whether local Ollama is reachable."""
    db_ok, db_detail = check_database_connection()
    ollama_info = check_ollama_status()

    overall_status = "ok" if (db_ok and ollama_info["available"]) else "degraded"
    if not db_ok:
        overall_status = "error"

    payload = HealthResponse(
        status=overall_status,
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        database=DatabaseHealth(
            status="connected" if db_ok else "error",
            detail=db_detail,
        ),
        ollama=OllamaHealth(**ollama_info),
    )

    if not db_ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )

    return payload


@app.post(
    "/notes",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Notes Management"],
    summary="Create a New Note",
)
def create_note(note_in: NoteCreate, db: Session = Depends(get_db)) -> NoteResponse:
    """Create a note with a title and content and save it in SQLite."""
    return crud.create_note(db, note_in)


@app.get(
    "/notes",
    response_model=list[NoteResponse],
    tags=["Notes Management"],
    summary="Get All Notes",
)
def list_notes(
    skip: int = Query(0, ge=0, description="Number of notes to skip."),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of notes to return."),
    db: Session = Depends(get_db),
) -> list[NoteResponse]:
    """Retrieve all saved notes from the database (newest first)."""
    return crud.get_notes(db, skip=skip, limit=limit)


@app.get(
    "/notes/{note_id}",
    response_model=NoteResponse,
    tags=["Notes Management"],
    summary="Get a Note by ID",
    responses={404: {"description": "Note not found"}},
)
def get_note(note_id: int, db: Session = Depends(get_db)) -> NoteResponse:
    """Retrieve a single note using its unique ID."""
    note = crud.get_note_by_id(db, note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Note with ID {note_id} not found.",
        )
    return note


@app.put(
    "/notes/{note_id}",
    response_model=NoteResponse,
    tags=["Notes Management"],
    summary="Update an Existing Note",
    responses={404: {"description": "Note not found"}},
)
def update_note(
    note_id: int,
    note_in: NoteUpdate,
    db: Session = Depends(get_db),
) -> NoteResponse:
    """Update the title and content of an existing note."""
    note = crud.get_note_by_id(db, note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Note with ID {note_id} not found.",
        )
    return crud.update_note(db, note, note_in)


@app.delete(
    "/notes/{note_id}",
    response_model=DeleteNoteResponse,
    tags=["Notes Management"],
    summary="Delete a Note",
    responses={404: {"description": "Note not found"}},
)
def delete_note(note_id: int, db: Session = Depends(get_db)) -> DeleteNoteResponse:
    """Delete an existing note by its ID."""
    note = crud.get_note_by_id(db, note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Note with ID {note_id} not found.",
        )
    crud.delete_note(db, note)
    return DeleteNoteResponse(
        message=f"Note with ID {note_id} deleted successfully.",
        deleted_id=note_id,
    )


@app.post(
    "/ai/ask",
    response_model=AIAskResponse,
    tags=["AI Assistant"],
    summary="Ask the Local AI Model",
    responses={
        502: {"description": "Ollama returned an invalid or error response"},
        503: {"description": "Ollama is not running or the configured model is missing"},
        504: {"description": "Ollama timed out while generating an answer"},
    },
)
def ask_ai(payload: AIAskRequest, db: Session = Depends(get_db)) -> AIAskResponse:
    """Send a question to the local Ollama model and save the Q&A pair in SQLite."""
    try:
        answer = ask_ollama(payload.question)
    except OllamaConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except OllamaModelNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except OllamaTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except OllamaResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    saved_record = crud.create_ai_history(db, question=payload.question, answer=answer)
    return AIAskResponse(
        id=saved_record.id,
        question=saved_record.question,
        answer=saved_record.answer,
        model=settings.OLLAMA_MODEL,
        created_at=saved_record.created_at,
    )


@app.get(
    "/ai/history",
    response_model=list[AIHistoryResponse],
    tags=["AI Assistant"],
    summary="Get AI Conversation History",
)
def get_ai_history(
    skip: int = Query(0, ge=0, description="Number of history records to skip."),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of records to return."),
    db: Session = Depends(get_db),
) -> list[AIHistoryResponse]:
    """Retrieve previously saved AI questions and answers (newest first)."""
    return crud.get_ai_history(db, skip=skip, limit=limit)
