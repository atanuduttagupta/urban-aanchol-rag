from collections.abc import Iterable

from psycopg import Connection
from psycopg.types.json import Jsonb

from backend.app.audit.models import AuditContext


def insert_products(
    connection: Connection,
    products: Iterable[dict],
    *,
    audit_context: AuditContext,
) -> int:
    if not isinstance(audit_context, AuditContext):
        raise TypeError("audit_context must be an AuditContext instance")

    sql = """
        INSERT INTO products (
            product_id, product_name, category, brand, collection, fabric,
            colour, secondary_colour, pattern, border, price, availability,
            stock_quantity, description, product_url, remarks,
            additional_attributes, launch_date, created_at, updated_at,
            created_by, created_executed_by, created_session_id
        )
        VALUES (
            %(product_id)s, %(product_name)s, %(category)s, %(brand)s,
            %(collection)s, %(fabric)s, %(colour)s, %(secondary_colour)s,
            %(pattern)s, %(border)s, %(price)s, %(availability)s,
            %(stock_quantity)s, %(description)s, %(product_url)s,
            %(remarks)s, %(additional_attributes)s, %(launch_date)s,
            %(created_at)s, %(updated_at)s, %(created_by)s,
            %(created_executed_by)s, %(created_session_id)s
        )
        ON CONFLICT (product_id) DO UPDATE SET
            product_name = EXCLUDED.product_name,
            category = EXCLUDED.category,
            brand = EXCLUDED.brand,
            collection = EXCLUDED.collection,
            fabric = EXCLUDED.fabric,
            colour = EXCLUDED.colour,
            secondary_colour = EXCLUDED.secondary_colour,
            pattern = EXCLUDED.pattern,
            border = EXCLUDED.border,
            price = EXCLUDED.price,
            description = EXCLUDED.description,
            product_url = EXCLUDED.product_url,
            remarks = EXCLUDED.remarks,
            additional_attributes = EXCLUDED.additional_attributes,
            launch_date = EXCLUDED.launch_date,
            updated_at = EXCLUDED.updated_at,
            updated_by = %(updated_by)s,
            updated_executed_by = %(updated_executed_by)s,
            updated_session_id = %(updated_session_id)s
    """
    count = 0
    with connection.cursor() as cursor:
        for product in products:
            product_data = product.copy()
            product_data["additional_attributes"] = Jsonb(
                product_data["additional_attributes"]
            )
            product_data.update(
                {
                    "created_by": audit_context.actor_id,
                    "created_executed_by": audit_context.executed_by,
                    "created_session_id": audit_context.session_id,
                    "updated_by": audit_context.actor_id,
                    "updated_executed_by": audit_context.executed_by,
                    "updated_session_id": audit_context.session_id,
                }
            )
            cursor.execute(sql, product_data)
            count += 1
    return count
