-- TAGS Localization Platform 1.0 / schema v2
-- Requires users(id), pgcrypto and pg_trgm.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS locales (
  code text PRIMARY KEY,
  display_name text NOT NULL,
  native_name text NOT NULL,
  direction text NOT NULL DEFAULT 'ltr' CHECK (direction IN ('ltr','rtl')),
  enabled boolean NOT NULL DEFAULT true,
  is_default boolean NOT NULL DEFAULT false,
  fallback_locale_code text REFERENCES locales(code),
  date_locale text,
  number_locale text,
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_locales_one_default
ON locales(is_default) WHERE is_default = true;

CREATE TABLE IF NOT EXISTS translation_keys (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  key text NOT NULL UNIQUE,
  namespace text NOT NULL,
  source_locale_code text NOT NULL REFERENCES locales(code),
  source_text text NOT NULL,
  source_hash text NOT NULL,
  description text,
  context text,
  message_format text NOT NULL DEFAULT 'plain'
    CHECK (message_format IN ('plain','icu','rich')),
  placeholder_schema jsonb NOT NULL DEFAULT '{}'::jsonb,
  required boolean NOT NULL DEFAULT true,
  deprecated_at timestamptz,
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_translation_keys_namespace
ON translation_keys(namespace) WHERE deprecated_at IS NULL;

CREATE TABLE IF NOT EXISTS translation_values (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  translation_key_id uuid NOT NULL REFERENCES translation_keys(id) ON DELETE CASCADE,
  locale_code text NOT NULL REFERENCES locales(code),
  value jsonb NOT NULL,
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft','in_review','published','stale')),
  source_hash text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  updated_by uuid REFERENCES users(id),
  reviewed_by uuid REFERENCES users(id),
  published_by uuid REFERENCES users(id),
  updated_at timestamptz NOT NULL DEFAULT now(),
  reviewed_at timestamptz,
  published_at timestamptz,
  UNIQUE(translation_key_id, locale_code)
);

CREATE INDEX IF NOT EXISTS idx_translation_values_locale_status
ON translation_values(locale_code, status);

CREATE TABLE IF NOT EXISTS translation_value_versions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  translation_value_id uuid NOT NULL REFERENCES translation_values(id) ON DELETE CASCADE,
  version bigint NOT NULL,
  previous_value jsonb,
  new_value jsonb NOT NULL,
  previous_status text,
  new_status text NOT NULL,
  changed_by uuid REFERENCES users(id),
  reason text,
  changed_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(translation_value_id, version)
);

CREATE TABLE IF NOT EXISTS translation_releases (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  release_code text NOT NULL UNIQUE,
  locale_code text REFERENCES locales(code),
  namespace text,
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft','approved','published','failed','superseded')),
  catalog_hash text,
  bundle_hash text,
  bundle_path text,
  base_release_id uuid REFERENCES translation_releases(id),
  created_by uuid REFERENCES users(id),
  approved_by uuid REFERENCES users(id),
  published_by uuid REFERENCES users(id),
  failed_by uuid REFERENCES users(id),
  failure_reason text,
  created_at timestamptz NOT NULL DEFAULT now(),
  approved_at timestamptz,
  published_at timestamptz,
  failed_at timestamptz,
  frozen_at timestamptz
);

CREATE TABLE IF NOT EXISTS translation_release_items (
  release_id uuid NOT NULL REFERENCES translation_releases(id) ON DELETE CASCADE,
  translation_value_id uuid NOT NULL REFERENCES translation_values(id),
  translation_value_version bigint NOT NULL,
  PRIMARY KEY(release_id, translation_value_id)
);

CREATE TABLE IF NOT EXISTS user_locale_preferences (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  interface_locale_code text NOT NULL REFERENCES locales(code),
  content_locale_codes jsonb NOT NULL DEFAULT '[]'::jsonb,
  timezone text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS notification_message_snapshots (
  notification_id uuid PRIMARY KEY REFERENCES notifications(id) ON DELETE CASCADE,
  locale_code text NOT NULL REFERENCES locales(code),
  translation_release_code text,
  message_key text NOT NULL,
  message_params jsonb NOT NULL DEFAULT '{}'::jsonb,
  rendered_subject text,
  rendered_body text,
  rendered_at timestamptz NOT NULL DEFAULT now()
);

-- Content translations remain separate from UI translations.
CREATE TABLE IF NOT EXISTS publication_translations (
  publication_id uuid NOT NULL REFERENCES publications(id) ON DELETE CASCADE,
  locale_code text NOT NULL REFERENCES locales(code),
  text text NOT NULL,
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft','in_review','published','stale')),
  translation_type text NOT NULL DEFAULT 'human'
    CHECK (translation_type IN ('human','machine','machine_reviewed')),
  source_publication_version bigint NOT NULL,
  translated_by uuid REFERENCES users(id),
  reviewed_by uuid REFERENCES users(id),
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(publication_id, locale_code)
);


-- 1.0.4: immutable release workflow, edit-cycle enforcement and approval audit.
CREATE TABLE IF NOT EXISTS translation_release_audit (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  release_id uuid REFERENCES translation_releases(id) ON DELETE SET NULL,
  translation_value_id uuid REFERENCES translation_values(id) ON DELETE SET NULL,
  action text NOT NULL CHECK (action IN (
    'translation.value_changed',
    'translation.value_submitted',
    'translation.value_approved',
    'translation.release_edit_cycle_opened',
    'translation.release_created',
    'translation.release_approved',
    'translation.release_published',
    'translation.release_failed',
    'translation.release_superseded'
  )),
  actor_user_id uuid NOT NULL REFERENCES users(id),
  before_state jsonb,
  after_state jsonb,
  reason text,
  occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_translation_release_audit_release
ON translation_release_audit(release_id, occurred_at DESC);


-- Published releases are immutable snapshots. A new release must be created
-- for any later change.


-- 1.0.5: automatic stale propagation and localization search indexes.
CREATE OR REPLACE FUNCTION tags_i18n_mark_values_stale()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF NEW.source_hash IS DISTINCT FROM OLD.source_hash THEN
    UPDATE translation_values
       SET status = 'stale',
           updated_at = now()
     WHERE translation_key_id = NEW.id
       AND locale_code <> NEW.source_locale_code;
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_translation_key_source_stale ON translation_keys;
CREATE TRIGGER trg_translation_key_source_stale
AFTER UPDATE OF source_text, source_hash ON translation_keys
FOR EACH ROW
EXECUTE FUNCTION tags_i18n_mark_values_stale();

CREATE INDEX IF NOT EXISTS idx_translation_keys_source_trgm
ON translation_keys USING gin (source_text gin_trgm_ops)
WHERE deprecated_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_translation_values_value_trgm
ON translation_values USING gin ((value::text) gin_trgm_ops);

CREATE INDEX IF NOT EXISTS idx_translation_values_source_hash
ON translation_values(translation_key_id, source_hash);
