# 01 データモデル（SQLite・暗号化・マイグレーション）

作成日: 2026-11-29（JST）／ 前提: [00-overview.md](00-overview.md)

## 1. 方針

- DB は **SQLite 1 ファイル**（`%LOCALAPPDATA%\XAM\xam.sqlite3`）。`journal_mode=WAL`、`foreign_keys=ON`、`busy_timeout=5000`。書き込みはメインプロセスだけが行う（runner 子プロセスは DB を触らない。結果は制御チャネルで返す）。
- ベースの `profiles.json` は**ミラー**として残す。DB が正で、プロファイルを変えるたびに `ProfileRepository` が `profiles.json` を書き直す（ベースの `ProfileManager.save_profiles()` と同じ一時ファイル→置換の方式）。ベースの道具（cookie_tool など）がそのまま動く。
- プロファイルの**主キーは整数 ID**、ブラウザデータのフォルダ名は**プロファイル名**のまま（ベースの runner が名前でフォルダを決めるため。`runner.py` の `os.path.join(os.getcwd(), DATA_DIR, profile_name)`）。名前変更はベースの `update_profile` と同じくフォルダを移す。
- 時刻はすべて **UTC の ISO 8601 文字列**（`2026-11-29T00:35:00Z`）で保存し、画面では Asia/Tokyo（設定で変更可）で表示。
- 金額・トークン数などは整数。JSON は `TEXT`（`json_valid()` の CHECK 付き）。
- 秘密（auth_token、ct0、プロキシのパスワード、AI キー、Discord webhook URL、任意で X パスワード・2FA キー）は **`secrets` テーブルに暗号文だけ**を置く（4 節）。

## 2. ER 図

```mermaid
erDiagram
  folders ||--o{ groups : contains
  groups ||--o{ profiles : contains
  proxies ||--o{ profiles : "assigned to"
  proxy_groups ||--o{ proxies : contains
  profiles ||--|| x_accounts : has
  profiles ||--o{ profile_tags : tagged
  profiles ||--o{ profile_extensions : uses
  extensions ||--o{ profile_extensions : "loaded in"
  profiles ||--o{ posts : "posted by"
  posts ||--o{ post_media : attaches
  media ||--o{ post_media : "used in"
  posts ||--o| schedules : "scheduled as"
  posts ||--o{ posts : "thread child"
  template_groups ||--o{ templates : contains
  templates ||--o{ template_media : attaches
  media_groups ||--o{ media : contains
  random_rules ||--o{ posts : generates
  profiles ||--o{ random_rules : "posts for"
  profiles ||--o{ jobs : "runs on"
  jobs ||--o{ job_events : logs
  searches ||--o{ search_results : finds
  profiles ||--o{ searches : "reads with"
  profiles ||--o{ shadowban_checks : "checked / checker"
  profiles ||--o{ metric_snapshots : measures
  profiles ||--o{ follower_snapshots : measures
  imp_alerts }o--|| profiles : "owner (任意)"
  secrets }o--|| profiles : "belongs (任意)"
  ai_generations }o--|| ai_providers : uses
  notifications }o--o| jobs : "from"
```

## 3. テーブル定義

型は SQLite の型（`INTEGER`、`TEXT`、`REAL`、`BLOB`）。`ts` は ISO 8601 UTC 文字列。`bool` は `INTEGER CHECK(x IN (0,1))`。

### 3.1 メタ・設定

```sql
-- PRAGMA user_version でスキーマ版を持つ（6 節）
CREATE TABLE settings (
  key         TEXT PRIMARY KEY,               -- 'browser.max_visible', 'ui.theme' など（06/03 の各設定）
  value_json  TEXT NOT NULL CHECK (json_valid(value_json)),
  updated_at  TEXT NOT NULL
);

CREATE TABLE secrets (
  id          INTEGER PRIMARY KEY,
  owner_kind  TEXT NOT NULL CHECK (owner_kind IN ('profile','proxy','ai_provider','app')),
  owner_id    INTEGER,                         -- profile.id / proxy.id / ai_providers.id、app は NULL
  name        TEXT NOT NULL,                   -- 'auth_token','ct0','x_password','x_totp','proxy_password','api_key','discord_webhook','api_token'
  nonce       BLOB NOT NULL,                   -- 12 byte
  ciphertext  BLOB NOT NULL,                   -- AES-256-GCM（タグ込み）
  key_version INTEGER NOT NULL DEFAULT 1,      -- データ鍵の版（鍵の入れ替え用）
  updated_at  TEXT NOT NULL,
  UNIQUE (owner_kind, owner_id, name)
);
```

### 3.2 整理（フォルダ・グループ・タグ）

```sql
CREATE TABLE folders (
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
  color       TEXT,                            -- '#RRGGBB'
  memo        TEXT NOT NULL DEFAULT '',
  collapsed   INTEGER NOT NULL DEFAULT 0 CHECK (collapsed IN (0,1)),
  sort_order  INTEGER NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);

CREATE TABLE groups (
  id          INTEGER PRIMARY KEY,
  folder_id   INTEGER REFERENCES folders(id) ON DELETE SET NULL,   -- NULL = フォルダ無し
  name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
  color       TEXT,
  memo        TEXT NOT NULL DEFAULT '',
  collapsed   INTEGER NOT NULL DEFAULT 0 CHECK (collapsed IN (0,1)),
  sort_order  INTEGER NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE INDEX ix_groups_folder ON groups(folder_id, sort_order);
```

### 3.3 プロファイル・X アカウント

```sql
CREATE TABLE profiles (
  id             INTEGER PRIMARY KEY,
  name           TEXT NOT NULL UNIQUE COLLATE NOCASE,   -- ベースと同じ制約（validate_profile_name）
  engine         TEXT NOT NULL DEFAULT 'camoufox' CHECK (engine IN ('camoufox','chrome')),
  os_type        TEXT NOT NULL DEFAULT 'windows' CHECK (os_type IN ('windows','macos','linux')),
  timezone       TEXT,                         -- NULL = 出口 IP に従う（ベースと同じ）
  locale         TEXT,                         -- NULL = 出口 IP に従う
  proxy_id       INTEGER REFERENCES proxies(id) ON DELETE SET NULL,
  group_id       INTEGER REFERENCES groups(id) ON DELETE SET NULL,
  color          TEXT,
  memo           TEXT NOT NULL DEFAULT '',
  start_url      TEXT,                         -- 既定 https://x.com/home
  sort_order     INTEGER NOT NULL DEFAULT 0,
  pinned         INTEGER NOT NULL DEFAULT 0 CHECK (pinned IN (0,1)),   -- PRF-11 並び順固定
  muted          INTEGER NOT NULL DEFAULT 0 CHECK (muted IN (0,1)),    -- PRF-30
  adblock        INTEGER,                      -- NULL=全体設定に従う / 0 / 1（PRF-32）
  display_mode   TEXT,                         -- NULL=全体設定 / 'window' / 'dock'（PLT-11）
  last_opened_at TEXT,
  was_open_on_exit INTEGER NOT NULL DEFAULT 0, -- PRF-28
  deleted_at     TEXT,                         -- ゴミ箱（PRF-24）。NULL=有効
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);
CREATE INDEX ix_profiles_group   ON profiles(group_id, pinned DESC, sort_order);
CREATE INDEX ix_profiles_proxy   ON profiles(proxy_id);
CREATE INDEX ix_profiles_deleted ON profiles(deleted_at);

CREATE TABLE profile_tags (
  profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  tag         TEXT NOT NULL COLLATE NOCASE,
  PRIMARY KEY (profile_id, tag)
);
CREATE INDEX ix_profile_tags_tag ON profile_tags(tag);

CREATE TABLE x_accounts (
  profile_id      INTEGER PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
  x_user_id       TEXT,                        -- 数字文字列（rest_id）
  screen_name     TEXT COLLATE NOCASE,         -- @なし
  display_name    TEXT,
  avatar_path     TEXT,                        -- XAM_HOME\avatars\<profile_id>.jpg
  followers       INTEGER,
  following       INTEGER,
  posts_count     INTEGER,
  is_protected    INTEGER CHECK (is_protected IN (0,1)),
  x_lang          TEXT,                        -- X の表示言語（UI-14）
  health_state    TEXT NOT NULL DEFAULT 'unknown'
                  CHECK (health_state IN ('unknown','ok','needs_login','locked','suspended',
                                          'captcha','rate_limited','proxy_error','restricted')),
  health_reason   TEXT,                        -- 判定根拠（02 の 7 節）
  health_changed_at TEXT,
  info_fetched_at TEXT,                        -- PRF-17/20 の「古い」判定に使う
  login_method    TEXT CHECK (login_method IN ('cookie','auth_token','manual','password')),
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX ux_x_accounts_screen ON x_accounts(screen_name) WHERE screen_name IS NOT NULL;
CREATE INDEX ix_x_accounts_health ON x_accounts(health_state);

CREATE TABLE health_events (                   -- 状態遷移の履歴（MON-10）
  id          INTEGER PRIMARY KEY,
  profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  from_state  TEXT NOT NULL,
  to_state    TEXT NOT NULL,
  reason      TEXT,
  evidence_json TEXT CHECK (evidence_json IS NULL OR json_valid(evidence_json)),  -- URL・マーカー・HTTP 状態など
  created_at  TEXT NOT NULL
);
CREATE INDEX ix_health_events_profile ON health_events(profile_id, created_at DESC);
```

### 3.4 プロキシ・拡張機能

```sql
CREATE TABLE proxy_groups (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, created_at TEXT NOT NULL
);

CREATE TABLE proxies (
  id            INTEGER PRIMARY KEY,
  label         TEXT NOT NULL UNIQUE COLLATE NOCASE,   -- 登録名（PRF-07 の「登録名」で参照）
  group_id      INTEGER REFERENCES proxy_groups(id) ON DELETE SET NULL,
  scheme        TEXT NOT NULL CHECK (scheme IN ('http','https','socks4','socks5')),
  host          TEXT NOT NULL,
  port          INTEGER NOT NULL CHECK (port BETWEEN 1 AND 65535),
  username      TEXT,                          -- パスワードは secrets（owner_kind='proxy'）
  max_profiles  INTEGER NOT NULL DEFAULT 1,    -- 1 プロキシあたりの上限（PRF-21, PRX-03）
  enabled       INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  status        TEXT NOT NULL DEFAULT 'unknown' CHECK (status IN ('unknown','up','down')),
  exit_ip       TEXT,
  country       TEXT, region TEXT, city TEXT, timezone TEXT,
  last_latency_ms INTEGER,
  last_checked_at TEXT,
  checks_total  INTEGER NOT NULL DEFAULT 0,
  checks_ok     INTEGER NOT NULL DEFAULT 0,    -- 稼働率 = checks_ok / checks_total（PRX-02）
  consecutive_fail INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL,
  UNIQUE (scheme, host, port, username)
);
CREATE INDEX ix_proxies_group ON proxies(group_id);

CREATE TABLE proxy_checks (                    -- 死活監視の履歴（MON-11）。90 日で削除
  id INTEGER PRIMARY KEY,
  proxy_id INTEGER NOT NULL REFERENCES proxies(id) ON DELETE CASCADE,
  ok INTEGER NOT NULL, latency_ms INTEGER, exit_ip TEXT, error TEXT, checked_at TEXT NOT NULL
);
CREATE INDEX ix_proxy_checks ON proxy_checks(proxy_id, checked_at DESC);

CREATE TABLE extensions (                      -- PRX-08（Camoufox = 展開済み Firefox アドオン）
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  kind        TEXT NOT NULL CHECK (kind IN ('firefox_addon','chrome_unpacked')),
  source      TEXT NOT NULL,                   -- 取り込み元（フォルダ / .xpi / .zip / AMO の URL）
  path        TEXT NOT NULL,                   -- XAM_HOME\extensions\<id>\（展開済み）
  version     TEXT,
  default_all INTEGER NOT NULL DEFAULT 0 CHECK (default_all IN (0,1)),   -- 「既定で全プロファイル」
  enabled     INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  created_at  TEXT NOT NULL
);
CREATE TABLE profile_extensions (
  profile_id   INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  extension_id INTEGER NOT NULL REFERENCES extensions(id) ON DELETE CASCADE,
  enabled      INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (profile_id, extension_id)
);
```

### 3.5 メディア・テンプレ

```sql
CREATE TABLE media_groups (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  sort_order INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
CREATE TABLE media (                            -- 画像ライブラリ（SCH-17）とテンプレ添付の実体
  id          INTEGER PRIMARY KEY,
  group_id    INTEGER REFERENCES media_groups(id) ON DELETE SET NULL,
  sha256      TEXT NOT NULL UNIQUE,            -- 同じファイルは 1 つ
  path        TEXT NOT NULL,                   -- XAM_HOME\media\<sha256>.<ext>（アプリ内コピー）
  orig_name   TEXT,
  kind        TEXT NOT NULL CHECK (kind IN ('image','gif','video')),
  mime        TEXT NOT NULL,
  bytes       INTEGER NOT NULL,
  width INTEGER, height INTEGER, duration_ms INTEGER,
  in_library  INTEGER NOT NULL DEFAULT 1,      -- 0 = テンプレ専用
  deleted_at  TEXT,
  created_at  TEXT NOT NULL
);
CREATE INDEX ix_media_group ON media(group_id) WHERE deleted_at IS NULL;

CREATE TABLE media_usage (                      -- 「同アカウントで使った物は後回し」（PST-10）
  media_id INTEGER NOT NULL REFERENCES media(id) ON DELETE CASCADE,
  profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  used_count INTEGER NOT NULL DEFAULT 0, last_used_at TEXT,
  PRIMARY KEY (media_id, profile_id)
);

CREATE TABLE template_groups (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  sort_order INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
CREATE TABLE templates (
  id          INTEGER PRIMARY KEY,
  group_id    INTEGER REFERENCES template_groups(id) ON DELETE SET NULL,   -- NULL = 未分類
  body        TEXT NOT NULL,                   -- スピン記法可（PST-06）
  body_hash   TEXT NOT NULL,                   -- 正規化本文の sha256（重複スキップ、SCH-14）
  tags        TEXT NOT NULL DEFAULT '',        -- カンマ区切り
  sort_order  INTEGER NOT NULL DEFAULT 0,
  source      TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual','bulk','import','ai')),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL,
  UNIQUE (group_id, body_hash)
);
CREATE INDEX ix_templates_group ON templates(group_id, sort_order);
CREATE TABLE template_media (
  template_id INTEGER NOT NULL REFERENCES templates(id) ON DELETE CASCADE,
  media_id    INTEGER NOT NULL REFERENCES media(id) ON DELETE RESTRICT,
  position    INTEGER NOT NULL,
  PRIMARY KEY (template_id, position)
);
CREATE TABLE template_usage (                   -- 抽選の公平性と SCH-11 / 同文ガード
  template_id INTEGER NOT NULL REFERENCES templates(id) ON DELETE CASCADE,
  profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  cycle_no    INTEGER NOT NULL DEFAULT 0,      -- 一巡するまで重複しない（PST-09）
  last_used_at TEXT,
  PRIMARY KEY (template_id, profile_id)
);
```

### 3.6 投稿・予約・定時ランダム

```sql
CREATE TABLE posts (
  id            INTEGER PRIMARY KEY,
  profile_id    INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  kind          TEXT NOT NULL CHECK (kind IN ('post','reply','community','thread_item')),
  body_source   TEXT NOT NULL,                 -- 入力（スピン記法のまま）
  body_final    TEXT,                          -- 展開後（投稿時に確定）
  content_hash  TEXT,                          -- 正規化した body_final の sha256（同文ガード）
  reply_to_url  TEXT,                          -- kind=reply
  community_url TEXT,                          -- kind=community
  poll_json     TEXT CHECK (poll_json IS NULL OR json_valid(poll_json)),  -- {"choices":[..],"minutes":N}
  thread_root_id INTEGER REFERENCES posts(id) ON DELETE CASCADE,
  thread_index  INTEGER,                       -- 0 = 親
  thread_delay_s INTEGER,                      -- 前の投稿からの時間差（PST-11）
  method        TEXT NOT NULL DEFAULT 'browser' CHECK (method IN ('browser','background')),  -- PST-03
  origin        TEXT NOT NULL CHECK (origin IN ('manual','template','random_rule','ai')),
  template_id   INTEGER REFERENCES templates(id) ON DELETE SET NULL,
  rule_id       INTEGER REFERENCES random_rules(id) ON DELETE SET NULL,
  batch_id      TEXT,                          -- 同じ操作で作った投稿のまとまり（SCH-06 の一括取消）
  status        TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft','queued','scheduled_local','scheduled_x','running',
                                  'posted','failed','canceled','skipped')),
  x_post_id     TEXT,
  x_url         TEXT,
  posted_at     TEXT,
  error_code    TEXT,                          -- 02 の 8 節のコード
  error_detail  TEXT,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);
CREATE INDEX ix_posts_profile_time ON posts(profile_id, posted_at DESC);
CREATE INDEX ix_posts_status       ON posts(status);
CREATE INDEX ix_posts_hash         ON posts(content_hash, posted_at);
CREATE INDEX ix_posts_batch        ON posts(batch_id);

CREATE TABLE post_media (
  post_id  INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
  media_id INTEGER NOT NULL REFERENCES media(id) ON DELETE RESTRICT,   -- 使用中は消せない→SCH-17 の注意
  position INTEGER NOT NULL,
  PRIMARY KEY (post_id, position)
);

CREATE TABLE schedules (
  id            INTEGER PRIMARY KEY,
  post_id       INTEGER NOT NULL UNIQUE REFERENCES posts(id) ON DELETE CASCADE,
  mode          TEXT NOT NULL CHECK (mode IN ('x_native','local')),    -- SCH-01 / SCH-02
  run_at        TEXT NOT NULL,                 -- 予定時刻（UTC）
  grace_until   TEXT,                          -- local: run_at + 6h（SCH-20）
  x_schedule_id TEXT,                          -- x_native: X 側の予約 ID（推測: 一覧画面から取得）
  x_state       TEXT CHECK (x_state IN ('pending','sent','missing','canceled')),  -- X との照合（SCH-04）
  last_synced_at TEXT,
  hidden        INTEGER NOT NULL DEFAULT 0,    -- 「この一覧から消す」（X に触れない）
  job_id        INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);
CREATE INDEX ix_schedules_run ON schedules(mode, run_at);

CREATE TABLE random_rules (                     -- SCH-08〜12
  id            INTEGER PRIMARY KEY,
  profile_id    INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,   -- 1 ルール = 1 アカウント
  name          TEXT NOT NULL,
  enabled       INTEGER NOT NULL DEFAULT 0,    -- 複製直後は停止（SCH-08）
  source_kind   TEXT NOT NULL CHECK (source_kind IN ('templates','account_media')),
  source_json   TEXT NOT NULL CHECK (json_valid(source_json)),  -- {"template_group_ids":[..],"add_media":{"group_id":..,"count":..}} 等
  timing_json   TEXT NOT NULL CHECK (json_valid(timing_json)),  -- 3.6 末尾の形（SCH-10）
  jitter_min    INTEGER NOT NULL DEFAULT 0,
  min_repeat_h  INTEGER NOT NULL DEFAULT 0,    -- SCH-11（0=制限なし）
  mode          TEXT NOT NULL CHECK (mode IN ('local','x_native')),
  target        TEXT NOT NULL DEFAULT 'post' CHECK (target IN ('post','community')),
  community_url TEXT,
  horizon_days  INTEGER NOT NULL DEFAULT 1,    -- x_native は N 日先まで預ける
  next_plan_at  TEXT,                          -- 次に予約を作る時刻
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);
CREATE INDEX ix_random_rules_next ON random_rules(enabled, next_plan_at);

CREATE TABLE rule_media_cache (                 -- SCH-09 account_media の収集結果（12 時間ごと再収集）
  id INTEGER PRIMARY KEY,
  rule_id INTEGER NOT NULL REFERENCES random_rules(id) ON DELETE CASCADE,
  source_screen_name TEXT NOT NULL,
  x_post_id TEXT NOT NULL,
  media_urls_json TEXT NOT NULL CHECK (json_valid(media_urls_json)),
  posted_at_x TEXT,
  used_at TEXT,
  collected_at TEXT NOT NULL,
  UNIQUE (rule_id, x_post_id)
);
```

`timing_json`（SCH-10）の形:

```json
{"type":"daily","times":["08:30","21:00"]}
{"type":"weekly","days":{"mon":["09:00"],"sat":["10:00","20:00"]}}
{"type":"hourly_slots","from":"09:00","to":"23:00","per_hour":2,"min_gap_min":20}
```

### 3.7 ジョブ

```sql
CREATE TABLE jobs (
  id            INTEGER PRIMARY KEY,
  type          TEXT NOT NULL,                 -- 04 の 3 節の種別（'post_publish','x_info_refresh' …）
  profile_id    INTEGER REFERENCES profiles(id) ON DELETE CASCADE,  -- NULL = プロファイル不要
  proxy_id      INTEGER REFERENCES proxies(id) ON DELETE SET NULL,  -- 同時実行の制御に使う（起動時に確定）
  payload_json  TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(payload_json)),
  priority      INTEGER NOT NULL DEFAULT 50,   -- 小さいほど先
  status        TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending','running','succeeded','failed','canceled','expired','paused')),
  run_at        TEXT NOT NULL,                 -- これより前には動かさない
  not_after     TEXT,                          -- これを過ぎたら expired（SCH-20 の 6 時間）
  attempts      INTEGER NOT NULL DEFAULT 0,
  max_attempts  INTEGER NOT NULL DEFAULT 1,
  batch_id      TEXT,                          -- 進み具合パネルの単位（ACT-06）
  parent_job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
  dedupe_key    TEXT,                          -- 同じジョブの重複登録を防ぐ
  locked_by     TEXT,                          -- ワーカー ID
  heartbeat_at  TEXT,
  result_json   TEXT CHECK (result_json IS NULL OR json_valid(result_json)),
  error_code    TEXT,
  error_detail  TEXT,
  created_at    TEXT NOT NULL,
  started_at    TEXT,
  finished_at   TEXT
);
CREATE INDEX ix_jobs_due     ON jobs(status, run_at, priority);
CREATE INDEX ix_jobs_profile ON jobs(profile_id, status);
CREATE INDEX ix_jobs_batch   ON jobs(batch_id);
CREATE UNIQUE INDEX ux_jobs_dedupe ON jobs(dedupe_key) WHERE dedupe_key IS NOT NULL AND status IN ('pending','running');

CREATE TABLE job_events (
  id INTEGER PRIMARY KEY,
  job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  level TEXT NOT NULL CHECK (level IN ('debug','info','warn','error')),
  message TEXT NOT NULL,
  data_json TEXT CHECK (data_json IS NULL OR json_valid(data_json)),
  created_at TEXT NOT NULL
);
CREATE INDEX ix_job_events_job ON job_events(job_id, id);

CREATE TABLE recurring (                        -- 周期ジョブ（自動検索・死活監視・自動判定など）
  id INTEGER PRIMARY KEY,
  type TEXT NOT NULL,
  ref_id INTEGER,                              -- searches.id など
  interval_s INTEGER NOT NULL CHECK (interval_s >= 60),
  enabled INTEGER NOT NULL DEFAULT 1,
  next_run_at TEXT NOT NULL,
  last_run_at TEXT,
  UNIQUE (type, ref_id)
);
```

### 3.8 検索・監視・分析

```sql
CREATE TABLE searches (                         -- SRC-01〜08
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  source TEXT NOT NULL CHECK (source IN ('keyword','accounts','home','list')),
  query TEXT,                                  -- keyword: X 検索演算子を含む文字列
  accounts_json TEXT CHECK (accounts_json IS NULL OR json_valid(accounts_json)),  -- 最大 50
  list_ref TEXT,                               -- list の URL / ID
  tab TEXT CHECK (tab IN ('top','latest','for_you','following')),
  pages INTEGER NOT NULL DEFAULT 1 CHECK (pages BETWEEN 1 AND 10),
  reader_profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
  filters_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(filters_json)),
  sort TEXT NOT NULL DEFAULT 'found' CHECK (sort IN ('found','impressions','velocity','likes','newest')),
  auto_interval_min INTEGER,                   -- NULL = 手動のみ。home は不可
  notify_new INTEGER NOT NULL DEFAULT 1,
  enabled INTEGER NOT NULL DEFAULT 1,
  last_run_at TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE search_results (
  id INTEGER PRIMARY KEY,
  search_id INTEGER NOT NULL REFERENCES searches(id) ON DELETE CASCADE,
  x_post_id TEXT NOT NULL,
  author_screen_name TEXT, author_name TEXT,
  text TEXT, lang TEXT,
  created_at_x TEXT,
  is_reply INTEGER, is_repost INTEGER, has_media INTEGER,
  impressions INTEGER, likes INTEGER, reposts INTEGER, replies INTEGER, bookmarks INTEGER,
  velocity_per_h REAL,                         -- impressions / 経過時間
  first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
  is_new INTEGER NOT NULL DEFAULT 1,
  hidden INTEGER NOT NULL DEFAULT 0,           -- 「一覧から消す」
  UNIQUE (search_id, x_post_id)
);
CREATE INDEX ix_search_results ON search_results(search_id, hidden, first_seen_at DESC);

CREATE TABLE shadowban_checks (                 -- MON-01〜07
  id INTEGER PRIMARY KEY,
  target_screen_name TEXT NOT NULL COLLATE NOCASE,
  target_profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,  -- 未登録は NULL（MON-04）
  checker_profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
  search_ban TEXT, search_deboost TEXT, media_restricted TEXT, sensitive TEXT,  -- 'pass'|'fail'|'unknown'
  overall TEXT NOT NULL CHECK (overall IN ('ok','caution','suspected','unknown')),
  score INTEGER,                               -- 0〜100
  evidence_json TEXT NOT NULL CHECK (json_valid(evidence_json)),   -- 項目別の通信内訳と対象ポスト
  hints_json TEXT CHECK (hints_json IS NULL OR json_valid(hints_json)),
  trigger TEXT NOT NULL CHECK (trigger IN ('manual','bulk','auto')),
  created_at TEXT NOT NULL
);
CREATE INDEX ix_sb_target ON shadowban_checks(target_screen_name, created_at DESC);

CREATE TABLE trend_checks (                     -- MON-08
  id INTEGER PRIMARY KEY,
  post_url TEXT NOT NULL, x_post_id TEXT NOT NULL,
  query TEXT NOT NULL, reader_profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
  depth INTEGER NOT NULL DEFAULT 40,
  result TEXT NOT NULL CHECK (result IN ('top','latest_only','dropped','unknown')),
  top_rank INTEGER, latest_rank INTEGER,
  evidence_json TEXT CHECK (evidence_json IS NULL OR json_valid(evidence_json)),
  created_at TEXT NOT NULL
);

CREATE TABLE imp_alerts (                       -- MON-09
  id INTEGER PRIMARY KEY,
  post_url TEXT NOT NULL, x_post_id TEXT NOT NULL,
  owner_profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,   -- 自分の投稿なら
  reader_profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
  threshold INTEGER NOT NULL CHECK (threshold > 0),
  last_value INTEGER, last_checked_at TEXT,
  achieved_at TEXT, notified_at TEXT,
  enabled INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  UNIQUE (x_post_id, threshold)
);

CREATE TABLE metric_snapshots (                 -- ANA-01（節目: 0,15m,1h,6h,24h,72h）
  id INTEGER PRIMARY KEY,
  profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  x_post_id TEXT NOT NULL,
  milestone TEXT NOT NULL CHECK (milestone IN ('t0','m15','h1','h6','h24','h72','manual')),
  impressions INTEGER, likes INTEGER, reposts INTEGER, replies INTEGER, bookmarks INTEGER, quotes INTEGER,
  captured_at TEXT NOT NULL,
  UNIQUE (x_post_id, milestone)
);
CREATE INDEX ix_metric_profile ON metric_snapshots(profile_id, captured_at);

CREATE TABLE x_posts_seen (                     -- 自分の投稿の一覧（アプリ外の投稿も含む、ANA-07）
  x_post_id TEXT PRIMARY KEY,
  profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  text TEXT, created_at_x TEXT NOT NULL, has_media INTEGER, is_reply INTEGER,
  via_source TEXT,                             -- UI-06（取れたときだけ）
  first_seen_at TEXT NOT NULL
);
CREATE INDEX ix_x_posts_seen ON x_posts_seen(profile_id, created_at_x DESC);

CREATE TABLE follower_snapshots (               -- ANA-05
  profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  captured_on TEXT NOT NULL,                   -- 'YYYY-MM-DD'（JST の日付）。1 日 1 行（最後の値）
  followers INTEGER, following INTEGER, posts_count INTEGER,
  PRIMARY KEY (profile_id, captured_on)
);
```

### 3.9 AI・通知・ログ・ダウンロード

```sql
CREATE TABLE ai_providers (                     -- AI-01/02（キーは secrets）
  id INTEGER PRIMARY KEY,
  provider TEXT NOT NULL UNIQUE CHECK (provider IN ('anthropic','openai')),
  auth_kind TEXT NOT NULL CHECK (auth_kind IN ('api_key','env')),
  default_model TEXT,
  models_cache_json TEXT, models_cached_at TEXT,   -- 1 時間キャッシュ
  enabled INTEGER NOT NULL DEFAULT 1,
  last_test_ok_at TEXT
);
CREATE TABLE ai_generations (
  id INTEGER PRIMARY KEY,
  provider_id INTEGER REFERENCES ai_providers(id) ON DELETE SET NULL,
  model TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('bulk_posts','paraphrase','from_theme','reply','dm_text','bio','rewrite','analytics_summary')),
  request_json TEXT NOT NULL CHECK (json_valid(request_json)),
  response_json TEXT CHECK (response_json IS NULL OR json_valid(response_json)),
  input_tokens INTEGER, output_tokens INTEGER,
  status TEXT NOT NULL CHECK (status IN ('ok','error')),
  error TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE notifications (                    -- UI-11/12、ADM-06
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,                          -- 'job_failed','health_changed','proxy_down','imp_achieved','search_new','rule_skipped' …
  severity TEXT NOT NULL CHECK (severity IN ('info','success','warn','error')),
  title TEXT NOT NULL, body TEXT NOT NULL,
  link TEXT,                                   -- アプリ内の遷移先（'xam://profiles/12' 等）
  job_id INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
  sent_os INTEGER NOT NULL DEFAULT 0, sent_discord INTEGER NOT NULL DEFAULT 0,
  read_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX ix_notifications ON notifications(read_at, created_at DESC);

CREATE TABLE app_events (                       -- ログページ（ADM-03）用の構造化ログ。ファイルログとは別。180 日で削除
  id INTEGER PRIMARY KEY,
  level TEXT NOT NULL, category TEXT NOT NULL,  -- 'browser','job','x','proxy','ai','system'
  message TEXT NOT NULL,                        -- 伏せ字済み（SEC-05）
  profile_id INTEGER, job_id INTEGER,
  created_at TEXT NOT NULL
);
CREATE INDEX ix_app_events ON app_events(created_at DESC, level, category);

CREATE TABLE downloads (                        -- UI-07
  id INTEGER PRIMARY KEY,
  x_post_id TEXT NOT NULL, author_screen_name TEXT, idx INTEGER NOT NULL,
  url TEXT NOT NULL, path TEXT NOT NULL, bytes INTEGER,
  created_at TEXT NOT NULL,
  UNIQUE (x_post_id, idx)
);

CREATE TABLE selector_health (                  -- セレクタ台帳の実績（02 の 5 節）
  key TEXT NOT NULL, registry_version TEXT NOT NULL, engine TEXT NOT NULL,
  candidate_index INTEGER,                     -- 何番目の候補で当たったか（NULL=全滅）
  ok_count INTEGER NOT NULL DEFAULT 0, fail_count INTEGER NOT NULL DEFAULT 0,
  last_ok_at TEXT, last_fail_at TEXT,
  PRIMARY KEY (key, registry_version, engine)
);

CREATE TABLE profile_locks (                    -- 1 プロファイル 1 ジョブ（SEC-10）
  profile_id INTEGER PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
  job_id INTEGER, holder TEXT NOT NULL, acquired_at TEXT NOT NULL, heartbeat_at TEXT NOT NULL
);
```

### 3.10 主な設定キー（`settings`）

| キー | 型・既定 | 機能 |
|---|---|---|
| `paths.home` | 文字列。`%LOCALAPPDATA%\XAM`（実際は環境変数 `XAM_HOME` で起動前に決める） | PRF-34 |
| `browser.max_visible` | 整数 0〜50、既定 5（0=無制限） | PRF-29 |
| `jobs.max_background_browsers` | 整数 1〜10、既定 3 | 4.2 |
| `jobs.max_per_proxy` | 整数 1〜10、既定 1 | 04 |
| `browser.display_mode` | `window` / `dock`、既定 `window` | PLT-11 |
| `browser.restore_last` | bool、既定 true | PRF-28 |
| `browser.simple_ui` | bool、既定 false | PRF-31 |
| `browser.adblock_default` | bool、既定 false | PRF-32 |
| `browser.bg_tab_suspend_min` | 整数、既定 0（しない） | PRF-30 |
| `browser.mute_on_launch` | bool、既定 true | PRF-30 |
| `profile.defaults` | `{"os_type":"windows","locale":null,"start_url":"https://x.com/home","require_proxy":true}` | PRF-33 |
| `proxy.require` | bool、既定 true | PRX-05 |
| `proxy.bypass_local` | bool、既定 true | PRX-06 |
| `proxy.health_interval_min` | 0/15/30/60、既定 30 | MON-11 |
| `x.info_auto_fetch` | bool、既定 true | PRF-17 |
| `pacing.*` | 02 の 6 節 | PST-05、ACT-05、SEC-10 |
| `monitor.shadowban_auto_days` | 整数、既定 0（しない） | MON-06 |
| `ui.theme` / `ui.style` | `light`/`dark`/`system`、`standard`/`soft` | UI-09/10 |
| `ui.companion_bar` | bool、既定 true | UI-05 |
| `downloads.dir` / `downloads.per_author` | 文字列 / bool | UI-08 |
| `notify.os` / `notify.discord_kinds` | bool / 配列 | UI-12、ADM-06 |
| `api.enabled` / `api.port` | bool true / 39200 | ADM-07 |
| `ai.instructions` | 文字列 | AI-04 |
| `startup.autostart` / `startup.tray` | bool false / true | PLT-12 |
| `cookies.encrypt_at_rest` | bool、既定 true | 4.4 |
| `jobs.grace_hours` | 整数、既定 6 | SCH-20、04 の 6 節 |
| `jobs.max_workers` | 整数 1〜10、既定 4 | 04 の 5 節 |
| `scheduler.prevent_sleep` | bool、既定 true | SCH-07 |
| `monitor.health_probe_interval_h` | 0/1/3/6/12/24、既定 6 | MON-10 |
| `monitor.reader_profile_id` | 整数（読み取り・検査用の既定アカウント） | SRC-01、MON-02 |
| `discord.digest_at` | `HH:MM` か null（既定 null） | ADM-06 |
| `palette.recent` | 配列（最大 10） | UI-04 |
| `ai.monthly_token_cap` | 整数か null（既定 null） | AI-06 |
| `ai.price_per_mtok` | `{"input":…, "output":…}`（利用者が入力） | AI-06 |
| `backup.auto_days` / `backup.keep` | 整数 0（しない）/ 7 | 06 の 5 節 |

## 4. 暗号化と鍵管理（SEC-09）

### 4.1 鍵の階層

```
Windows ログオン資格情報
  └─ DPAPI（CryptProtectData, CurrentUser スコープ）
       └─ データ鍵 DEK（32 byte 乱数）… keystore.bin に「DPAPI で包んだ形」で保存
            └─ AES-256-GCM で各秘密を暗号化（secrets.ciphertext、Cookie の保管ファイル）
```

- DPAPI は Windows 標準の「そのユーザーでログオン中にだけ復号できる」仕組み。Python からは `pywin32` の `win32crypt.CryptProtectData` / `CryptUnprotectData`、または `ctypes` で `crypt32.dll` を直接呼ぶ（P0 でどちらか決める）。
- `keystore.bin` の形式:

```
magic "XAMK" | format=1 | key_version (uint16) | dpapi_blob_len (uint32) | dpapi_blob
```

- AES-GCM は `cryptography` の `AESGCM`。nonce は秘密ごとに 12 byte 乱数。**AAD に `"{owner_kind}:{owner_id}:{name}:{key_version}"`** を入れ、行の入れ替えで別の秘密として復号されないようにする。

```python
# xam/security/crypto.py（形だけ）
class SecretBox:
    def __init__(self, keystore: "KeyStore") -> None: ...
    def seal(self, plaintext: bytes, aad: str) -> tuple[bytes, bytes, int]: ...   # nonce, ct, key_version
    def open(self, nonce: bytes, ct: bytes, aad: str, key_version: int) -> bytes: ...

class SecretRepository:
    def put(self, owner_kind: str, owner_id: int | None, name: str, value: str) -> None: ...
    def get(self, owner_kind: str, owner_id: int | None, name: str) -> str | None: ...
    def delete(self, owner_kind: str, owner_id: int | None, name: str | None = None) -> int: ...
```

### 4.2 鍵の作成・入れ替え・紛失

| 場面 | 動き |
|---|---|
| 初回起動 | DEK を作り DPAPI で包んで `keystore.bin` へ。`settings.security.key_created_at` を記録 |
| 鍵の入れ替え（設定から） | 新 DEK（key_version+1）を作り、全 `secrets` と Cookie 保管ファイルを読み直して再暗号化。1 トランザクション |
| Windows ユーザーの変更・別 PC | DPAPI が復号できない → 秘密は読めない。**バックアップ（06 の 5 節）はパスフレーズ方式で別に包む**ので、移行はバックアップ経由 |
| `keystore.bin` が壊れた | 秘密は復旧不能。auth_token などは再入力（プロファイル本体と Cookie 以外のブラウザデータは残る） |

### 4.3 何を暗号化するか

| データ | 場所 | 暗号化 |
|---|---|---|
| auth_token / ct0（登録時に入力した値） | `secrets` | する |
| X パスワード・2FA キー・メール | `secrets` | する（保存は設定で ON のときだけ。Q-05） |
| プロキシのパスワード | `secrets` | する。`profiles.json` ミラーには `host:port:user:***` ではなく **プロキシ ID 参照**だけを書き、runner に渡す直前に復号（6 節） |
| AI の API キー、Discord webhook、ローカル API トークン | `secrets` | する |
| ブラウザの Cookie（Firefox の `cookies.sqlite`） | `camoufox_data\<名前>\` | 4.4 の「停止中は暗号化」 |
| 本文・テンプレ・ログ | DB | しない（Windows のアカウント保護と BitLocker に任せる。推測: 個人 PC 前提） |

### 4.4 ブラウザ Cookie の「停止中は暗号化」

ブラウザ起動中は、Firefox が平文の `cookies.sqlite` を使う。これは変えられない（Camoufox 本体を改変しない方針、D-14）。そこで、停止中だけ暗号化する。

1. プロファイル停止（`BROWSER_CLOSED` を受けた後）に、`cookies.sqlite`（と `-wal`、`-shm`）を AES-GCM で `cookies.sqlite.xam` に暗号化し、平文を消す。
2. 起動直前（runner を spawn する前）に復号して戻す。
3. 異常終了で平文が残った場合は、次の起動時と 1 時間ごとの掃除ジョブで暗号化する。
4. Chrome エンジンのプロファイルは、Chromium 自体が Windows で Cookie 値を DPAPI 系の鍵で暗号化する（推測: fingerprint-chromium も同じ挙動か P0 で確認）ので、この処理の対象外。

設定 `cookies.encrypt_at_rest=false` で無効にできる。ベースの Cookie 入出力（`cookie_tool.py`、ヘッドレスで開く）を使う前にも同じ復号処理を通す。

### 4.5 ハッシュ（暗号化しない識別用）

- `content_hash` / `body_hash` = `sha256(normalize(text))`。`normalize` は NFKC、前後空白の削除、連続空白を 1 つに、URL は `https://t.co/…` を除いた形。同文ガード（SCH-11、PST-09）と重複スキップ（SCH-14）に使う。

## 5. リポジトリ層

```python
# xam/db/core.py
class Database:
    def __init__(self, path: str) -> None: ...                 # WAL、foreign_keys、busy_timeout
    def tx(self) -> "contextlib.AbstractContextManager[sqlite3.Connection]": ...
    def migrate(self) -> int: ...                               # 6 節

# xam/services/profiles.py（ベースの IProfileManager を満たす）
class DbProfileManager:                                         # src/interfaces/protocols.py:IProfileManager
    profiles: dict[str, "Profile"]                              # ベースの Profile（name, proxy, os_type, timezone, locale, engine）
    def add_profile(self, name: str, proxy: str, os_type: str, timezone: str | None = None,
                    locale: str | None = None, engine: str = "camoufox") -> bool: ...
    def update_profile(self, original_name: str, new_name: str, new_proxy: str, new_os: str,
                       new_timezone: str | None = None, new_locale: str | None = None) -> bool: ...
    def delete_profile(self, name: str) -> bool: ...            # ゴミ箱へ（PRF-24）。完全削除は purge()
    def list_profiles(self) -> list["Profile"]: ...             # deleted_at IS NULL のみ
    def export_profile(self, name: str, export_path: str, include_data: bool = True) -> tuple[bool, str]: ...
    def import_profile(self, zip_path: str, overwrite: bool = False) -> tuple[bool, str]: ...
    # 追加
    def get(self, profile_id: int) -> "ProfileRow": ...
    def purge(self, profile_id: int) -> None: ...
    def restore(self, profile_id: int) -> None: ...
```

ベースの `Profile.proxy` は文字列（`host:port:user:pass` など）。DB 版では `proxy_id` から**起動時だけ**文字列を組み立てて runner に渡す（`process.runner_command(profile)` が `profile.proxy` を引数にするため）。`profiles` 辞書（`IProfileManager.profiles`）に入れる `Profile.proxy` は、UI 表示用に `mask_proxy()`（ベースの `utils/proxy_parser.py`）した値ではなく、**`xamproxy:<id>`** という参照文字列にし、`runner_command` の直前に実際の値へ置き換える（ベース改変 B-02 と同じ箇所、`spawn_browser` 内）。

## 6. マイグレーション

- 方式: `xam/db/migrations/NNNN_name.sql` を番号順に適用し、`PRAGMA user_version` に最後の番号を書く。外部ツール（Alembic 等）は使わない（個人用で依存を増やさない）。
- 適用はアプリ起動時に自動。適用前に `xam.sqlite3` を `backups\pre-migrate-<旧版>-<日時>.sqlite3` に複製（SQLite の `backup` API）。
- 失敗したらトランザクションを戻し、起動を止めてログと通知を出す（壊れた状態で動かさない）。
- 後方互換: 古い版のアプリで新しい DB を開いたら（`user_version` が知っている版より大きい）、読み取り専用で起動して警告。

| 番号 | 内容 |
|---|---|
| 0001_init.sql | 3 節の全テーブル |
| 0002_import_foxprofile.py | ベースの `profiles.json` と `camoufox_data\` を取り込む（Python で実行）。各行を `profiles` に入れ、`proxy` 文字列は `proxies` に登録（ラベル = `host:port`、重複は統合）してパスワードを `secrets` へ。フォルダ名とプロファイル名が一致するか確認 |
| 0003 以降 | 機能追加ごと |

取り込み（0002）は何度流しても同じ結果になるようにする（名前の一致で既存行を更新、パスワードは上書き）。

## 7. 保持期間（個人版）

| データ | 保持 | 掃除 |
|---|---|---|
| job_events / jobs（終了済み） | 90 日 | 毎日 04:00（JST） |
| app_events | 180 日 | 同上 |
| proxy_checks | 90 日 | 同上 |
| search_results（hidden または 30 日以上前） | 30 日 | 同上 |
| metric_snapshots / follower_snapshots | 無期限（分析用） | — |
| ゴミ箱のプロファイル | 7 日で完全削除（PRF-24） | 毎時 |
| ai_generations | 90 日 | 毎日 |

掃除の後、週 1 回 `PRAGMA optimize` と `VACUUM`（アプリが待機中のとき）。
