-- Migration 032: Add standard audit columns to existing business and knowledge tables.
--
-- Scope: 21 approved in-scope tables from audit-column gap register v1.3.
-- Exceptions intentionally unchanged:
--   product_embeddings, knowledge_chunk_embeddings, order_idempotency.
-- Historical migrations 001-031 are not modified.
--
-- Existing rows receive CURRENT_TIMESTAMP for newly added timestamp columns.
-- This represents migration time, not the original historical event time.
-- Actor, execution and session references remain nullable for bootstrap/legacy rows.
-- updated_at is maintained by application code; no database trigger is introduced.
-- The migration runner manages the transaction; do not add BEGIN/COMMIT.

-- ---------------------------------------------------------------------------
-- 1. Add only the columns missing from each approved table.
-- ---------------------------------------------------------------------------

ALTER TABLE products
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE product_occasions
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE product_styles
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE product_moods
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE product_tags
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE media_assets
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE product_media
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE knowledge_documents
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE knowledge_chunks
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE knowledge_entities
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE knowledge_entity_relations
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE knowledge_document_entities
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE knowledge_chunk_entities
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE product_holds
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT,
    ADD COLUMN attribute1 VARCHAR(255),
    ADD COLUMN attribute2 VARCHAR(255),
    ADD COLUMN attribute3 VARCHAR(255),
    ADD COLUMN attribute4 VARCHAR(255),
    ADD COLUMN attribute5 VARCHAR(255);

ALTER TABLE customers
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT;

ALTER TABLE orders
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT;

ALTER TABLE order_items
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT;

ALTER TABLE shipments
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT;

ALTER TABLE shipment_items
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT;

ALTER TABLE payments
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT;

ALTER TABLE payment_allocations
    ADD COLUMN created_by BIGINT,
    ADD COLUMN created_executed_by BIGINT,
    ADD COLUMN created_session_id BIGINT,
    ADD COLUMN updated_by BIGINT,
    ADD COLUMN updated_executed_by BIGINT,
    ADD COLUMN updated_session_id BIGINT;

-- ---------------------------------------------------------------------------
-- 2. Add audit foreign keys.
-- All audit reference columns are nullable and use ON DELETE RESTRICT.
-- ---------------------------------------------------------------------------

ALTER TABLE products
    ADD CONSTRAINT products_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT products_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT products_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT products_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT products_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT products_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE product_occasions
    ADD CONSTRAINT product_occasions_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_occasions_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_occasions_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_occasions_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_occasions_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_occasions_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE product_styles
    ADD CONSTRAINT product_styles_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_styles_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_styles_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_styles_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_styles_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_styles_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE product_moods
    ADD CONSTRAINT product_moods_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_moods_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_moods_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_moods_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_moods_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_moods_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE product_tags
    ADD CONSTRAINT product_tags_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_tags_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_tags_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_tags_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_tags_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_tags_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE media_assets
    ADD CONSTRAINT media_assets_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT media_assets_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT media_assets_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT media_assets_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT media_assets_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT media_assets_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE product_media
    ADD CONSTRAINT product_media_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_media_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_media_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_media_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_media_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_media_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE knowledge_documents
    ADD CONSTRAINT knowledge_documents_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_documents_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_documents_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_documents_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_documents_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_documents_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE knowledge_chunks
    ADD CONSTRAINT knowledge_chunks_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunks_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunks_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunks_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunks_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunks_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE knowledge_entities
    ADD CONSTRAINT knowledge_entities_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entities_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entities_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entities_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entities_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entities_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE knowledge_entity_relations
    ADD CONSTRAINT knowledge_entity_relations_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entity_relations_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entity_relations_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entity_relations_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entity_relations_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_entity_relations_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE knowledge_document_entities
    ADD CONSTRAINT knowledge_document_entities_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_document_entities_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_document_entities_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_document_entities_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_document_entities_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_document_entities_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE knowledge_chunk_entities
    ADD CONSTRAINT knowledge_chunk_entities_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunk_entities_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunk_entities_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunk_entities_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunk_entities_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT knowledge_chunk_entities_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE product_holds
    ADD CONSTRAINT product_holds_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_holds_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_holds_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_holds_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_holds_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT product_holds_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE customers
    ADD CONSTRAINT customers_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT customers_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT customers_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT customers_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT customers_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT customers_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE orders
    ADD CONSTRAINT orders_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT orders_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT orders_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT orders_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT orders_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT orders_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE order_items
    ADD CONSTRAINT order_items_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT order_items_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT order_items_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT order_items_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT order_items_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT order_items_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE shipments
    ADD CONSTRAINT shipments_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipments_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipments_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipments_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipments_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipments_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE shipment_items
    ADD CONSTRAINT shipment_items_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipment_items_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipment_items_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipment_items_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipment_items_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT shipment_items_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE payments
    ADD CONSTRAINT payments_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payments_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payments_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payments_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payments_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payments_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

ALTER TABLE payment_allocations
    ADD CONSTRAINT payment_allocations_created_by_fkey FOREIGN KEY (created_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payment_allocations_created_executed_by_fkey FOREIGN KEY (created_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payment_allocations_created_session_id_fkey FOREIGN KEY (created_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payment_allocations_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES audit_actors(actor_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payment_allocations_updated_executed_by_fkey FOREIGN KEY (updated_executed_by) REFERENCES app_users(user_id) ON DELETE RESTRICT,
    ADD CONSTRAINT payment_allocations_updated_session_id_fkey FOREIGN KEY (updated_session_id) REFERENCES app_sessions(session_id) ON DELETE RESTRICT;

-- End of migration 032.
