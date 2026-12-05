from unittest.mock import MagicMock

from backend.app.database import link_order_policy_graph


def test_policy_graph_writes_creation_and_update_audit(monkeypatch) -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = ("doc-123",)

    class FakeAuditRepository:
        def __init__(self, supplied_connection):
            assert supplied_connection is connection

        def get_active_system_actor_id(self):
            return 777

    monkeypatch.setattr(
        link_order_policy_graph,
        "get_database_connection",
        lambda: connection,
    )
    monkeypatch.setattr(
        link_order_policy_graph,
        "AuditRepository",
        FakeAuditRepository,
    )

    link_order_policy_graph.main()

    # One document lookup, five entity upserts and five document-entity links.
    assert cursor.execute.call_count == 11
    calls = cursor.execute.call_args_list
    entity_calls = calls[1:6]
    link_calls = calls[6:11]

    for call in entity_calls:
        sql, parameters = call.args
        assert "created_by" in sql
        assert "created_executed_by" in sql
        assert "created_session_id" in sql
        assert "updated_by = %s" in sql
        assert "updated_executed_by = %s" in sql
        assert "updated_session_id = %s" in sql
        assert parameters[3:] == (777, None, None, 777, None, None)

    for call in link_calls:
        sql, parameters = call.args
        assert "created_by" in sql
        assert "created_executed_by" in sql
        assert "created_session_id" in sql
        assert "DO NOTHING" in sql
        assert parameters[1:4] == (777, None, None)

    connection.commit.assert_called_once_with()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once_with()
