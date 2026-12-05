from unittest.mock import MagicMock

import pytest

from backend.app.audit.models import AuditContext
from backend.app.database.media_repository import insert_product_media


@pytest.fixture
def audit_context() -> AuditContext:
    return AuditContext(actor_id=9001, executed_by=None, session_id=None)


def test_media_assets_and_product_media_inserts_include_creation_audit(
    audit_context: AuditContext,
) -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (501,)
    cursor.rowcount = 1

    counts = insert_product_media(
        connection,
        [
            {
                "product_id": "UA-MEDIA-001",
                "image_url": "https://example.com/saree.jpg",
                "video_url": "https://example.com/saree.mp4",
            }
        ],
        audit_context=audit_context,
    )

    assert counts == {"images": 1, "videos": 1, "links": 2}
    assert cursor.execute.call_count == 4

    image_asset_sql, image_asset_params = cursor.execute.call_args_list[0].args
    image_link_sql, image_link_params = cursor.execute.call_args_list[1].args
    video_asset_sql, video_asset_params = cursor.execute.call_args_list[2].args
    video_link_sql, video_link_params = cursor.execute.call_args_list[3].args

    for sql in (image_asset_sql, image_link_sql, video_asset_sql, video_link_sql):
        assert "created_by" in sql
        assert "created_executed_by" in sql
        assert "created_session_id" in sql

    assert image_asset_params[-3:] == (9001, None, None)
    assert image_link_params[-3:] == (9001, None, None)
    assert video_asset_params[-3:] == (9001, None, None)
    assert video_link_params[-3:] == (9001, None, None)

    assert "ON CONFLICT" in image_link_sql
    assert "DO NOTHING" in image_link_sql
    assert "ON CONFLICT" in video_link_sql
    assert "DO NOTHING" in video_link_sql


def test_products_without_media_do_not_execute_sql(
    audit_context: AuditContext,
) -> None:
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value

    counts = insert_product_media(
        connection,
        [{"product_id": "UA-MEDIA-002", "image_url": None, "video_url": ""}],
        audit_context=audit_context,
    )

    assert counts == {"images": 0, "videos": 0, "links": 0}
    cursor.execute.assert_not_called()


def test_repository_requires_audit_context() -> None:
    connection = MagicMock()

    with pytest.raises(TypeError, match="audit_context must be an AuditContext"):
        insert_product_media(connection, [], audit_context=None)  # type: ignore[arg-type]
