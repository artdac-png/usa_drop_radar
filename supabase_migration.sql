-- Выполни этот SQL один раз в Supabase -> SQL Editor -> New query -> Run (можно безопасно запускать повторно)

-- 1. Новые колонки в tracked_items (минимум цены, наличие, все доступные размеры, отслеживаемые размеры)
ALTER TABLE tracked_items
  ADD COLUMN IF NOT EXISTS min_price TEXT,
  ADD COLUMN IF NOT EXISTS in_stock BOOLEAN DEFAULT TRUE,
  ADD COLUMN IF NOT EXISTS available_sizes JSONB DEFAULT '[]'::jsonb,
  ADD COLUMN IF NOT EXISTS target_sizes JSONB DEFAULT '[]'::jsonb;

-- 2. Ссылка, скидка, фото, цены в posted_deals (для /search, /stats, дайджеста, витрины и кнопки «➕ Отслеживать»)
ALTER TABLE posted_deals
  ADD COLUMN IF NOT EXISTS url TEXT,
  ADD COLUMN IF NOT EXISTS discount_pct INTEGER,
  ADD COLUMN IF NOT EXISTS image_url TEXT,
  ADD COLUMN IF NOT EXISTS orig_price TEXT;

-- Безопасно переводим posted_deals.price из numeric в TEXT (идемпотентно)
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'posted_deals'
      AND column_name = 'price'
      AND data_type <> 'text'
  ) THEN
    ALTER TABLE posted_deals
      ALTER COLUMN price TYPE TEXT
      USING CASE WHEN price IS NULL THEN NULL ELSE '$' || price::TEXT END;
  END IF;
END $$;

-- 3. Таблица личных алертов по ключевым словам (/alert)
CREATE TABLE IF NOT EXISTS user_alerts (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL,
  keyword TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(user_id, keyword)
);

-- 4. Таблица активных промокодов (переживают перезапуск бота и не дублируют уведомления)
CREATE TABLE IF NOT EXISTS active_promos (
  brand TEXT PRIMARY KEY,
  code TEXT NOT NULL,
  pct INTEGER,
  fixed DOUBLE PRECISION,
  fixed_cur TEXT,
  source TEXT,
  expires_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Таблица отправленных кросс-магазинных уведомлений по трекеру (переживают перезапуск бота и не дублируют карточки)
CREATE TABLE IF NOT EXISTS tracked_alt_alerts (
  dedup_key TEXT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  item_id BIGINT,
  price_usd DOUBLE PRECISION NOT NULL,
  notified_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6. Таблица дедупликации личного Tall-радара (M Tall / L Tall спортивные штаны <= $50)
CREATE TABLE IF NOT EXISTS personal_tall_deals (
  deal_key TEXT PRIMARY KEY,
  brand TEXT,
  title TEXT,
  url TEXT,
  price_usd DOUBLE PRECISION,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
