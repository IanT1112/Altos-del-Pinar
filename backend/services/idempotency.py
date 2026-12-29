"""Inserciones atómicas: la restricción UNIQUE decide, no un SELECT previo."""
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session


def insert_once(session: Session, model, unique: list[str], **valores) -> bool:
    """INSERT ... ON CONFLICT DO NOTHING. True solo para quien insertó la fila."""
    stmt = insert(model).values(**valores).on_conflict_do_nothing(index_elements=unique)
    return session.execute(stmt).rowcount == 1
