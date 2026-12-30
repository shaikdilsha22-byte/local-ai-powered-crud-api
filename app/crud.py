"""Database CRUD helper functions for Notes and AI History."""

from sqlalchemy.orm import Session

from app.models import AIHistory, Note, utc_now
from app.schemas import NoteCreate, NoteUpdate


def create_note(db: Session, note_in: NoteCreate) -> Note:
    """Create and persist a new note."""
    note = Note(title=note_in.title, content=note_in.content)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def get_notes(db: Session, skip: int = 0, limit: int = 100) -> list[Note]:
    """Return a paginated list of notes ordered from newest to oldest."""
    return (
        db.query(Note)
        .order_by(Note.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_note_by_id(db: Session, note_id: int) -> Note | None:
    """Return a single note by its primary key, or None if not found."""
    return db.query(Note).filter(Note.id == note_id).first()


def update_note(db: Session, note: Note, note_in: NoteUpdate) -> Note:
    """Update an existing note's title, content, and updated_at timestamp."""
    note.title = note_in.title
    note.content = note_in.content
    note.updated_at = utc_now()
    db.commit()
    db.refresh(note)
    return note


def delete_note(db: Session, note: Note) -> None:
    """Delete an existing note from the database."""
    db.delete(note)
    db.commit()


def create_ai_history(db: Session, question: str, answer: str) -> AIHistory:
    """Save an AI question and its generated answer to the ai_history table."""
    record = AIHistory(question=question, answer=answer)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_ai_history(db: Session, skip: int = 0, limit: int = 100) -> list[AIHistory]:
    """Return saved AI Q&A history ordered from newest to oldest."""
    return (
        db.query(AIHistory)
        .order_by(AIHistory.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
