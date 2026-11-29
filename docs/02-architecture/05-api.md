# 05 内部 API（REST と MCP）

作成日: 2026-11-29（JST）／ 関係: API-01, API-02, ADM-07 ／ 各機能の説明は 03-P0〜P4 の「API」欄。ここはその一覧と型の定義。

## 1. 共通

### 1.1 土台（ベースの確認済みの事実）

FoxProfile v2.5.0（`src/api/app.py`、`auth.py`、`guard.py`、`mcp_http.py` を読んで確認）:

- FastAPI、接頭辞 `/api/v1`。ルーター `profiles` `browser` `page` `proxy` `mcp_setup` を `dependencies=[Depends(require_token)]` で登録。
- 認証: `FOXPROFILE_API_TOKEN` があると `Authorization: Bearer <token>` か `X-API-Key: <token>` が必須（`secrets.compare_digest`）。`/api/v1/health` と `/api/v1/info` は認証なし。
- トークンが無いときだけ `LocalOnlyGuard`（Host と Origin がループバックか確認）を付ける。
- MCP は同じ HTTP サーバーの `/mcp`（GET/POST/DELETE、Bearer）と、stdio の `src/mcp_server/server.py`（`FastMCP("foxprofile")`、ツールに `ToolAnnotations`）。

### 1.2 本アプリでの決まり

- 待ち受けは `127.0.0.1:39200`（D-15、ADM-07 で変更可。アドレスは固定）。既定 OFF。
- **トークンは常に必須**（空にできない）。`create_app()` の後に本アプリが `LocalOnlyGuard` を必ず足す（ADM-07）。
- 追加ルーターは `xam/api/routers/*.py`。ベースと同じ `protected` 依存で `/api/v1` に登録（B-01〜B-06 の範囲外。`app.include_router` を後から呼ぶだけ）。
- 文字は UTF-8 の JSON。時刻は ISO 8601 の UTC（`Z` 付き）。画面では JST に直す。
- ID は整数。プロファイルは本アプリの API では `id`（整数）、ベースの API では `name`（文字列）。`GET /x/profiles/{id}` が `name` を返すので変換できる。
- 時間のかかる処理は `202 {job_id}` か `202 {batch_id, count}` を返し、`GET /jobs/{id}`・`/jobs/batches/{id}`・SSE で追う。
- 一覧は `?page=1&per_page=50`（最大 200）→ `{items:[…], total, page, per_page}`。

### 1.3 エラーの形

```json
{ "error": { "code": "PROFILE_BUSY", "message": "@alpha は別の処理中です", "detail": { "job_id": 812 } } }
```

| HTTP | code の例 | いつ |
|---|---|---|
| 400 | `VALIDATION`, `PROXY_REQUIRED`, `SPIN_SYNTAX`, `SAME_TEXT_BLOCKED` | 入力の誤り・ルール違反 |
| 401 | `UNAUTHORIZED` | トークン無し・違い（ベースの形 `{"detail": …}` のまま） |
| 403 | `FORBIDDEN_VIA_API` | API から変えられない設定（`/settings/api` など） |
| 404 | `NOT_FOUND` | |
| 409 | `PROFILE_BUSY`, `ALREADY_RUNNING`, `CONFLICT` | 同時実行・状態の衝突 |
| 422 | （FastAPI 既定） | 型の誤り |
| 500 | `INTERNAL` | 想定外。ログに詳細、応答には出さない |

ジョブの中のエラーは HTTP では返さず、ジョブの `error_code`（02 の 8 節）で返す。

### 1.4 共通の型（Pydantic で定義。形だけ）

```python
class JobRef(BaseModel):      job_id: int
class BatchRef(BaseModel):    batch_id: str; count: int
class JobOut(BaseModel):
    id: int; type: str; profile_id: int | None; status: Literal["pending","running","succeeded","failed","canceled","expired","paused"]
    run_at: datetime; not_after: datetime | None; attempts: int; batch_id: str | None
    progress: dict | None; result: dict | None; error_code: str | None; error_detail: str | None
class ProfileOut(BaseModel):
    id: int; name: str; folder_id: int | None; group_id: int | None; color: str | None; tags: list[str]
    pinned: bool; sort_order: int; engine: Literal["camoufox","chrome"]; proxy_id: int | None
    x: "XAccountOut | None"; running: bool; memo: str | None
class XAccountOut(BaseModel):
    screen_name: str | None; display_name: str | None; avatar_url: str | None
    followers: int | None; following: int | None; posts_count: int | None; is_protected: bool | None
    health_state: str; health_reason: str | None; info_fetched_at: datetime | None
class ProfileDetailOut(ProfileOut):
    os_type: str; timezone: str | None; locale: str | None; start_url: str | None
    last_post: "PostBrief | None"; recent_health: list["HealthEventOut"]
class PostIn(BaseModel):
    profile_id: int
    kind: Literal["post","reply","community"] = "post"
    body: str | None = None                    # スピン記法可。template_source と排他
    template_source: "TemplateSource | None" = None
    reply_to_url: HttpUrl | None = None; community_url: HttpUrl | None = None
    media_ids: list[int] = []; library: "LibraryPick | None" = None
    poll: "PollIn | None" = None
    thread: list["ThreadItemIn"] = []          # 最大 10
    method: Literal["browser","background"] = "browser"
    schedule: "ScheduleIn | None" = None       # None = 今すぐ
    preview_token: str                         # /posts/preview が返したもの（確認した内容で実行）
class ScheduleIn(BaseModel):  run_at: datetime; mode: Literal["local","x_native"]
class PollIn(BaseModel):      choices: list[str]; minutes: int   # 2〜4 択、5〜10080 分
class ThreadItemIn(BaseModel): body: str; media_ids: list[int] = []; delay_s: int = 0
class TemplateSource(BaseModel): group_ids: list[int]; mode: Literal["random","sequential"] = "random"; use_template_media: bool = True
class LibraryPick(BaseModel): group_id: int; count: int = 1
```

## 2. REST エンドポイント一覧

「元」列: ベース = FoxProfile にあるもの（変えない）、新 = 本アプリで足すもの。「機能」は 03 の見出し。

### 2.1 ベース（そのまま使う）

| メソッド | パス | 機能・用途 |
|---|---|---|
| GET | `/health`, `/info` | 生存確認（認証なし） |
| GET/POST | `/profiles` | ベースのプロファイル一覧・作成（本アプリでは `DbProfileManager` が裏で応える） |
| GET/PATCH/DELETE | `/profiles/{name}` | 〃 |
| GET | `/profiles/{name}/data-dir` | データフォルダ（PRF-14） |
| POST | `/profiles/{name}/export`, `/profiles/import` | ベースの書き出し・取り込み |
| GET/POST | `/profiles/{name}/cookies` | Cookie の出し入れ（PRF-27） |
| GET/DELETE | `/profiles/{name}/fingerprint` | 指紋の確認・作り直し（PRF-26） |
| GET | `/profiles/{name}/ip-check` | 出口 IP の確認 |
| GET | `/browser` | 起動中一覧 |
| GET | `/browser/{name}/status` | 起動状態 |
| POST | `/browser/{name}/launch`, `/browser/{name}/stop` | 起動・停止（PRF-01/13） |
| POST/GET | `/browser/{name}/page/{navigate,back,snapshot,text,click,type,press,click-at,keyboard,wait,screenshot,evaluate}` | ページ操作（PRF-03、テスト・調査用） |
| GET/POST/DELETE | `/browser/{name}/page/tabs`, `/tabs/{index}/select`, `/tabs/{index}` | タブ（PRF-03） |
| POST | `/proxy/check`, `/proxy/geo-check` | プロキシ確認（PRX-02） |
| GET | `/mcp/setup` | MCP の設定例 |

### 2.2 プロファイル・X アカウント（新、`xam/api/routers/x_profiles.py`）

| メソッド | パス | 入力 | 出力 | 機能 |
|---|---|---|---|---|
| GET | `/x/profiles` | `?q&health&group_id&folder_id&tag&running&sort&page` | `Page[ProfileOut]` | PRF-12, PRF-18 |
| POST | `/x/profiles` | `{name, count=1, group_id?, color?, tags[], proxy_id? \| proxy_text?, os_type, timezone?, locale?, start_url?, engine="camoufox", memo?, x_login?:{auth_token}}` | `201 {created:[ProfileOut]}` | PRF-05 |
| GET | `/x/profiles/{id}` | | `ProfileDetailOut` | PRF-14 |
| PATCH | `/x/profiles/{id}` | 変える項目だけ（`name, group_id, color, tags, pinned, memo, proxy_id, start_url, …`） | `ProfileOut` | PRF-08, PRF-11 |
| POST | `/x/profiles/import/preview` | multipart か `{text}` | `{token, rows:[{index, values, errors[]}], columns_guess}` | PRF-06 |
| POST | `/x/profiles/import/commit` | `{token, mapping, options:{create_missing_groups, auto_assign_proxy, per_proxy, proxy_group_from_account_group}}` | `202 JobRef` | PRF-06, PRF-07 |
| POST | `/x/profiles/reorder` | `{group_id?, ordered_ids[]}` | `{ok}` | PRF-10/11/23 |
| POST | `/x/profiles/bulk` | `{ids[], op, params}`。op = `move_group \| set_tags \| set_color \| set_proxy \| delete \| launch \| stop \| export_cookies` | 管理系 `200 {done, skipped[]}`／起動系 `202 BatchRef` | PRF-19/21/22 |
| POST | `/x/profiles/stop-all` | | `{stopped}` | PRF-13 |
| POST | `/x/profiles/{id}/open` | `{mode:"window"\|"dock"}` | `{running:true}` | PRF-01/04, PLT-11 |
| POST | `/x/profiles/{id}/health/probe` | | `{state, reason}` | PRF-15 |
| POST | `/x/profiles/{id}/login/token` | `{auth_token?}`（省略で保存値） | `202 JobRef` | PRF-16 |
| POST | `/x/profiles/{id}/login/assist` | | `{opened:true}` | PRF-16 |
| POST | `/x/profiles/{id}/refresh-info` | | `202 JobRef` | PRF-17, ACT-09 |
| POST | `/x/profiles/refresh-info` | `{scope:"ids"\|"all"\|"stale", ids?, method, parallel}` | `202 BatchRef` | PRF-20, ACT-09 |
| POST | `/x/profiles/{id}/protected` | `{on:bool, method}` | `202 JobRef` | ACT-04 |
| POST | `/x/profiles/{id}/language` | `{lang:"ja"}` | `202 JobRef` | UI-14 |
| PUT | `/x/profiles/{id}/extensions` | `{extension_ids[]}` | `{ok}` | PRX-08 |
| GET | `/x/trash` | | `Page[ProfileOut & {deleted_at, purge_at}]` | PRF-24 |
| POST | `/x/trash/{id}/restore` | | `ProfileOut` | PRF-24 |
| DELETE | `/x/trash/{id}` | | `204` | PRF-24 |
| GET | `/x/current` | `?profile_id` | `{url, kind, x_post_id?, screen_name?}` | UI-05 |
| POST | `/x/via` | `{profile_id}` | `{items:[{x_post_id, screen_name, via}], remaining}` | UI-06 |
| POST | `/x/media/save` | `{profile_id, url? , x_post_id?}` | `{saved[], skipped[]}`（長ければ `202 JobRef`） | UI-07 |

### 2.3 整理（新、`organize.py`）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| GET/POST | `/folders` | `{name, parent_id?}` → `FolderOut` | PRF-10 |
| PATCH/DELETE | `/folders/{id}` | | PRF-10 |
| GET/POST | `/groups` | `{name, color?, folder_id?}` → `GroupOut` | PRF-10 |
| PATCH/DELETE | `/groups/{id}` | | PRF-10 |
| POST | `/groups/reorder` | `{ordered_ids[]}` | PRF-10 |

### 2.4 プロキシ・拡張機能（新、`proxies.py`, `extensions.py`）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| GET/POST | `/proxies` | `{text}`（1 行 1 件、複数可）か `{scheme, host, port, username?, password?, group_id?, label?}` → `{created:[ProxyOut], errors[]}` | PRX-01 |
| PATCH/DELETE | `/proxies/{id}` | | PRX-01 |
| POST | `/proxies/{id}/check` | → `{ok, latency_ms, exit_ip, country, error?}` | PRX-02 |
| POST | `/proxies/check-all` | → `202 BatchRef` | PRX-02 |
| POST | `/proxies/assign-free` | `{profile_ids?, per_proxy, proxy_group_id?, only_up}`、`?commit=true` → `{plan:[{profile_id, proxy_id}], unassigned[]}` | PRX-03 |
| GET | `/monitor/proxy-health` | → `[{proxy_id, label, last_ok, last_checked_at, latency_ms, down_since?}]` | MON-11 |
| GET/POST | `/extensions` | multipart か `{path \| url}` → `ExtensionOut{id, name, kind, version, default_all, enabled}` | PRX-08 |
| PATCH/DELETE | `/extensions/{id}` | `{default_all?, enabled?}` | PRX-08 |

`ProxyOut` は `password` を返さない（`has_password: bool` だけ）。

### 2.5 投稿・予約（新、`posts.py`, `schedules.py`）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| POST | `/posts/preview` | `PostIn`（`preview_token` 無し）か `{body, samples}` → `{preview_token, expanded:{body, media[], thread[]}, samples[], combinations, max_len, warnings[], errors[]}` | PST-06, PST-14 |
| POST | `/posts` | `PostIn` → `201 {post_id, job_id?, schedule_id?}` | PST-03〜11, PST-13, SCH-01/02 |
| GET | `/posts` | `?profile_id&status&from&to&page` → `Page[PostOut]` | PST-14/15 |
| POST | `/posts/{id}/cancel` | → `{canceled:true}` | SCH-06 |
| GET | `/posts/last-by-profile` | → `[{profile_id, posted_at, body_head}]` | PST-02, PST-15 |
| GET | `/schedules` | `?mode&status&q&page` → `Page[ScheduleOut{id, post_id, profile, mode, run_at, status, x_state, error_code?, hint?}]` | SCH-03 |
| POST | `/schedules/cancel` | `{ids[]}` か `{batch_id}` → `{canceled, skipped:[{id, reason}]}` | SCH-04, SCH-06 |
| POST | `/schedules/hide` | `{ids[]}` → `{hidden}` | SCH-04 |
| POST | `/schedules/x-native/sync` | `{profile_id}` → `202 JobRef` | SCH-04 |
| GET | `/schedules/x-native/live` | `?profile_id` → `202 JobRef`（結果 `items:[{body_head, run_at, media_count}]`） | SCH-05 |
| POST | `/schedules/x-native/cancel-all` | `{profile_id, confirm:"DELETE"}` → `202 JobRef` | SCH-05 |

`PostIn` の検証: `body` と `template_source` のどちらか 1 つ。`poll` はメディア・`x_native` と併用不可。`x_native` は `kind="post"` で `thread` 無しだけ。`preview_token` は 30 分で失効し、内容が変われば 400 `PREVIEW_STALE`。

### 2.6 定時ランダム・テンプレ・メディア（新）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| GET/POST | `/random-rules` | `RuleIn{profile_id, name, source_kind, source, timing, jitter_min, min_repeat_h, mode, target, community_url?, horizon_days?}` → `RuleOut` | SCH-08〜12 |
| PATCH/DELETE | `/random-rules/{id}` | | SCH-08 |
| POST | `/random-rules/{id}/duplicate` | → `RuleOut`（`enabled=false`） | SCH-08 |
| POST | `/random-rules/{id}/enable`, `/random-rules/{id}/disable` | → `RuleOut` | SCH-08, SCH-12 |
| GET | `/random-rules/{id}/preview` | `?days=7` → `{times:[datetime]}` | SCH-10 |
| GET/POST | `/templates` | `?q&group_id&page` / `{body, group_id?, tags[], media_ids[]}` | SCH-13, PST-17 |
| PATCH/DELETE | `/templates/{id}` | | SCH-13 |
| POST | `/templates/bulk-create` | `{text, split:"blank_line"\|"line", expand_spin, group_id, dry_run}` → `{created, skipped_duplicates, items_preview[]}` | SCH-14, AI-03 |
| POST | `/templates/bulk` | `{ids[], op:"move"\|"delete"\|"export", params}` | SCH-16 |
| GET | `/templates/export` | `?format=zip\|json&ids&group_id` → ファイル | SCH-15 |
| POST | `/templates/import` | multipart → `{created, skipped}` | SCH-15 |
| GET/POST | `/template-groups` | `{name}` | SCH-13 |
| PATCH | `/template-groups/{id}` | `{name?, sort_order?}` | SCH-13 |
| DELETE | `/template-groups/{id}` | `?contents=move\|delete` | SCH-13 |
| POST | `/template-groups/reorder` | `{ordered_ids[]}` | SCH-13 |
| GET | `/media` | `?group_id&page` → `Page[MediaOut{id, kind, sha256, width?, height?, duration_s?, group_id, used_by_pending}]` | SCH-17 |
| POST | `/media` | multipart か `{paths[]}` → `{created[], deduped[]}` | SCH-17, PST-07 |
| POST | `/media/import-folder` | `{dir, group_id, recursive}` → `202 JobRef` | SCH-17 |
| PATCH/DELETE | `/media/{id}` | `DELETE ?force=1` で使用中も消す | SCH-17 |
| GET/POST | `/media-groups` | `{name}` | SCH-17 |

### 2.7 ジョブ・通知・イベント（新）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| GET | `/jobs` | `?status&type&profile_id&batch_id&page` → `Page[JobOut]` | ACT-06 |
| GET | `/jobs/{id}` | → `JobOut` | ACT-06 |
| GET | `/jobs/{id}/events` | → `[{at, level, message}]` | ACT-06 |
| POST | `/jobs/{id}/cancel` | → `{canceled\|cancel_requested}` | ACT-06 |
| GET | `/jobs/batches/{batch_id}` | → `{total, by_status:{…}, items:[JobOut]}` | ACT-06 |
| POST | `/jobs/batches/{batch_id}/cancel` | → `{canceled, cancel_requested}` | ACT-06 |
| GET | `/events` | SSE。イベント: `job.progress`, `job.finished`, `health.changed`, `notification`, `search.updated`, `browser.started`, `browser.closed` | UI-11, ACT-06 |
| GET | `/notifications` | `?unread&page` → `Page[NotificationOut]` | UI-11 |
| POST | `/notifications/read` | `{ids[] \| "all"}` | UI-11 |
| POST | `/notifications/discord/test` | → `{ok, status}` | ADM-06 |

### 2.8 検索・監視・分析（新）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| GET/POST | `/searches` | `SearchIn{name, source, query?, accounts?, list_ref?, tab, pages, reader_profile_id, filters, sort, auto_interval_min?, notify_new}` | SRC-01〜04 |
| PATCH/DELETE | `/searches/{id}` | | SRC-01 |
| POST | `/searches/{id}/run` | → `202 JobRef` | SRC-01 |
| GET | `/searches/{id}/results` | `?sort&page&only_new` → `Page[SearchResultOut]`（絞り込みは保存条件で適用） | SRC-01〜03 |
| POST | `/searches/bulk` | `{ids[], set?, replace?:{from,to}, auto?:"pause"\|"resume"}` | SRC-08 |
| POST | `/search-results/{id}/act` | `{profile_id, action:"like"\|"repost"\|"bookmark"\|"reply", body?}` → `202 JobRef`（**1 件・1 アカウントだけ**。配列は受けない） | SRC-07 |
| POST | `/search-results/{id}/hide` | | SRC-07 |
| POST | `/monitor/shadowban` | `{target_handle? \| profile_id?, checker_profile_id?}` → `202 JobRef` | MON-01〜04 |
| GET | `/monitor/shadowban` | `?latest=1&profile_id&page` → `Page[ShadowbanOut]` | MON-07 |
| GET | `/monitor/shadowban/{id}` | → `ShadowbanOut{overall, score, items, evidence, hints, checker}` | MON-05 |
| POST | `/monitor/shadowban/batch` | `{profile_ids[] \| "unchecked"}` → `202 BatchRef` | MON-07 |
| POST | `/monitor/trend-check` | `{urls[], query?, checker_profile_id, depth=40}` → `202 BatchRef` | MON-08 |
| GET | `/monitor/trend-checks` | `?page` | MON-08 |
| GET/POST | `/monitor/imp-alerts` | `{url, threshold, reader_profile_id?}` → `ImpAlertOut` | MON-09 |
| DELETE | `/monitor/imp-alerts/{id}` | | MON-09 |
| POST | `/monitor/imp-alerts/{id}/check-now` | → `202 JobRef` | MON-09 |
| GET | `/analytics/overview` | `?profile_ids&group_id&from&to` | ANA-06 |
| GET | `/analytics/growth48h` | `?profile_ids` | ANA-02 |
| GET | `/analytics/reactions` | `?profile_ids&from&to&bucket=day` | ANA-03 |
| GET | `/analytics/hourly` | `?profile_ids&from&to&metric` | ANA-04 |
| GET | `/analytics/followers` | `?profile_ids&from&to` | ANA-05 |
| POST | `/analytics/refresh` | `{profile_ids[]}` → `202 BatchRef` | ANA-07 |
| POST | `/analytics/summary` | `{profile_ids[], from, to}` → `{summary_md}` | ANA-10 |

### 2.9 AI（新）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| PUT | `/ai/providers/{provider}` | `{auth_kind:"api_key"\|"env", api_key?}` → `{ok, key_hint:"…abcd"}` | AI-01 |
| PATCH | `/ai/providers/{provider}` | `{default_model?, enabled?}` | AI-02 |
| POST | `/ai/providers/{provider}/test` | → `{ok, error?}` | AI-01 |
| GET | `/ai/providers/{provider}/models` | `?refresh=0\|1` → `{models:[id], cached_at}` | AI-02 |
| POST | `/ai/generate` | `{kind, input?, theme?, count, max_chars?, tone?, hashtags?, examples?, provider?, model?}` → `{candidates[], usage}` | PST-16, AI-03, AI-05 |
| GET/PUT | `/ai/instructions` | `{text}` | AI-04 |
| GET | `/ai/usage` | `?month` → `{input_tokens, output_tokens, est_cost?, cap?}` | AI-06 |

### 2.10 設定・システム・ログ（新）

| メソッド | パス | 入力 → 出力 | 機能 |
|---|---|---|---|
| GET | `/settings` | → `{key: value}`（秘密は含まない） | ADM-08 |
| PATCH | `/settings` | `{key: value}`（01 の 3.10 のキーだけ、型を検証） | PLT-12, PRF-28〜33 ほか |
| GET | `/settings/search` | `?q` → `[{key, label, section}]` | UI-13 |
| PUT | `/settings/discord` | `{webhook_url?, kinds[], digest_at?}` | ADM-06 |
| GET/PUT | `/settings/api` | GET は `{enabled, port}`。PUT は API からは 403（UI だけ） | ADM-07 |
| GET | `/palette` | `?q` → `[{kind, id, label, hint}]` | UI-04 |
| GET | `/logs` | `?date&level&kind&q&page` | ADM-03 |
| POST | `/logs/export` | `{from, to}` → ZIP（伏せ字済み） | ADM-03, SEC-05 |
| GET | `/system/info` | → `{version, base_version, camoufox_version, home, disk_usage, db_size}` | PRF-34 |
| POST | `/system/relocate` | `{target_dir}` → `202 JobRef` | PRF-34 |
| GET | `/system/egress` | → `[{host, purpose, enabled}]` | SEC-01 |
| GET | `/system/keystore` | → `{created_at, key_version, ok}` | SEC-09 |
| POST | `/system/keystore/rotate` | → `202 JobRef` | SEC-09 |
| POST | `/system/backup` | `{dest_dir, passphrase}` → `202 JobRef` | 06 の 5 節 |
| POST | `/system/restore` | `{file, passphrase}` → `202 JobRef`（UI だけ。API からは 403） | 06 の 5 節 |
| GET | `/system/registry` | → `{version, engine, keys_ok, keys_failing[]}` | 02 の 5 節 |
| POST | `/system/registry/reload` | → `{version}` | 02 の 5.3 |
| GET | `/system/selector-health` | → `[{key, ok_count, fail_count, last_fail_at}]` | 02 の 5 節 |

**作らないもの**: XDeck の `/x/bulk` 系（一括フォロー・一括削除・一括 DM などの P6 を含む）、`/auth/*`・課金・同期（P5）。

## 3. MCP ツール（API-02）

ベースの `src/mcp_server/server.py`（stdio）と `/mcp`（HTTP）の両方に、同じ関数を登録する（ベースのツールはそのまま残す: `list_profiles`、`launch_profile`、`browser_*` など約 25 個）。新しいツールは REST を呼ぶだけの薄い包み（ベースの `_arequest` と同じ方式）。

| ツール | 中身（REST） | annotations | 備考 |
|---|---|---|---|
| `xam_list_accounts(q?, group_id?, health?)` | GET `/x/profiles` | readOnly | |
| `xam_list_groups()` | GET `/groups` | readOnly | |
| `xam_account_refresh(profile_id)` | POST `/x/profiles/{id}/refresh-info` | `destructiveHint=False, idempotentHint=True` | |
| `xam_post_preview(...)` | POST `/posts/preview` | readOnly | 実行前に必ず呼ぶ |
| `xam_schedule_create(profile_id, body \| template_group_ids, run_at, mode, preview_token)` | POST `/posts` | `destructiveHint=False` | 1 アカウント 1 件。説明文に「利用者に内容を確認してから呼ぶこと」 |
| `xam_schedule_list(mode?, status?)` | GET `/schedules` | readOnly | |
| `xam_schedule_cancel(ids)` | POST `/schedules/cancel` | `destructiveHint=True` | |
| `xam_job_status(job_id)` / `xam_job_list(...)` | GET `/jobs/{id}` / `/jobs` | readOnly | |
| `xam_templates_list(q?, group_id?)` | GET `/templates` | readOnly | |
| `xam_templates_add(body, group_id)` | POST `/templates` | `destructiveHint=False` | |
| `xam_imp_alert_create(url, threshold)` / `xam_imp_alert_list()` | `/monitor/imp-alerts` | 作成 `destructiveHint=False` / 一覧 readOnly | |
| `xam_trend_check(urls, query?, checker_profile_id)` | POST `/monitor/trend-check` | `readOnlyHint=True, openWorldHint=True` | |
| `xam_shadowban_check(target_handle, checker_profile_id?)` | POST `/monitor/shadowban` | `readOnlyHint=True, openWorldHint=True` | |

MCP からは、プロキシのパスワード・Cookie・auth_token・AI キーを取れない（そういうツールを作らない。ベースの `export_cookies` は残るので、06 の 1 節で「MCP を使うときは信頼できるクライアントだけ」と注意を書く）。
