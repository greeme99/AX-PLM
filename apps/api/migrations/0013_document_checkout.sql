BEGIN;

-- 문서 리비전 체크아웃 잠금. 잠금은 내용이 아니므로 revision.version(ETag)을 올리지 않는다.
ALTER TABLE document_revisions
    ADD COLUMN IF NOT EXISTS checked_out_by varchar(200),
    ADD COLUMN IF NOT EXISTS checked_out_at timestamptz,
    ADD COLUMN IF NOT EXISTS checkout_expires_at timestamptz;

INSERT INTO schema_migrations(version) VALUES ('0013_document_checkout');

COMMIT;
