-- Postgres no permite quitar un valor de un ENUM: se borran los audios y se recrea el tipo.
DELETE FROM document_chunks WHERE document_id IN (SELECT id FROM documents WHERE mime_type LIKE 'audio/%');
DELETE FROM document_pages WHERE document_id IN (SELECT id FROM documents WHERE mime_type LIKE 'audio/%');
UPDATE documents SET deleted_at = now() WHERE mime_type LIKE 'audio/%' AND deleted_at IS NULL;
ALTER TYPE extraction_method RENAME TO extraction_method_old;
CREATE TYPE extraction_method AS ENUM ('NATIVE', 'OCR');
ALTER TABLE document_pages
  ALTER COLUMN extraction_method TYPE extraction_method USING extraction_method::text::extraction_method;
DROP TYPE extraction_method_old;
