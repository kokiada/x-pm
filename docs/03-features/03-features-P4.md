# 03-P4 仕上げ（個人用ビルド・操作性・AI・管理・API）

作成日: 2026-11-29（JST）／ 対象機能 25 件 ／ WBS: 17.1（個人用ビルドに読み替え）, 3.x（UI 仕上げ）, 10.x（AI）, 11.2（拡張）, 19.x（管理・設定）, 18.x（API・MCP）, 20.1（個人用の安全確認）

**前提**: 個人で使うための仕上げ。配布・自動更新・署名・利用者管理・サーバー送信は作らない（P5）。

## 1. 画面

### S-30 コマンドパレット（Ctrl+K）

```
┌──────────────────────────────────────────────┐
│ 🔍 alp                                        │
├──────────────────────────────────────────────┤
│ 最近  ▸ @alpha を開く                          │
│ 機能  ▸ 投稿を作る        ▸ シャドウバン判定    │
│ 画面  ▸ 予約 › このアプリの予約                 │
│ @     ▸ 🖼 Alpha @alpha  ▸ 🖼 Alpaca @alpaca   │
│                       ↑↓ 選ぶ  Enter 決定  Esc  │
└──────────────────────────────────────────────┘
```

### S-31 コンパニオンバー（UI-05 の代わり）

X のページの中にバーを差し込まず（D-12）、アプリ側に小さな常に手前のウィンドウを出し、表示中のブラウザの右下に寄せる（Win32 `SetWindowPos`、D-11 のドックと同じ仕組み）。

```
┌ @alpha ・ x.com/alpha/status/18… ───── ─ ✕ ┐
│ [⟳ 情報更新] [あ 日本語化] [🔒 鍵] [🔓 外す]   │
│ [🔑 自動ログイン] [🛡 判定] [via] [⤓ 保存]     │
│ [↗ 既定のブラウザで開く] [⌂ 管理画面]          │
│ 直近: via 12 件取得 ・ 保存 4 件               │
└──────────────────────────────────────────────┘
```

XDeck の操作バーのうち、フォロー一括削除・ポスト一括削除・ウェルカムメッセージ・いいねした人に DM は P6 / 範囲外なので置かない。

### S-32 AI で投稿文を作る

```
┌ AI で投稿文を作る ─────────────────────────────────────────────┐
│ 接続 [Claude ▼] モデル [一覧から ▼ ⟳]   今月の概算 ¥…（推測値）   │
│ テーマ・指示 [冬の新作スイーツの告知                         ]  │
│ 件数 [10]  最大文字数 [140]  口調 [ていねい ▼]  ハッシュタグ [#新作] │
│ 文体の参考（最大 10）[＋]                                        │
│                                              [作る]             │
├────────────────────────────────────────────────────────────────┤
│ ☑ 1) …（編集可）                          124 字                │
│ ☐ 2) …                                     98 字                │
│ 選択 6 件: タグ [冬] → グループ [告知 ▼] に [テンプレ登録]        │
└────────────────────────────────────────────────────────────────┘
```

## 2. 主な流れ

### 2.1 AI 生成

```mermaid
sequenceDiagram
  participant UI as S-32
  participant AI as AiService
  participant K as SecretRepository
  participant P as Anthropic/OpenAI
  UI->>AI: generate(kind, params)
  AI->>AI: 共通の指示（AI-04）＋テンプレートで指示文を作る
  AI->>K: get(provider の API キー)
  AI->>P: HTTPS（キーはヘッダーだけ、ログに出さない）
  P-->>AI: 文案、トークン数
  AI->>AI: ai_generations に記録（キーは記録しない）
  AI-->>UI: 候補[]
```

## 3. 機能

### PLT-01 Windows 個人用ビルド

- **目的**: 自分の Windows 10/11（64bit）で、ダブルクリックで起動できる形にする（XDeck のインストーラ配布の個人版の読み替え）。
- **流れ**: 06 の 4 節。PyInstaller の one-folder（推測: Flet・Playwright を同梱できるかは P4 の最初に確かめる。駄目なら「同梱 Python ＋ 起動用 .cmd」にする）。Camoufox のブラウザ本体は同梱せず、初回起動時に `camoufox fetch` 相当で取得（ベースと同じ）。管理者権限は不要、データは `%LOCALAPPDATA%\XAM`。
- **画面**: 初回起動のウィザード: ブラウザ取得の進み具合 → 鍵の作成（SEC-09）→ FoxProfile の取り込み（あれば）。設定 › 起動「Windows のログイン時に起動」（`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`）、「トレイに常駐」。
- **受入基準**:
  - AC1: Python が入っていない Windows 11 で、フォルダをコピーして起動できる。
  - AC2: 管理者権限なしで起動・ブラウザ取得ができる。
  - AC3: 「ログイン時に起動」を ON にすると、再ログイン後にトレイに出る。

### UI-04 コマンドパレット

- **目的**: Ctrl+K で、機能・画面・@ID を探して開く。
- **画面**: S-30。
- **流れ**: Flet のキーボードイベント（`page.on_keyboard_event`）で Ctrl+K（推測: flet 1.1.4 での名前は P4 で確認）。候補 = 機能の一覧（コマンドの登録表）＋画面＋`x_accounts.screen_name`/`display_name`/`profiles.name`。前方一致 > 部分一致 > ローマ字かな（推測: かな読みの一致は入れない。必要なら後で）。最近使った 10 件を `settings.palette.recent` に。
- **API**: `GET /api/v1/palette?q=` → `[{kind:"command"|"page"|"profile", id, label, hint}]`。
- **受入基準**:
  - AC1: Ctrl+K で開き、`alp` で @alpha が出て Enter で開く。
  - AC2: ↑↓ で選べて Esc で閉じる。

### UI-05 コンパニオンバー（X ページ内の操作バーの代わり）

- **目的**: 表示中の X のページに対して、よく使う操作を近くのボタンで行う。
- **画面**: S-31。設定 › コンパニオンバー: 表示する / しない、ボタンの表示・非表示。
- **流れ**: 前面のブラウザのウィンドウ（`running_profile_names` と Win32 の前面ウィンドウの照合）に合わせて、対象のプロファイルを切り替える。今の URL は `x.current`（02 の 4.3）。各ボタンは、それぞれの機能のジョブを**借用起動**で入れる（ACT-09、UI-14、ACT-04、PRF の auth_token ログイン、MON-01、UI-06、UI-07）。「既定のブラウザで開く」は今の URL を `os.startfile`。
- **API**: `GET /api/v1/x/current?profile_id=` → `{url, kind:"post"|"profile"|"other", x_post_id?, screen_name?}`。
- **受入基準**:
  - AC1: ブラウザを動かすとバーがついてくる（1 秒以内）。
  - AC2: X の投稿ページで [⤓ 保存] を押すと、その投稿のメディアが保存される。
  - AC3: ページの DOM にアプリ由来の要素が増えない（開発者ツールで確認）。

### UI-06 投稿元（via）表示

- **目的**: 投稿がどのクライアントから出されたか（例「Twitter for iPhone」）を見る。
- **流れ**: [via] で、今見えている投稿の ID を DOM から集める → 内部リクエストで投稿の詳細を読み、`source` の項目を取り出す（推測: 内部データに今も入っているかは P4 で観測。入っていなければこの機能は「取得できない」と表示して終わる）→ コンパニオンバーの一覧に「@user ・ 本文の先頭 ・ via」と出す。ページには差し込まない（D-12）。上限は 15 分に 180 件（XDeck の記載。X の制限に合わせたものと推測）を `Pacer` のバケットで守る。
- **データ**: `x_posts_seen.via_source`（自分の投稿だけ保存）。
- **API**: `POST /api/v1/x/via {profile_id}` → `{items:[{x_post_id, screen_name, via}], remaining}`。
- **受入基準**:
  - AC1: 見えている投稿の via が一覧に出る。
  - AC2: 15 分に 180 件を超えると「あと N 分」と出て止まる。

### UI-07 画像・動画の保存

- **目的**: 投稿の画像を原寸、動画を最高画質の mp4 で保存する。
- **画面**: コンパニオンバーの [⤓ 保存]、メディア画面の「URL から保存」（投稿 URL を貼る）。
- **流れ**: `x.download_media(x_post_id)`: 内部リクエストでメディアの一覧を取る → 画像は `pbs.twimg.com/media/...` に `name=orig`（推測: 原寸の指定。P4 で確認）、動画は mp4 の候補のうち bitrate が最大のもの → アプリ側でダウンロード（ブラウザと同じプロキシを通す）。ファイル名 `<handle>_<投稿ID>_<連番>.<ext>`、同名は飛ばす。通知は 1 投稿 1 回。
- **データ**: `downloads`。
- **API**: `POST /api/v1/x/media/save {profile_id, url | x_post_id}` → `{saved:[path], skipped:[path]}`。
- **エラー**: 鍵アカウントで見られない → `X_REJECTED`。HLS のみの動画（推測） → 「mp4 が無い」と表示。
- **受入基準**:
  - AC1: 画像 4 枚の投稿で、4 ファイルが原寸で保存される。
  - AC2: もう一度保存すると、すべて「飛ばした」になる。
  - AC3: 動画は複数画質のうち最高の mp4 が保存される。

### UI-08 保存先設定

- **目的**: 保存先のフォルダと、投稿者ごとのフォルダ分けを決める。
- **画面**: 設定 › 保存場所: フォルダ（既定 `%USERPROFILE%\Downloads\XAM`）、「投稿者ごとにフォルダを分ける」。
- **入力・検証**: 書き込めるフォルダか確かめる。
- **データ**: `settings.downloads.dir`、`settings.downloads.per_author`。
- **受入基準**:
  - AC1: フォルダ分け ON で `…\XAM\<handle>\` に保存される。

### UI-09 外観（ライト / ダーク）

- **目的**: 明るい・暗い・Windows に合わせる、を選ぶ。
- **流れ**: Flet の `page.theme_mode`（LIGHT / DARK / SYSTEM）。
- **データ**: `settings.ui.theme`。
- **受入基準**:
  - AC1: 切り替えがすぐ反映され、再起動後も保たれる。

### UI-10 UI スタイル切替

- **目的**: 2 つの見た目（既定の「すっきり」と「やわらか」）を切り替える。XDeck の見た目は真似しない（色・形は自前で決める）。
- **流れ**: `xam/ui/theme.py` に 2 つの `ft.Theme`（色・角の丸み・影・余白）を定義し、`settings.ui.style` で選ぶ。
- **受入基準**:
  - AC1: 切り替えると、全画面の色と角の丸みが変わる。

### UI-13 設定内検索

- **目的**: 設定画面の上の検索欄で、項目を探す（例: プロキシ / 同時起動 / Cookie）。
- **流れ**: 設定項目ごとに `SettingDef(key, label, section, keywords[])` を登録し、label・keywords・section で部分一致。当たった項目へスクロールして一瞬強調。
- **API**: `GET /api/v1/settings/search?q=` → `[{key, label, section}]`。
- **受入基準**:
  - AC1: 「同時」で「同時に開けるブラウザ数」が見つかる。
  - AC2: 該当なしなら「見つかりません」。

### PST-16 AI カード（作成・言い換え）

- **目的**: 投稿作成画面で、本文が空ならテーマから作り、あれば言い換え案を出す。
- **画面**: S-10 の [AI カード]: 空なら「テーマ」欄、あれば「言い換え N 件」。候補をクリックで本文に入る。
- **流れ**: 2.1（`kind = from_theme | paraphrase`）。AI の接続が無ければ AI-01 の画面へ案内。
- **API**: `POST /api/v1/ai/generate {kind, input, count, max_chars, tone?}` → `{candidates[], usage:{input_tokens, output_tokens}}`。
- **受入基準**:
  - AC1: 本文ありで 3 件の言い換えが出て、選ぶと本文が置き換わる。
  - AC2: 接続が無いと設定へ案内される。

### ANA-10 AI 分析要約

- **目的**: 分析の数字を AI に要約させる（推測: XDeck は画面仕様を公開していない。内容はこの設計で決めたもの）。
- **画面**: S-22 の [AI で要約]。期間とアカウントは今の選択。
- **流れ**: 集計値（アカウント別の合計、上位 5 投稿の本文の先頭 50 字と数字、時間帯別の上位）だけを送る。トークン・Cookie・プロキシ情報は送らない。
- **API**: `POST /api/v1/analytics/summary {profile_ids[], from, to}` → `{summary_md}`。
- **受入基準**:
  - AC1: 要約が 1 分以内に出る。
  - AC2: 送った内容（`ai_generations.request_json`）に秘密が含まれない。

### AI-01 AI の接続（Claude / OpenAI）

- **目的**: AI の API キーを登録し、接続を確かめる。
- **画面**: 設定 › AI: プロバイダごとに「API キー」か「環境変数を使う」（`ANTHROPIC_API_KEY` / `OPENAI_API_KEY`）、[接続テスト]。XDeck の「Claude にブラウザでログイン（公式 CLI 経由）」は作らない（個人用には API キーで足りる。推測: CLI 経由の認証の扱いが利用規約上どうかを確かめていないため）。
- **流れ**: キーは `SecretRepository`（DPAPI ＋ AES-GCM、01 の 4 節）。テストはモデル一覧の取得が成功すれば OK。
- **データ**: `ai_providers`、`secrets(kind='ai_key')`。
- **API**: `PUT /api/v1/ai/providers/{provider} {auth_kind, api_key?}`、`POST /ai/providers/{provider}/test`。
- **エラー**: 401 → 「キーが違う」、ネットワーク → 「つながらない」。
- **受入基準**:
  - AC1: 正しいキーでテストが成功し、違うキーで失敗する。
  - AC2: キーは画面・ログ・書き出しに平文で出ない（下 4 文字だけ表示）。

### AI-02 AI モデル選択

- **目的**: 使えるモデルを一覧から選ぶ。
- **流れ**: 各社のモデル一覧 API（Anthropic `GET /v1/models`、OpenAI `GET /v1/models`）を 1 時間キャッシュ（`ai_providers.models_cache_json`）、[⟳] で取り直し。手入力も可。既定は一覧の先頭ではなく、利用者が一度選んだもの（XDeck の既定モデル名はこちらでは固定しない）。権限の無いモデルで 403/404 → 「このモデルは使えません」。
- **API**: `GET /api/v1/ai/providers/{provider}/models?refresh=0|1`、`PATCH /ai/providers/{provider} {default_model}`。
- **受入基準**:
  - AC1: 接続後、モデルの一覧が出て選べる。
  - AC2: 1 時間以内の再表示は API を呼ばない。

### AI-03 投稿文のまとめ生成

- **目的**: テーマ・指示から 1〜100 件の文案を作り、選んだものをテンプレに登録する。
- **画面**: S-32。口調 6 種（くだけた / ていねい / 明るく勢い / 専門家風 / エピソード風 / 問いかけで終える）、最大文字数（既定 140）、ハッシュタグ、文体の参考（最大 10）。
- **流れ**: 2.1（`kind = bulk_posts`）。出力は JSON の配列で返させ、形が違えば 1 回だけ作り直し。件数が多いときは 20 件ずつに分けて呼ぶ。文字数超えは赤く表示（自動で切らない）。登録は SCH-14 の重複除去を通す。
- **API**: `POST /api/v1/ai/generate {kind:"bulk_posts", theme, count, max_chars, tone, hashtags[], examples[]}`、`POST /templates/bulk-create`（登録）。
- **受入基準**:
  - AC1: 10 件指示で 10 件出る。
  - AC2: 6 件選んで登録すると、指定グループに 6 件増える。

### AI-04 共通の指示

- **目的**: 毎回の生成に足す前置き（口調・NG 語・商品名・立場）を決める。
- **画面**: 設定 › AI「共通の指示」（最大 2,000 文字）。
- **データ**: `settings.ai.instructions`。
- **API**: `GET/PUT /api/v1/ai/instructions`。
- **受入基準**:
  - AC1: NG 語を指示すると、生成結果にその語が含まれにくくなる（目視で 10 件確認）。

### AI-05 返信案・DM 文面・bio・リライト

- **目的**: 返信案、DM の文面、プロフィール文、伸びた投稿の書き直しを AI で作る。
- **画面**: S-32 のタブ「返信案」（元の投稿 URL か本文）、「DM 文面」、「プロフィール文」、「リライト」。結果は**コピーして使う**だけで、DM の送信・一括送信はしない（P6）。返信案は SRC-07 のリプ欄にも出す。
- **API**: `POST /api/v1/ai/generate {kind:"reply"|"dm_text"|"bio"|"rewrite", input, count}`。
- **受入基準**:
  - AC1: 投稿 URL から返信案が 3 件出る。
  - AC2: DM 文面のタブに送信ボタンが無い。

### AI-06 AI の利用料は自分の負担

- **目的**: AI の料金は Anthropic / OpenAI の自分のアカウントに請求される、と分かるようにし、使いすぎを防ぐ。
- **画面**: 設定 › AI に注意書き。今月のトークン数の合計（`ai_generations`）と概算金額（単価は利用者が入力。推測: 公式価格を自動で取らない）。月の上限トークン数（任意）を超えたら生成を止める（Q-04）。
- **受入基準**:
  - AC1: 上限を超えると生成ボタンが止まり、理由が出る。

### PRX-08 拡張機能の取り込み（Firefox アドオン）

- **目的**: ブラウザに拡張機能を入れる。Camoufox は Firefox 系なので、XDeck の「Chrome 拡張」は **Firefox アドオン**に読み替える。
- **画面**: 管理画面 › 拡張機能: [フォルダから] [.xpi / .zip から] [AMO の URL から]（推測: addons.mozilla.org からの .xpi の取得 URL の形は P4 で確認）、「既定で全プロファイルに読み込む」、プロファイルごとの ON/OFF、「動作は保証しない」の注意。
- **流れ**: 取り込んだものは `XAM_HOME\extensions\<id>\` に展開（`manifest.json` が必須。camoufox 0.5.9 の `addons.confirm_paths` が展開済みフォルダを要求することを確認済み）。起動時に `runner_hooks` が `launch_config["addons"]` に、そのプロファイルで有効なフォルダを足す（02 の 10 節）。変更は次の起動から。Camoufox 既定の uBlock Origin は既定 OFF（02 の 10 節、`exclude_addons`）。Chrome エンジンにしたとき（Q-03）だけ `chrome_unpacked` を使う。
- **データ**: `extensions`、`profile_extensions`。
- **API**: `GET/POST /api/v1/extensions`（multipart か `{path|url}`）、`PATCH/DELETE /extensions/{id}`、`PUT /x/profiles/{id}/extensions {extension_ids[]}`。
- **エラー**: `manifest.json` が無い → 「展開済みのアドオンではありません」。
- **受入基準**:
  - AC1: .xpi を取り込み、次の起動でアドオンが動いている（`about:addons` で確認）。
  - AC2: 「全プロファイル」を ON にすると、新しいプロファイルでも読み込まれる。

### ADM-01 管理画面（一覧形式）

- **目的**: 表形式の管理画面で、各ページを切り替える。
- **画面**: 左のナビ: プロファイル / 分析 / 予約 / テンプレ・メディア / ポスト検索 / AI / プロキシ / 拡張機能 / ログ / 設定。XDeck の「端末間共有・ユーザー・資格情報」は P5 なので無い。[ブラウザに戻る] でメインの画面（P1 の S-01）へ。
- **受入基準**:
  - AC1: すべてのページにナビから 1 クリックで行ける。

### ADM-03 ログページ

- **目的**: アプリのログを日付・レベル・種類で絞って見る。診断用にまとめて書き出す。
- **画面**: 管理画面 › ログ: 日付、レベル（DEBUG〜ERROR）、種類（app / job / xdriver / api / runner）、検索、[診断ログを書き出す]（ZIP、SEC-05 の伏せ字を通す）。XDeck の「診断ログ送信」は送信先が無いので書き出しだけ。
- **流れ**: 06 の 2 節のログファイル（JSON Lines、日ごと）を読む。ベースのログ（`LOG_DIR`）も同じ画面で。
- **API**: `GET /api/v1/logs?date=&level=&kind=&q=&page=`、`POST /logs/export` → ZIP。
- **受入基準**:
  - AC1: レベル ERROR で絞ると ERROR だけになる。
  - AC2: 書き出した ZIP にトークン・Cookie・メールアドレスが平文で含まれない。

### ADM-07 ローカル API の設定

- **目的**: ローカル API の ON/OFF、ポート、トークンを決める。
- **画面**: 設定 › 自動化 API: ON/OFF（既定 OFF）、ポート（既定 39200、D-15）、トークン（表示・コピー・作り直し）、MCP の設定ファイルの例（コピー用）。
- **流れ**: ベースの `API_HOST/API_PORT/API_TOKEN`（`core/config.py`）に値を渡して API スレッドを再起動。待ち受けは `127.0.0.1` 固定（変更不可）。トークンは必須で `secrets` に保存し、起動時に環境変数 `FOXPROFILE_API_TOKEN` として渡す（ベースの `core/config.py` は import 時に読むので、`src` を import する前に設定する）。ベースの `create_app` はトークンがあると `LocalOnlyGuard`（Host/Origin の確認）を付けないので、本アプリは `create_app` の後に自分で `app.add_middleware(LocalOnlyGuard)` を足す（ベースは変えない。ブラウザからの CSRF・DNS リバインディング対策を常に効かせる）。
- **API**: `GET/PUT /api/v1/settings/api`（この API 自身の設定は UI からだけ変えられる。API 経由の `PUT` は 403）。
- **受入基準**:
  - AC1: OFF にすると 39200 に接続できない。
  - AC2: トークンを作り直すと古いトークンは 401 になる。
  - AC3: 待ち受けアドレスを `0.0.0.0` にできない。

### ADM-08 設定ページ一覧

- **目的**: 設定を 1 画面にまとめる。
- **画面**: 個人版の項目: バージョン / 外観 / ブラウザ（同時に開ける数、裏起動の数、既定エンジン＝Camoufox〔変更は Koki 判断、Q-03〕）/ アカウントの安全（ペースの既定）/ コンパニオンバー / 分析・自動検査 / AI / 拡張機能 / 新規プロファイルの既定 / Cookie / 起動 / 自動化 API / 保存場所 / Discord / バックアップ。XDeck の「端末ロック・不具合自動報告・管理者以上」は P5 なので無い。
- **データ**: `settings`（01 の 3.10）。
- **受入基準**:
  - AC1: 変更は保存ボタン無しで反映され、再起動後も保たれる。

### API-01 ローカル REST API

- **目的**: スクリプトから、プロファイル・ブラウザ・X 操作・予約・テンプレ・インプ通知・AI を使う。
- **流れ**: ベースの FastAPI（`/api/v1`、Bearer トークン、ローカルのみ）に `xam/api/routers/*` を足す。一覧は 05。XDeck の `X-Api-Token` ヘッダーや `/x/bulk` の互換は作らない（`/x/bulk` は P6 を含むため）。
- **受入基準**:
  - AC1: 05 の全エンドポイントが OpenAPI（`/docs`）に出る。
  - AC2: トークン無しは 401。

### API-02 MCP サーバー

- **目的**: MCP クライアントから、アカウント一覧・予約・ジョブ・テンプレ・インプ通知・話題落ちを使う。
- **流れ**: ベースの `src/mcp_server/server.py` に `xam_*` ツールを足す（05 の 3 節）。書き込み・削除系のツールは説明に「利用者の確認が必要」と書き、`ToolAnnotations(destructiveHint=True)` を付ける（ベースの server.py が `mcp.server.fastmcp.FastMCP` と `mcp.types.ToolAnnotations` で同じことをしているのを確認済み）。
- **受入基準**:
  - AC1: MCP クライアントから `xam_list_accounts` が使える。
  - AC2: `xam_schedule_create` で作った予約が S-11 に出る。

### SEC-05 診断ログの伏せ字化

- **目的**: 書き出すログから、メールアドレス・トークン・Cookie・パスワード・プロキシの認証情報を消す。
- **流れ**: ログを書く時点（`logging.Filter`）と書き出す時点の 2 回、`Redactor` を通す。対象: メールアドレス、`auth_token=`/`ct0=` などの Cookie の値、`Bearer …`、`Authorization:`、`X-Control-Token`、`user:pass@` 形式のプロキシ、40 文字以上の英数字の並び（推測: 誤検知は許容）、Discord の Webhook URL。置き換えは `«redacted:種類»`。
- **受入基準**:
  - AC1: テスト用のログ（全種類の秘密を含む）を書き出すと、全部が伏せ字になる。
  - AC2: 普通の文章（日本語の本文、URL のパス）は消えない。
