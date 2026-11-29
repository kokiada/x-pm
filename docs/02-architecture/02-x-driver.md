# 02 X 操作層（xdriver）

作成日: 2026-11-29（JST）／ 前提: [00-overview.md](00-overview.md)、[01-data-model.md](01-data-model.md)

X の画面と内部の通信は公開仕様ではない。本書のセレクタ名・URL・内部エンドポイント名は**例（推測）**で、P0〜P1 に自分のブラウザで観測して台帳（5 節）に入れる。XDeck のアプリは見ない・解析しない（競合利用規約 第6条）。

## 1. 役割と範囲

- 対象は **1 アカウントで、ユーザーが起動した操作か、ユーザーが作った予約・ルール**だけ。P6（自動リプ、一括 DM、同内容の複数アカウント投稿、被アクション、一括反応・一括フォロー、一括パスワード変更）のアクションは作らない。
- Captcha、ロック、凍結を**突破・回避しない**。検知したら止めて知らせる（7 節）。

## 2. 構成

```mermaid
flowchart LR
  subgraph Main["メインプロセス"]
    C["XClient<br/>xpm/xdriver/client.py"]
    P["Pacer<br/>xpm/jobs/pacing.py"]
    H["HealthService<br/>xpm/xdriver/health.py"]
    RG["RegistryLoader<br/>xpm/xdriver/registry/"]
  end
  subgraph Runner["runner 子プロセス（プロファイルごと）"]
    PCN["PageController（ベース）<br/>dispatch(action, params)"]
    XA["XActions（x.*）<br/>xpm/xdriver/actions/"]
    SEL["SelectorResolver"]
    IR["InternalRequester<br/>xpm/xdriver/internal.py"]
    DET["Detector<br/>xpm/xdriver/detect.py"]
    EA["EngineAdapter<br/>camoufox / chrome"]
  end
  C -->|"launcher.control(name,'x.post',params)"| PCN
  PCN --> XA
  XA --> SEL
  XA --> IR
  XA --> DET
  XA --> EA
  RG -.台帳 JSON を起動時に渡す.-> XA
  C --> P
  C --> H
```

- **メイン側 `XClient`** は、ブラウザの起動確保（表示中なら借用、なければ裏起動）、ペース待ち、呼び出し、結果の DB 反映、健全性の更新を受け持つ。
- **runner 側 `XActions`** は Playwright を直接触る。ベースの `PageController` にアクションを登録して動く（ベース改変 B-01）。

```python
# src/services/browser/control.py への最小追加（B-01、形だけ）
class PageController:
    _extra: dict[str, Callable[..., Awaitable[Any]]] = {}

    def register_actions(self, prefix: str, obj: object) -> None:
        for name in getattr(obj, "ACTIONS", ()):
            self._extra[f"{prefix}{name}"] = getattr(obj, name)

    async def dispatch(self, action: str, params: dict[str, Any]) -> Any:
        if action in self._extra:
            return await self._extra[action](**params)
        ...  # 既存の ACTIONS の処理
```

runner 起動フック（B-03）が `XActions(context, registry, engine_adapter)` を作り、`register_actions("x.", xactions)` する。制御サーバの受け口（`/action`、`X-Control-Token`、本文 4 MiB まで）はベースのまま使う。**大きなメディアは本文に入れず、ファイルパスで渡す**（runner と本体は同じ PC）。

## 3. エンジン抽象（Camoufox 既定・Chrome は任意）

```python
# xpm/xdriver/engine.py
class EngineAdapter(Protocol):
    name: Literal["camoufox", "chrome"]
    protocol: Literal["juggler", "cdp"]

    async def type_text(self, locator: Locator, text: str) -> None: ...      # 人の入力に近い方法で
    async def paste_text(self, locator: Locator, text: str) -> None: ...     # 長文・絵文字向け
    async def set_files(self, locator: Locator, paths: list[str]) -> None: ...
    async def request_context(self) -> APIRequestContext: ...                # 同じ Cookie・プロキシ
    def capabilities(self) -> set[str]: ...                                   # {'main_world_eval', 'cdp_network', ...}
```

| 項目 | Camoufox（既定） | Chrome（任意） |
|---|---|---|
| 操作プロトコル | Playwright → Juggler | Playwright → CDP |
| 起動 | ベースの `runner.py`（`AsyncCamoufox(persistent_context=True, humanize=True, …)`） | ベースの `chrome_engine.runner`（fingerprint-chromium） |
| 文字入力 | `fill` は「人が貼り付けたのと同じ」動きになる（Camoufox README）。短文は `type_text`＝`press_sequentially`、長文・絵文字は `fill` | `press_sequentially`（1 文字 40〜120 ms のゆらぎ） |
| マウス | `humanize=True`（ベースで既定 ON。myuri が経路を計画） | Playwright 標準＋自前のゆらぎ（推測: 弱い） |
| ページ内 JS | `evaluate` は隔離された世界で動きページから見えない。ページの変数が要るときだけ `mw:` 付き（`main_world_eval=True` が必要） | 通常の `evaluate` |
| 内部リクエスト | `context.request`（Cookie 共有） | 同左 |
| 拡張 | Firefox アドオン（`addons=` に展開済みフォルダ） | Chrome 拡張（推測: ベースは `--disable-extensions` を付けているので要改変） |

- X アクションは**どちらのエンジンでも同じコード**で書き、違いは `EngineAdapter` の中に閉じ込める。
- エンジンはプロファイル作成時に固定（ベースの `engine_locked`）。**既定は Camoufox。Chrome への切替は Koki の判断（07 の 6 節のゲート）を経てから**。切替は「新しい Chrome プロファイルを作って Cookie を移す」手順（`PUT /cookies` で移す）で行い、既存プロファイルのエンジンは変えない。

## 4. 操作の 2 方式

| 方式 | 中身 | 使う場面 | 既定 |
|---|---|---|---|
| ブラウザ方式（DOM） | 画面の要素を探してクリック・入力 | 投稿・予約・設定変更（鍵、言語）・X 純正予約の取消 | **書き込みは常にこちら** |
| 内部リクエスト方式 | ログイン済みセッションで、X の Web が使っている内部 API を同じ Cookie で呼ぶ | フォロワー数などの読み取り、検索の収集、投稿の指標、シャドウバン判定 | 読み取りの既定 |

- 機能 PST-03（通信方式）の「API 方式」は、本アプリでは **「裏起動（画面を出さない）でのブラウザ方式」**として実装する。書き込みを内部リクエストで直接送ることはしない（D-10。人の操作から離れ、壊れたときに気づきにくいため）。
- 内部リクエストで失敗したら、同じ読み取りを DOM で行う（PRF-20 の「失敗分はブラウザへ」）。

### 4.1 内部リクエスト（読み取り）

```python
# xpm/xdriver/internal.py（runner 側）
class InternalRequester:
    async def call(self, op: str, variables: dict, *, timeout_ms: int = 15000) -> dict: ...
    # op は台帳のキー（'user_by_screen_name' など）。URL・クエリID・features・ヘッダの作り方は台帳から
```

- 台帳（5 節）の `internal_ops` に、操作名ごとに「メソッド・パス・必要なヘッダ・変数の形・応答から値を取る JSONPath」を入れる。
- ヘッダの組み立ては、**自分のブラウザが同じ画面を開いたときに送る通信を `page.on("request")` で観測**して、同じ形にする（推測: CSRF 用のトークンは Cookie `ct0` と同じ値をヘッダに付ける形。観測で確認）。
- 観測を自動化する「キャプチャモード」を作る: 台帳更新の作業者がプロファイルを開いて普通に操作すると、`/i/api/` 宛ての通信の「パス・クエリ名・変数のキー・応答のキー」を `registry\captures\<日時>.json` に保存する（値や本文は保存しない）。
- 例（推測）:

| 台帳キー | 用途 | 観測で確かめるもの |
|---|---|---|
| `user_by_screen_name` | ID・表示名・フォロワー数・凍結/鍵 | パス、クエリ ID、応答の中のフォロワー数の場所 |
| `user_tweets` | 自分の直近の投稿と指標（ANA-07） | 同上、表示数の場所 |
| `search_timeline` | 検索の収集（SRC-01、MON-01、MON-08） | 「話題」「最新」の指定方法、カーソル |
| `tweet_detail` | 1 投稿の指標・メディアの元 URL・投稿元（UI-06/07） | 動画の画質一覧、`source` の有無 |
| `list_timeline` / `home_timeline` | リスト・ホームの収集 | — |

### 4.2 DOM 操作（書き込み・読み取りの予備）

- 要素は台帳のキーで指定し、`SelectorResolver` が候補を順に試す（5 節）。
- 1 回の操作の型: **遷移 → 待つ → 状態確認（7 節の検知） → 操作 → 結果の確認**。結果の確認ができない操作は「成功」にしない（`unconfirmed` として扱い、投稿なら自分のタイムラインで照合する）。
- 例: 投稿（`x.post`）

```
1. https://x.com/compose/post を開く（または返信先 URL / コミュニティ URL）
2. detect()          → 異常なら中断（7 節）
3. editor = resolve('compose.editor')；engine.type_text / paste_text
4. メディア: resolve('compose.file_input') に engine.set_files(paths)；アップロード完了表示を待つ（最大 120 秒、動画は 600 秒）
5. 投票: resolve('compose.poll_button') → 選択肢・期間を入力
6. resolve('compose.submit').click()；
7. 送信後の確認: トースト「送信しました」または自分の最新投稿に本文先頭 30 文字が一致 → x_post_id を取得
8. 失敗表示（重複投稿・文字数超過・メディア失敗）を検知 → 対応する error_code
```

### 4.3 アクション一覧（runner 側 `x.*`）

| アクション | 方式 | 引数（主なもの） | 戻り値 | 機能 |
|---|---|---|---|---|
| `x.health_probe` | DOM＋内部 | `deep: bool` | `{state, reason, evidence}` | MON-10、PRF-15/26 |
| `x.login_with_token` | Cookie 注入 | `auth_token, ct0?` | `{state, screen_name}` | PRF-16 |
| `x.login_assist` | DOM | `username, password?, totp_secret?` | `{state}` | PRF-16（保存した資格情報での自動再ログイン。Captcha は人に渡す） |
| `x.read_profile` | 内部→DOM | `screen_name?` | `{user_id, screen_name, name, followers, following, posts, protected, suspended}` | PRF-17/20、ACT-09 |
| `x.post` | DOM | `kind, text, media_paths[], poll?, reply_to_url?, community_url?` | `{x_post_id, url, confirmed}` | PST-03〜08 |
| `x.schedule_native` | DOM | `text, media_paths[], run_at_local` | `{confirmed, x_schedule_hint}` | SCH-01 |
| `x.list_native_schedules` | DOM | — | `[{text_head, run_at, media_count}]` | SCH-04/05 |
| `x.cancel_native_schedule` | DOM | `match: {text_head, run_at}` | `{canceled}` | SCH-04/05 |
| `x.set_protected` | DOM | `on: bool` | `{protected}` | ACT-04 |
| `x.set_language` | DOM | `lang: 'ja'` | `{lang}` | UI-14 |
| `x.read_my_posts` | 内部 | `count` | `[{x_post_id, text, created_at, metrics, has_media}]` | ANA-01/07 |
| `x.read_post` | 内部 | `x_post_id` | `{metrics, media[], source?}` | MON-09、UI-06/07 |
| `x.search` | 内部→DOM | `query, tab, pages` | `[{post…}]` | SRC-01、MON-01/08 |
| `x.read_timeline` | 内部 | `kind: home/list/user, ref, pages` | `[{post…}]` | SRC-01、SCH-09 |
| `x.react` | DOM | `x_post_id, kind: like/repost/bookmark` | `{done}` | SRC-07（1 件ずつ、ユーザーの操作のみ） |
| `x.reply` | DOM | `x_post_id, text` | `{x_post_id}` | SRC-07（ユーザーが書いた返信を 1 件ずつ） |
| `x.download_media` | 内部 | `x_post_id, dest_dir, name_tmpl` | `[{path}]` | UI-07 |
| `x.visible_post_ids` | DOM（読むだけ） | — | `[x_post_id]` | UI-06（見えている投稿。続けて `x.read_post` で via を取る） |
| `x.current` | — | — | `{url, kind: home/post/profile/…, x_post_id?, screen_name?}` | UI-05 |

## 5. セレクタ台帳（版管理）

### 5.1 形式

アプリに同梱する `xpm/xdriver/registry/x-web-<版>.yaml` と、利用者が上書きする `XPM_HOME\registry\overrides.yaml`。起動時に「同梱 → 上書き」の順に重ねる。

```yaml
version: "2026.12.1"          # 台帳の版（年.月.連番）
x_web_observed: "2026-12-01"  # 観測した日
locale_markers: [ja, en]       # 文言で探す候補はこの言語分を持つ
selectors:
  compose.editor:
    candidates:                 # 上から順に試す
      - {by: test_id, value: "tweetTextarea_0"}          # 例（推測）
      - {by: role, role: textbox, name_re: "(いまどうしてる|What is happening)"}
    expect: {visible: true}
  compose.submit:
    candidates:
      - {by: test_id, value: "tweetButton"}              # 例（推測）
      - {by: role, role: button, name_re: "^(ポストする|Post)$"}
    expect: {enabled: true}
markers:                         # 7 節の検知に使う
  url.login_flow: ["/i/flow/login", "/login"]
  url.access_check: ["/account/access"]
  text.suspended: ["アカウントは凍結されています", "Account suspended"]
internal_ops:
  user_by_screen_name:
    method: GET
    path_tmpl: "/i/api/graphql/{query_id}/UserByScreenName"   # 例（推測）
    query_id: "<観測値>"
    features: {}                # 観測値
    pick:
      followers: "$.data.user.result.legacy.followers_count"   # 例（推測）
```

### 5.2 解決のしかた

```python
class SelectorResolver:
    async def resolve(self, page: Page, key: str, *, timeout_ms: int = 10000) -> Locator: ...
    # 候補を順に試し、最初に expect を満たしたものを返す。当たった候補の番号を selector_health に記録
```

- 1 番目の候補が外れて 2 番目以降で当たった → `warn` を記録（壊れる前触れ）。
- 全滅 → `SELECTOR_NOT_FOUND`（8 節）。そのジョブは失敗、同じキーで 24 時間に 3 回全滅したら**そのキーを使う機能を一時停止**し、通知「X の画面が変わった可能性」。

### 5.3 X の画面が変わったときの直し方（運用手順）

1. 通知かログの `SELECTOR_NOT_FOUND` / `INTERNAL_SCHEMA_CHANGED` で気づく。設定 ›「X 操作の診断」で、キーごとの成功・失敗（`selector_health`）を見る。
2. 診断画面の「確認用に開く」で、対象プロファイルを表示起動し、問題の画面を開く。
3. 「キャプチャモード」（4.1）で通信の形を保存する。DOM は開発者ツール（Firefox）で属性を確かめる。
4. `overrides.yaml` に新しい候補を**先頭に追加**（古い候補は消さない）。内部 API はクエリ ID・JSONPath を更新。
5. 設定 ›「台帳を再読み込み」（runner は次回起動から反映。起動中の runner には `x.reload_registry` を送る）。
6. 回帰テスト（07 の 4 節、実アカウントを使わない「読み取りだけ」のスモーク）を流す。
7. 落ち着いたら同梱の台帳に取り込み、版を上げる（`version`）。

## 6. ペースと上限（PST-05、ACT-05、SEC-10）

すべて**既定は保守的**。値は X の公式な上限ではなく、本アプリの安全側の既定（推測）。設定で変えられるが、既定より攻めた値にすると注意を出す。

| 設定キー | 既定 | 意味 |
|---|---|---|
| `pacing.action_gap_s` | `[2, 5]`（一様乱数） | 同じブラウザ内の操作と操作の間 |
| `pacing.write_gap_per_account_s` | `[60, 180]` | 同じアカウントの書き込み（投稿・設定変更）の最短間隔 |
| `pacing.read_gap_per_account_s` | `[1, 3]` | 内部リクエストの読み取り間隔（PRF-20 の 0.3 秒/件より遅く） |
| `pacing.account_switch_gap_s` | `[5, 20]` | 別アカウントのジョブへ移るときの待ち（同じプロキシのとき） |
| `pacing.max_posts_per_account_day` | 30 | 1 アカウントの 1 日の投稿上限（本アプリ経由のもの）。超えた予約は `skipped` |
| `pacing.max_reads_per_account_hour` | 300 | 読み取り（内部リクエスト）の上限 |
| `pacing.same_text_guard_h` | 24 | 同じ `content_hash` を**別アカウント**で使えない時間（同文ガード。PST-01 を作らない代わりの守り） |
| `pacing.parallel_accounts` | 2 | 同時に動かすアカウント数（PST-05 の「並列数」。上限 5） |

- **トークンバケット**: アカウントごと・プロキシごとに「書き込み」と「読み取り」の 2 つ。`Pacer.acquire(profile_id, kind)` が待ち時間を返し、ワーカーは `asyncio.sleep` で待つ。
- **同じアカウントで 2 つのジョブを同時に走らせない**（profile_locks）。
- 429（レート制限）を受けたら、そのアカウントの読み取りを 15 分止め、`rate_limited` にする（7 節）。

## 7. 異常の検知と健全性

### 7.1 検知の材料（`Detector.detect(page) -> Detection`）

| 種類 | 材料（例・推測。台帳の `markers` で持つ） | 状態 |
|---|---|---|
| 要ログイン | URL が `/i/flow/login` 等に飛ぶ／Cookie `auth_token` が無い／内部 API が 401 | `needs_login` |
| ロック（本人確認） | URL `/account/access`／本人確認の画面 | `locked` |
| Captcha | 認証パズルの iframe が出る（推測: 外部の認証パズル事業者のドメイン） | `captcha` |
| 凍結 | 自分のプロフィールに凍結の表示／内部 API の応答で凍結の印 | `suspended` |
| 機能制限 | 「一部の機能が一時的に制限」等の表示 | `restricted` |
| レート制限 | HTTP 429／「後でもう一度」の表示 | `rate_limited` |
| プロキシ不良 | 起動時の出口 IP 取得失敗（ベースの `exit_ip()` が例外）／接続エラー | `proxy_error` |

`detect()` は**すべての X アクションの前後**で呼ぶ。`ok` 以外なら、その場で中断して `XDriverError(code=…)` を返す。**突破のための操作（パズルを解く、別経路で迂回する）は実装しない。**

### 7.2 健全性の状態遷移

```mermaid
stateDiagram-v2
  [*] --> unknown
  unknown --> ok: health_probe 成功
  unknown --> needs_login: 未ログイン検知
  ok --> needs_login: セッション切れ
  ok --> locked: 本人確認画面
  ok --> captcha: 認証パズル
  ok --> suspended: 凍結表示
  ok --> restricted: 機能制限表示
  ok --> rate_limited: 429 / 制限表示
  ok --> proxy_error: 出口 IP 取得失敗
  needs_login --> ok: auth_token 再ログイン / 手動ログイン後の probe 成功
  locked --> ok: 利用者が手動で解除 → probe 成功
  captcha --> ok: 利用者が手動で解決 → probe 成功
  restricted --> ok: probe 成功（自動で 6 時間ごとに再確認）
  rate_limited --> ok: 15 分後の probe 成功
  proxy_error --> ok: プロキシ復旧後の probe 成功
  suspended --> ok: probe 成功（異議申し立て後など）
```

- 状態が `ok` 以外のアカウントには、**新しいジョブを入れない**（`rate_limited` と `proxy_error` は自動の再確認ジョブだけ入れる）。
- 状態が変わるたびに `health_events` に記録し、通知を出す（`locked`、`captcha`、`suspended` は OS 通知と Discord も。設定で選択）。
- 一覧のアイコン（PRF-15）: `ok`=緑、`needs_login`=黄、`suspended`=赤、`locked`/`captcha`=橙、`restricted`/`rate_limited`=灰の時計、`proxy_error`=灰の線、`is_protected`=鍵（状態と別に重ねて出す）。

### 7.3 手動で解決させる流れ

`locked` / `captcha` を検知したら、そのプロファイルを**表示起動**（裏起動中なら止めて表示で開き直す）し、通知「本人確認が必要です。ブラウザで解決したら『解決した』を押してください」を出す。押されたら `x.health_probe` を流す。

## 8. エラーコードとリトライ

| コード | 意味 | リトライ | 健全性 |
|---|---|---|---|
| `NEEDS_LOGIN` | 未ログイン | しない | needs_login |
| `ACCOUNT_LOCKED` | 本人確認 | しない | locked |
| `CAPTCHA` | 認証パズル | しない | captcha |
| `SUSPENDED` | 凍結 | しない | suspended |
| `RESTRICTED` | 機能制限 | しない | restricted |
| `RATE_LIMITED` | 429 等 | 15 分後に 1 回（予約は猶予内なら） | rate_limited |
| `PROXY_ERROR` | プロキシ不良 | 5 分後に 1 回 | proxy_error |
| `LAUNCH_FAILED` | ブラウザ起動失敗（ベースの `LAUNCH_FAILED:`） | 1 分後に 1 回 | 変えない |
| `SELECTOR_NOT_FOUND` | 画面要素が見つからない | しない（5.2） | 変えない |
| `INTERNAL_SCHEMA_CHANGED` | 内部 API の形が違う | DOM で 1 回 | 変えない |
| `X_REJECTED` | X が拒否（重複投稿、文字数、メディア不可） | しない | 変えない |
| `UPLOAD_TIMEOUT` | メディアのアップロードが終わらない | 1 回 | 変えない |
| `UNCONFIRMED` | 送信したが成功を確かめられない | **しない**（二重投稿を避ける）。照合ジョブで後から確認 | 変えない |
| `TIMEOUT` | 操作の時間切れ | 1 回 | 変えない |
| `NEEDS_USER` | パスワード再入力など、人の操作が必要（自動で入力しない） | しない。表示起動して利用者に任せる | 変えない |
| `READ_FAILED` | 内部リクエストと DOM の両方で読めない | しない | 変えない |
| `NO_TEMPLATE_AVAILABLE` | 抽選できるテンプレが無い（同文ガード・SCH-11 で全部除外） | しない（予約は `skipped`） | 変えない |
| `SAME_TEXT_BLOCKED` | 別アカウントで 24 時間以内に同じ本文を投稿済み（同文ガード） | しない | 変えない |
| `SAME_ACCOUNT` | 対象と検査用が同じアカウント（MON-02） | しない | 変えない |
| `PROFILE_BUSY` | そのプロファイルで別のジョブ・手動操作中（ベースの `ProfileBusyError`） | 待ち行列で待つ（04 の 5 節） | 変えない |
| `EXPIRED` | 猶予（`not_after`）を過ぎた（SCH-20） | しない | 変えない |
| `CANCELED` | 利用者が中止 | — | — |

- リトライは**冪等なものだけ**。投稿系は「送信ボタンを押す前」に失敗したときだけ再試行する。押した後の失敗は `UNCONFIRMED` にして、自分の最新投稿との照合ジョブ（`post_reconcile`、5 分後）で確かめる。

## 9. セッション（Cookie・auth_token）

- ブラウザのセッションは、ベースどおり**永続コンテキスト**（`camoufox_data\<名前>\`）に保存される。PRF-27 の「保存間隔」は、Firefox の Cookie 書き込みに任せる（推測: 停止時と定期に書かれる）。本アプリは停止時の暗号化（01 の 4.4）だけ行う。
- auth_token ログイン（`x.login_with_token`）: ブラウザの Cookie に `auth_token`（ドメイン `.x.com`、`httpOnly`、`secure`）を入れて `https://x.com/home` を開き、`health_probe`。成功したら `ct0` などは X が発行する。入れた auth_token は `secrets` にも保存（再ログイン用）。
- ベースの Cookie 入出力（JSON・Netscape、停止中にヘッドレスで開く `cookie_tool.py`）は、そのまま一括書き出し（PRF-22）と取り込みに使う。
- 自動再ログイン（Q-05）: X のユーザー名、パスワード、TOTP シークレットを `secrets` に保存する（01 の 4 節と同じ AES-256-GCM＋DPAPI）。`health_probe` が `needs_login` になったとき（起動時・ジョブ前・定期確認）、保存があれば `x.login_assist` を 1 回試みる。流れは ID → パスワード → 2FA（TOTP を `pyotp` 相当で 6 桁作る、推測: ライブラリは P1 で決める）。成功したら `health_state=ok`。CAPTCHA・本人確認・ロックが出たら**そこで止めて人に渡す**（自動では解かない、02 の 7.3）。資格情報が無いアカウントは、今までどおり手動または auth_token でログインする。

## 10. 起動フック（runner_hooks）

```python
# xpm/runner_hooks.py（runner 子プロセスで呼ばれる。B-03）
def extend(profile_dir: str, launch_config: dict) -> None:
    opts = _read_json(os.path.join(profile_dir, "xpm_launch.json"))   # 本体が spawn 前に書く
    if opts.get("addons"):
        launch_config["addons"] = opts["addons"]                     # 展開済み Firefox アドオンのパス
    if not opts.get("adblock", False):
        launch_config["exclude_addons"] = [DefaultAddons.UBO]        # PRF-32 既定 OFF
    if opts.get("firefox_user_prefs"):
        launch_config.setdefault("firefox_user_prefs", {}).update(opts["firefox_user_prefs"])  # PRF-30/31（camoufox 0.5.9 の launch_options にある引数）
    if opts.get("block_images"):
        launch_config["block_images"] = True                         # 裏起動の読み取りジョブで軽くする
    if opts.get("headless") is not None:
        launch_config["headless"] = opts["headless"]
```

`xpm_launch.json` の例:

```json
{"addons": ["C:/Users/k/AppData/Local/x-pm/extensions/3"],
 "adblock": false,
 "headless": true,
 "block_images": true,
 "firefox_user_prefs": {"media.autoplay.default": 5},
 "registry_version": "2026.12.1"}
```

- uBlock Origin は Camoufox では既定で入る（Camoufox README）。XDeck では広告ブロックの既定が「無効」なので、本アプリも既定 OFF（`exclude_addons`）にする。ON にすると X のプロモ投稿も隠れる（uBO の既定リストの範囲。推測）。
- `firefox_user_prefs`、`exclude_addons` は camoufox 0.5.9 の起動引数（`utils.py` の `launch_options`）。版を上げるときは 06 の 6 節の手順で確かめる。
