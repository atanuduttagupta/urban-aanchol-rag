from collections.abc import Iterable

from psycopg import Connection
from psycopg.types.json import Jsonb

from backend.app.audit.models import AuditContext


def insert_knowledge_document(
    connection: Connection,
    document: dict,
    *,
    audit_context: AuditContext,
) -> str:
    if not isinstance(audit_context, AuditContext):
        raise TypeError("audit_context must be an AuditContext instance")

    sql = """
        INSERT INTO knowledge_documents (
            title,
            document_type,
            source,
            source_url,
            language,
            status,
            priority,
            effective_from,
            effective_to,
            metadata,
            created_by,
            created_executed_by,
            created_session_id
        )
        VALUES (
            %(title)s,
            %(document_type)s,
            %(source)s,
            %(source_url)s,
            %(language)s,
            %(status)s,
            %(priority)s,
            %(effective_from)s,
            %(effective_to)s,
            %(metadata)s,
            %(created_by)s,
            %(created_executed_by)s,
            %(created_session_id)s
        )
        RETURNING document_id
    """

    document_data = document.copy()
    document_data["metadata"] = Jsonb(
        document_data.get("metadata", {})
    )
    document_data["created_by"] = audit_context.actor_id
    document_data["created_executed_by"] = audit_context.executed_by
    document_data["created_session_id"] = audit_context.session_id

    with connection.cursor() as cursor:
        cursor.execute(sql, document_data)
        return str(cursor.fetchone()[0])


def insert_knowledge_chunks(
    connection: Connection,
    document_id: str,
    chunks: Iterable[dict],
    *,
    audit_context: AuditContext,
) -> int:
    if not isinstance(audit_context, AuditContext):
        raise TypeError("audit_context must be an AuditContext instance")

    sql = """
        INSERT INTO knowledge_chunks (
            document_id,
            chunk_text,
            chunk_index,
            section_title,
            content_type,
            language,
            token_count,
            metadata,
            created_by,
            created_executed_by,
            created_session_id
        )
        VALUES (
            %(document_id)s,
            %(chunk_text)s,
            %(chunk_index)s,
            %(section_title)s,
            %(content_type)s,
            %(language)s,
            %(token_count)s,
            %(metadata)s,
            %(created_by)s,
            %(created_executed_by)s,
            %(created_session_id)s
        )
        ON CONFLICT (document_id, chunk_index) DO UPDATE SET
            chunk_text = EXCLUDED.chunk_text,
            section_title = EXCLUDED.section_title,
            content_type = EXCLUDED.content_type,
            language = EXCLUDED.language,
            token_count = EXCLUDED.token_count,
            metadata = EXCLUDED.metadata,
            updated_at = CURRENT_TIMESTAMP,
            updated_by = %(updated_by)s,
            updated_executed_by = %(updated_executed_by)s,
            updated_session_id = %(updated_session_id)s
    """

    count = 0

    with connection.cursor() as cursor:
        for chunk in chunks:
            chunk_data = {
                "document_id": document_id,
                **chunk,
            }

            chunk_data["metadata"] = Jsonb(
                chunk_data.get("metadata", {})
            )
            chunk_data["created_by"] = audit_context.actor_id
            chunk_data["created_executed_by"] = audit_context.executed_by
            chunk_data["created_session_id"] = audit_context.session_id
            chunk_data["updated_by"] = audit_context.actor_id
            chunk_data["updated_executed_by"] = audit_context.executed_by
            chunk_data["updated_session_id"] = audit_context.session_id

            cursor.execute(sql, chunk_data)
            count += 1

    return count
