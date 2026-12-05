from unittest.mock import MagicMock

from backend.app.audit.models import AuditContext
from backend.app.database.product_attributes_repository import insert_product_attributes


def test_new_product_attributes_include_creation_audit_context() -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.rowcount = 1
    audit_context = AuditContext(actor_id=101, executed_by=202, session_id=303)
    products = [
        {
            "product_id": "UA-TEST-001",
            "occasion": ["Wedding"],
            "style": ["Traditional"],
            "mood": ["Festive"],
            "tags": ["Handloom"],
        }
    ]

    counts = insert_product_attributes(
        connection, products, audit_context=audit_context
    )

    assert counts == {"occasions": 1, "styles": 1, "moods": 1, "tags": 1}
    assert cursor.execute.call_count == 4
    for call in cursor.execute.call_args_list:
        sql, parameters = call.args
        assert "created_by" in sql
        assert "created_executed_by" in sql
        assert "created_session_id" in sql
        assert parameters[2:] == (101, 202, 303)
        assert "ON CONFLICT" in sql
        assert "DO NOTHING" in sql


def test_existing_product_attributes_are_not_updated() -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.rowcount = 0

    counts = insert_product_attributes(
        connection,
        [{"product_id": "UA-TEST-001", "occasion": ["Wedding"]}],
        audit_context=AuditContext(actor_id=101, executed_by=None, session_id=None),
    )

    assert counts["occasions"] == 0
    assert "DO NOTHING" in cursor.execute.call_args.args[0]


def test_empty_attributes_do_not_execute_sql() -> None:
    connection = MagicMock()

    counts = insert_product_attributes(
        connection,
        [{"product_id": "UA-TEST-001"}],
        audit_context=AuditContext(actor_id=101, executed_by=None, session_id=None),
    )

    assert counts == {"occasions": 0, "styles": 0, "moods": 0, "tags": 0}
    connection.cursor.return_value.__enter__.return_value.execute.assert_not_called()
