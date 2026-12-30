"""Pytest tests for CRUD endpoints, health checks, and mocked local AI integration."""

from collections.abc import Generator
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai_service import (
    OllamaConnectionError,
    OllamaModelNotFoundError,
    OllamaResponseError,
    OllamaTimeoutError,
)
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def test_db_session(tmp_path) -> Generator[Session, None, None]:
    """Create an isolated temporary SQLite database for each test."""
    test_db_file = tmp_path / "test_database.db"
    test_engine = create_engine(
        f"sqlite:///{test_db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(test_db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test database."""

    def override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = override_get_db
    with patch("app.main.init_db"):
        with TestClient(app) as test_client:
            yield test_client
    app.dependency_overrides.clear()


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "docs" in data
    assert data["docs"] == "/docs"
    assert data["health"] == "/health"


def test_health_endpoint_with_ollama_available(client: TestClient) -> None:
    mock_ollama = {
        "available": True,
        "base_url": "http://127.0.0.1:11434",
        "configured_model": "llama3.2:1b",
        "model_available": True,
        "installed_models": ["llama3.2:1b"],
        "message": "Ollama is running and model 'llama3.2:1b' is ready.",
    }
    with (
        patch("app.main.check_database_connection", return_value=(True, "Database connection is healthy.")),
        patch("app.main.check_ollama_status", return_value=mock_ollama),
    ):
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "connected"
    assert body["ollama"]["available"] is True
    assert body["ollama"]["model_available"] is True


def test_health_endpoint_when_ollama_unavailable(client: TestClient) -> None:
    mock_ollama = {
        "available": False,
        "base_url": "http://127.0.0.1:11434",
        "configured_model": "llama3.2:1b",
        "model_available": False,
        "installed_models": [],
        "message": "Ollama is not running.",
    }
    with (
        patch("app.main.check_database_connection", return_value=(True, "Database connection is healthy.")),
        patch("app.main.check_ollama_status", return_value=mock_ollama),
    ):
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "connected"
    assert body["ollama"]["available"] is False


def test_create_note(client: TestClient) -> None:
    payload = {
        "title": "First Note",
        "content": "Testing note creation with FastAPI and SQLite.",
    }
    response = client.post("/notes", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert isinstance(data["id"], int)
    assert data["title"] == payload["title"]
    assert data["content"] == payload["content"]
    assert "created_at" in data
    assert "updated_at" in data


def test_get_all_notes(client: TestClient) -> None:
    client.post("/notes", json={"title": "Note 1", "content": "Content 1"})
    client.post("/notes", json={"title": "Note 2", "content": "Content 2"})

    response = client.get("/notes")
    assert response.status_code == 200
    notes = response.json()
    assert len(notes) == 2
    assert notes[0]["title"] == "Note 2"
    assert notes[1]["title"] == "Note 1"


def test_get_note_by_id(client: TestClient) -> None:
    created = client.post(
        "/notes",
        json={"title": "Specific Note", "content": "Read by ID"},
    ).json()

    response = client.get(f"/notes/{created['id']}")
    assert response.status_code == 200
    assert response.json()["title"] == "Specific Note"
    assert response.json()["content"] == "Read by ID"


def test_update_note(client: TestClient) -> None:
    created = client.post(
        "/notes",
        json={"title": "Old Title", "content": "Old Content"},
    ).json()

    update_payload = {"title": "New Title", "content": "New Content"}
    response = client.put(f"/notes/{created['id']}", json=update_payload)
    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == created["id"]
    assert updated["title"] == "New Title"
    assert updated["content"] == "New Content"

    # Confirm update persisted
    fetched = client.get(f"/notes/{created['id']}").json()
    assert fetched["title"] == "New Title"
    assert fetched["content"] == "New Content"


def test_delete_note(client: TestClient) -> None:
    created = client.post(
        "/notes",
        json={"title": "Temporary Note", "content": "To be deleted"},
    ).json()

    delete_response = client.delete(f"/notes/{created['id']}")
    assert delete_response.status_code == 200
    assert delete_response.json()["deleted_id"] == created["id"]

    # Confirm note no longer exists
    get_response = client.get(f"/notes/{created['id']}")
    assert get_response.status_code == 404


def test_invalid_note_id(client: TestClient) -> None:
    assert client.get("/notes/9999").status_code == 404
    assert (
        client.put("/notes/9999", json={"title": "Valid", "content": "Valid"}).status_code == 404
    )
    assert client.delete("/notes/9999").status_code == 404

    # Non-integer ID should fail Pydantic path validation
    assert client.get("/notes/not-an-id").status_code == 422


def test_invalid_note_input(client: TestClient) -> None:
    # Missing required content field
    assert client.post("/notes", json={"title": "Only Title"}).status_code == 422
    # Empty title
    assert client.post("/notes", json={"title": "", "content": "Some content"}).status_code == 422
    # Whitespace-only content
    assert client.post("/notes", json={"title": "Title", "content": "   "}).status_code == 422


def test_ai_ask_success_and_history_saved(client: TestClient) -> None:
    mock_answer = "Python is a high-level, interpreted programming language."
    with patch("app.main.ask_ollama", return_value=mock_answer) as mock_call:
        ask_response = client.post("/ai/ask", json={"question": "What is Python?"})

    mock_call.assert_called_once_with("What is Python?")
    assert ask_response.status_code == 200
    body = ask_response.json()
    assert body["question"] == "What is Python?"
    assert body["answer"] == mock_answer
    assert "id" in body
    assert "model" in body

    history_response = client.get("/ai/history")
    assert history_response.status_code == 200
    history = history_response.json()
    assert len(history) == 1
    assert history[0]["question"] == "What is Python?"
    assert history[0]["answer"] == mock_answer


def test_ai_ask_invalid_input(client: TestClient) -> None:
    assert client.post("/ai/ask", json={"question": "   "}).status_code == 422
    assert client.post("/ai/ask", json={}).status_code == 422


def test_ai_ask_ollama_connection_error(client: TestClient) -> None:
    with patch(
        "app.main.ask_ollama",
        side_effect=OllamaConnectionError("Could not connect to Ollama."),
    ):
        response = client.post("/ai/ask", json={"question": "Hello?"})

    assert response.status_code == 503
    assert "Ollama" in response.json()["detail"]


def test_ai_ask_ollama_model_missing(client: TestClient) -> None:
    with patch(
        "app.main.ask_ollama",
        side_effect=OllamaModelNotFoundError("Model 'llama3.2:1b' is not available."),
    ):
        response = client.post("/ai/ask", json={"question": "Hello?"})

    assert response.status_code == 503
    assert "llama3.2:1b" in response.json()["detail"]


def test_ai_ask_ollama_timeout(client: TestClient) -> None:
    with patch(
        "app.main.ask_ollama",
        side_effect=OllamaTimeoutError("Ollama did not respond within 120 seconds."),
    ):
        response = client.post("/ai/ask", json={"question": "Explain relativity."})

    assert response.status_code == 504
    assert "respond" in response.json()["detail"]


def test_ai_ask_ollama_response_error(client: TestClient) -> None:
    with patch(
        "app.main.ask_ollama",
        side_effect=OllamaResponseError("Ollama returned an empty answer."),
    ):
        response = client.post("/ai/ask", json={"question": "Explain HTTP."})

    assert response.status_code == 502
    assert "empty answer" in response.json()["detail"]


def test_database_persistence_across_sessions(tmp_path) -> None:
    """Confirm records survive closing one SQLAlchemy session and opening another."""
    db_file = tmp_path / "persist.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    from app import crud
    from app.schemas import NoteCreate

    with SessionFactory() as session1:
        created = crud.create_note(
            session1,
            NoteCreate(title="Persistent", content="Should still exist after reconnect."),
        )
        created_id = created.id

    with SessionFactory() as session2:
        fetched = crud.get_note_by_id(session2, created_id)
        assert fetched is not None
        assert fetched.title == "Persistent"
        assert fetched.content == "Should still exist after reconnect."

    engine.dispose()
