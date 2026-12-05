from collections.abc import Iterable

from psycopg import Connection
from psycopg.types.json import Jsonb

from backend.app.audit.models import AuditContext


def insert_product_media(
    connection: Connection,
    products: Iterable[dict],
    *,
    audit_context: AuditContext,
) -> dict[str, int]:
    if not isinstance(audit_context, AuditContext):
        raise TypeError("audit_context must be an AuditContext instance")

    counts = {
        "images": 0,
        "videos": 0,
        "links": 0,
    }

    with connection.cursor() as cursor:
        for product in products:
            product_id = product["product_id"]

            media_items = [
                ("image", product.get("image_url")),
                ("video", product.get("video_url")),
            ]

            for media_type, media_url in media_items:
                if not media_url:
                    continue

                cursor.execute(
                    """
                    INSERT INTO media_assets (
                        media_type,
                        media_url,
                        source,
                        status,
                        metadata,
                        created_by,
                        created_executed_by,
                        created_session_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING media_id
                    """,
                    (
                        media_type,
                        media_url,
                        "Excel Catalogue",
                        "Active",
                        Jsonb({}),
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                    ),
                )

                media_id = cursor.fetchone()[0]

                cursor.execute(
                    """
                    INSERT INTO product_media (
                        product_id,
                        media_id,
                        relationship_type,
                        sort_order,
                        created_by,
                        created_executed_by,
                        created_session_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (
                        product_id,
                        media_id,
                        relationship_type
                    ) DO NOTHING
                    """,
                    (
                        product_id,
                        media_id,
                        "primary",
                        1,
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                    ),
                )

                counts[f"{media_type}s"] += 1
                counts["links"] += cursor.rowcount

    return counts
