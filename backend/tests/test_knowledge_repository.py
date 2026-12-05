from unittest.mock import MagicMock

import pytest

from backend.app.audit.models import AuditContext
from backend.app.database.knowledge_repository import (
    insert_knowledge_chunks,
    insert_knowledge_document,
)


@pytest.fixture
def audit_context() -> AuditContext:
    return AuditContext(actor_id=777, executed_by=None, session_id=None)


def test_insert_knowledge_document_includes_creation_audit(
    audit_context: AuditContext,
) -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = ("doc-123",)
    document = {
        "title": "Test policy",
        "document_type": "policy",
        "source": "Urban Aanchol",
        "source_url": None,
        "language": "en",
        "status": "Active",
        "priority": 100,
        "effective_from": None,
        "effective_to": None,
        "metadata": {"scope": "test"},
    }

    document_id = insert_knowledge_document(
        connection,
        document,
        audit_context=audit_context,
    )

    assert document_id == "doc-123"
    sql, parameters = cursor.execute.call_args.args
    assert "created_by" in sql
    assert "created_executed_by" in sql
    assert "created_session_id" in sql
    assert parameters["created_by"] == 777
    assert parameters["created_executed_by"] is None
    assert parameters["created_session_id"] is None


def test_insert_knowledge_chunks_includes_creation_and_update_audit(
    audit_context: AuditContext,
) -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    chunks = [
        {
            "chunk_text": "Ordering policy text",
            "chunk_index": 0,
            "section_title": "Ordering",
            "content_type": "policy",
            "language": "en",
            "token_count": 3,
            "metadata": {},
        }
    ]

    count = insert_knowledge_chunks(
        connection,
        "doc-123",
        chunks,
        audit_context=audit_context,
    )

    assert count == 1
    sql, parameters = cursor.execute.call_args.args
    assert "created_by" in sql
    assert "created_executed_by" in sql
    assert "created_session_id" in sql
    assert "updated_by = %(updated_by)s" in sql
    assert "updated_executed_by = %(updated_executed_by)s" in sql
    assert "updated_session_id = %(updated_session_id)s" in sql
    assert "updated_at = CURRENT_TIMESTAMP" in sql
    assert parameters["created_by"] == 777
    assert parameters["updated_by"] == 777
    assert parameters["updated_executed_by"] is None
    assert parameters["updated_session_id"] is None


def test_knowledge_repository_requires_audit_context() -> None:
    connection = MagicMock()

    with pytest.raises(TypeError, match="audit_context"):
        insert_knowledge_document(connection, {}, audit_context=None)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="audit_context"):
        insert_knowledge_chunks(
            connection,
            "doc-123",
            [],
            audit_context=None,  # type: ignore[arg-type]
        )
