ALTER TABLE users DROP CONSTRAINT IF EXISTS users_totp_coherente;
ALTER TABLE users
  DROP COLUMN IF EXISTS codigos_respaldo,
  DROP COLUMN IF EXISTS totp_activado_at,
  DROP COLUMN IF EXISTS totp_secreto;
