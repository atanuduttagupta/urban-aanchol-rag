from collections.abc import Iterable

from psycopg import Connection

from backend.app.audit.models import AuditContext


def insert_product_attributes(
    connection: Connection,
    products: Iterable[dict],
    *,
    audit_context: AuditContext,
) -> dict[str, int]:
    if not isinstance(audit_context, AuditContext):
        raise TypeError("audit_context must be an AuditContext instance")

    counts = {"occasions": 0, "styles": 0, "moods": 0, "tags": 0}
    attribute_definitions = (
        ("occasion", "product_occasions", "occasion", "occasions"),
        ("style", "product_styles", "style", "styles"),
        ("mood", "product_moods", "mood", "moods"),
        ("tags", "product_tags", "tag", "tags"),
    )

    with connection.cursor() as cursor:
        for product in products:
            product_id = product["product_id"]
            for source_key, table_name, value_column, count_key in attribute_definitions:
                for value in product.get(source_key, []):
                    cursor.execute(
                        f"""
                        INSERT INTO {table_name} (
                            product_id, {value_column},
                            created_by, created_executed_by, created_session_id
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (product_id, {value_column}) DO NOTHING
                        """,
                        (
                            product_id,
                            value,
                            audit_context.actor_id,
                            audit_context.executed_by,
                            audit_context.session_id,
                        ),
                    )
                    counts[count_key] += cursor.rowcount
    return counts
