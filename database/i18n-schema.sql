-- Legacy compatibility schema. Canonical production schema: i18n-schema-v2.sql.
-- TAGS i18n schema v1 (legacy reference)
-- Requires users(id) from the TAGS core schema.

CREATE TABLE locales (
  code text PRIMARY KEY,
  name text NOT NULL,
  native_name text NOT NULL,
  direction text NOT NULL DEFAULT 'ltr' CHECK (direction IN ('ltr','rtl')),
  enabled boolean NOT NULL DEFAULT true,
  fallback_locale_code text REFERENCES locales(code),
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE translation_keys (
  key text PRIMARY KEY,
  source_locale_code text NOT NULL REFERENCES locales(code),
  source_text text NOT NULL,
  scope text NOT NULL CHECK (scope IN ('admin','public','shared','notification','error','email','system')),
  description text,
  placeholders jsonb NOT NULL DEFAULT '[]'::jsonb,
  rich_text boolean NOT NULL DEFAULT false,
  deprecated_at timestamptz,
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE translation_values (
  translation_key text NOT NULL REFERENCES translation_keys(key) ON DELETE CASCADE,
  locale_code text NOT NULL REFERENCES locales(code),
  value jsonb NOT NULL,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','reviewed','published')),
  version bigint NOT NULL DEFAULT 1,
  updated_by uuid REFERENCES users(id),
  reviewed_by uuid REFERENCES users(id),
  published_by uuid REFERENCES users(id),
  updated_at timestamptz NOT NULL DEFAULT now(),
  reviewed_at timestamptz,
  published_at timestamptz,
  PRIMARY KEY (translation_key, locale_code)
);

CREATE TABLE translation_revisions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  translation_key text NOT NULL,
  locale_code text NOT NULL,
  value jsonb NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL,
  actor_user_id uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE user_locale_preferences (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  interface_locale_code text NOT NULL REFERENCES locales(code),
  content_locale_codes jsonb NOT NULL DEFAULT '[]'::jsonb,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_translation_values_locale_status ON translation_values(locale_code,status);
CREATE INDEX idx_translation_keys_scope ON translation_keys(scope) WHERE deprecated_at IS NULL;
