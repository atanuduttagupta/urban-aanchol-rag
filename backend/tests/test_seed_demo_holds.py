from unittest.mock import MagicMock, patch

from backend.app.database import seed_demo_holds


def _mock_connection():
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value

    cursor.fetchall.return_value = [
        ("UA-0016", 10, "Reserved"),
        ("UA-0017", 5, "Reserved"),
        ("UA-0018", 0, "Reserved"),
    ]
    cursor.fetchone.side_effect = [(0,), (101,), (102,)]
    return connection, cursor


@patch.object(seed_demo_holds, "get_database_connection")
@patch.object(seed_demo_holds, "AuditRepository")
def test_dry_run_does_not_insert_or_commit(
    audit_repository_class,
    get_connection,
):
    connection, cursor = _mock_connection()
    get_connection.return_value = connection
    audit_repository_class.return_value.get_active_system_actor_id.return_value = 7

    seed_demo_holds.seed_demo_holds()

    executed_sql = [
        call.args[0]
        for call in cursor.execute.call_args_list
    ]
    assert not any("INSERT INTO product_holds" in sql for sql in executed_sql)
    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()


@patch.object(seed_demo_holds, "get_database_connection")
@patch.object(seed_demo_holds, "AuditRepository")
def test_apply_inserts_holds_with_system_creation_attribution(
    audit_repository_class,
    get_connection,
):
    connection, cursor = _mock_connection()
    get_connection.return_value = connection
    audit_repository_class.return_value.get_active_system_actor_id.return_value = 7

    seed_demo_holds.seed_demo_holds(apply=True)

    insert_calls = [
        call
        for call in cursor.execute.call_args_list
        if "INSERT INTO product_holds" in call.args[0]
    ]

    assert len(insert_calls) == 2
    for call in insert_calls:
        sql, parameters = call.args
        assert "created_by" in sql
        assert "created_executed_by" in sql
        assert "created_session_id" in sql
        assert parameters[-3:] == (7, None, None)

    connection.commit.assert_called_once()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


@patch.object(seed_demo_holds, "get_database_connection")
@patch.object(seed_demo_holds, "AuditRepository")
def test_actor_lookup_failure_rolls_back_and_closes_connection(
    audit_repository_class,
    get_connection,
):
    connection, _ = _mock_connection()
    get_connection.return_value = connection
    audit_repository_class.return_value.get_active_system_actor_id.side_effect = (
        RuntimeError("SYSTEM actor unavailable")
    )

    try:
        seed_demo_holds.seed_demo_holds(apply=True)
    except RuntimeError as exc:
        assert str(exc) == "SYSTEM actor unavailable"
    else:
        raise AssertionError("Expected SYSTEM actor lookup to fail")

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()
