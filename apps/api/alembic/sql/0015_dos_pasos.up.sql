-- Verificación en dos pasos (códigos de una app autenticadora, TOTP).
--   totp_secreto      secreto CIFRADO por la API (Fernet); NULL = no configurada
--   totp_activado_at  desde cuándo está activa; NULL = inactiva
--   codigos_respaldo  SHA-256 de los códigos de respaldo que quedan sin usar
ALTER TABLE users
  ADD COLUMN totp_secreto     text,
  ADD COLUMN totp_activado_at timestamptz,
  ADD COLUMN codigos_respaldo text[] NOT NULL DEFAULT '{}';

ALTER TABLE users ADD CONSTRAINT users_totp_coherente
  CHECK (totp_activado_at IS NULL OR totp_secreto IS NOT NULL);
