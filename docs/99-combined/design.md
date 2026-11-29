# 詳細設計書（個人版 X アカウント管理アプリ・仮称 XAM）

作成日: 2026-11-29（JST）／ 00〜08 を 1 つにまとめたもの（元ファイルは design/ の各 .md。直すときは元を直して `datasrc/combine.py` で作り直す）

## 目次

- 00 概要設計（個人版 X アカウント管理アプリ）（00-overview.md）
- 01 データモデル（SQLite・暗号化・マイグレーション）（01-data-model.md）
- 02 X 操作層（xdriver）（02-x-driver.md）
- 03-P0 土台（フォーク・データ層・鍵・日本語化・エンジン実測）（03-features-P0.md）
- 03-P1 アカウント管理（プロファイル・プロキシ・画面の骨格）（03-features-P1.md）
- 03-P2 投稿・予約（1 アカウントずつ・安全側）（03-features-P2.md）
- 03-P3 検索・監視・分析・アカウント操作（読み取り中心）（03-features-P3.md）
- 03-P4 仕上げ（個人用ビルド・操作性・AI・管理・API）（03-features-P4.md）
- 04 スケジューラとジョブ（04-scheduler-jobs.md）
- 05 内部 API（REST と MCP）（05-api.md）
- 06 非機能（安全・ログ・性能・ビルド・バックアップ・上流追従・ライセンス）（06-nonfunctional.md）
- 07 テスト計画（07-test-plan.md）
- 08 トレーサビリティ（機能 → 設計 → WBS → テスト）（08-traceability.md）


---

<!-- 00-overview.md -->

# 00 概要設計（個人版 X アカウント管理アプリ）

作成日: 2026-11-29（JST）／ 版: 1.0（設計のみ・製品コードなし）  
対象: FoxProfile v2.5.0（commit c0c4806d、MIT）のフォーク ＋ Camoufox（PyPI camoufox 0.5.9）  
関連: [../gap-analysis.md](../gap-analysis.md)、[../architecture.md](../architecture.md)、[../wbs.md](../wbs.md)

アプリ名は未定のため、本書では **「本アプリ（仮称 XAM）」**、Python パッケージ名を `xam` とする。名称・ロゴ・文言・画面デザインは XDeck のものを使わない。

## 0. この設計書の読み方

| 文書 | 内容 |
|---|---|
| 00-overview.md（本書） | スコープ、全体構成、プロセス、フォークの配置、決定ログ |
| 01-data-model.md | SQLite のスキーマ、ER 図、暗号化（DPAPI）、マイグレーション |
| 02-x-driver.md | X 操作層（エンジン抽象、セッション、セレクタ台帳、内部リクエスト、ペース、異常検知、健全性） |
| 03-features-P0.md〜P4.md | 機能ID ごとの詳細（目的・画面・流れ・入力・データ・API・エラー・受入基準） |
| 04-scheduler-jobs.md | ジョブキューとスケジューラ、トレイ常駐、取りこぼし、同時実行 |
| 05-api.md | ローカル REST API と MCP の全一覧 |
| 06-nonfunctional.md | セキュリティ、ログ、性能、Windows 個人用パッケージ、バックアップ、上流追従、ライセンス |
| 07-test-plan.md | テスト方針、機能ID ごとの受入テスト、P0 のエンジン実測とゲート |
| 08-traceability.md | 機能ID → 設計節 → WBS 末端 → テストケース |

「推測」と書いたものは、公開資料やコードで確かめていない前提。実装前に確かめる（多くは P0 の実測項目に入れてある）。

## 1. スコープ

### 1.1 Koki の決定（2026-11-29）

1. **個人利用のみ。** 作るのは P0〜P4。P5（製品化: 認証サーバー・課金・アフィリエイト・配布インフラ・同期）は作らない。
2. **P6（ToS リスクの高い自動化）は作らない。** 自動リプ、一括 DM・ウェルカム DM、同内容の複数アカウント投稿、被アクション、URL 一括反応、一括フォロー系、一括パスワード変更。設計にも入れない（本節の注記のみ）。
3. **エンジンは Camoufox を既定**にし、エンジン抽象は残す。Chrome エンジンへ切り替える前に Koki に相談する（P0 の実測→判断ゲートで Koki にエスカレーション）。
4. 実装はしない。**詳細設計だけ**を作る（[pt310u]）。

### 1.2 対象の機能（138 件）

| フェーズ | 件数 | 機能ID |
|---|---|---|
| P0 土台 | 3 | PRF-34, SEC-01, SEC-09 |
| P1 アカウント管理 | 47 | PLT-11, PLT-12, PRF-01〜08, PRF-10〜24, PRF-26〜33, PRF-35, UI-01〜03, UI-11, UI-12, PRX-01〜07, PRX-10 |
| P2 投稿・予約 | 35 | PST-02〜11, PST-13〜15, PST-17, SCH-01〜17, SCH-20, ACT-05, ACT-06, SEC-10 |
| P3 検索・監視・分析 | 28 | SRC-01〜04, SRC-07, SRC-08, MON-01〜11, ANA-01〜07, ACT-04, ACT-09, UI-14, ADM-06 |
| P4 AI・API・設定・仕上げ | 25 | PLT-01, UI-04〜10, UI-13, PST-16, ANA-10, AI-01〜06, PRX-08, ADM-01, ADM-03, ADM-07, ADM-08, API-01, API-02, SEC-05 |

個人版での読み替え（元の機能から意図的に変えた点）:

- **PLT-01**: インストーラと署名は作らない。個人用のワンフォルダ版（PyInstaller、推測）とソース実行（`run.bat`）で済ませる。
- **PRF-02 / PLT-11**: Camoufox（Firefox）のウィンドウは**アプリ内に埋め込まない**。「別ウィンドウ」と「ドック（アプリの右に並べて追従）」の 2 方式にする。埋め込みは P1 のゲート（WBS 2.7.4）で検証し、だめなら作らない。
- **UI-05（X ページ内の操作バー）**: X のページに DOM を差し込むと Camoufox の隠蔽方針とぶつかる。そのため、アプリ側に「**コンパニオンバー**」を置く（表示中のタブの URL に合わせて操作を出す）。中身は P6 の項目を除いたもの。
- **SCH-01 / SCH-02 / PST-09 / PST-10**: 予約やテンプレ投稿は **1 つの投稿 = 1 アカウント**を単位にする。複数アカウントへ同じ本文を配る機能（PST-01）は作らない。同じテンプレ文を別アカウントで短時間に使わないガード（4.5 節）を入れる。
- **ACT-05 / ACT-06**: 一括操作（P6）の共通パラメータと進み具合パネルは、本アプリでは**ジョブ全般**（フォロワー一括取得、予約実行、検索、判定など）の共通パラメータと進捗パネルとして作る。
- **SEC-01**: サーバーが無いので「X のパスワード・閲覧内容・DM を外に出さない」がそのまま成り立つ。例外は AI 機能で、入力した文面が AI 事業者に送られる（画面で明示）。

### 1.3 対象外（103 件）

一覧と理由は [08-traceability.md](08-traceability.md) の「対象外」。内訳は P5 製品化 73 件、P6 ToS 高リスク 19 件、P7 別ライン 11 件（Mac・iOS・アフィリエイト）。

> **P6 についての注記**: P6 の機能は設計に含めない。X の自動化ルールに触れうるため（[../wbs.md](../wbs.md) 第4節）。X 操作層（02）は「1 アカウント・ユーザーが起動した操作・保守的なペース」を前提に作るので、将来 P6 を足す場合は 02 の 6 節（ペース）と 1.3.1 の規約確認をやり直す必要がある。

## 2. コンテキスト図

```mermaid
flowchart LR
  K([Koki / PC の利用者])
  subgraph PC["Windows 10/11 の PC"]
    APP["本アプリ XAM<br/>（Flet UI + コア + スケジューラ + REST/MCP）"]
    BR["プロファイル別ブラウザ<br/>Camoufox（既定）/ Chrome（任意）"]
    DB[("SQLite + 暗号化鍵<br/>（DPAPI）")]
    FS[("プロファイルデータ<br/>camoufox_data/&lt;名前&gt;/")]
  end
  X["x.com（Web）"]
  PX["プロキシ事業者"]
  AI["AI 事業者<br/>Anthropic / OpenAI"]
  DS["Discord webhook"]
  IP["IP 確認サービス<br/>（Cloudflare / ipinfo / ip-api）"]
  MC["MCP クライアント<br/>（任意）"]

  K -->|操作| APP
  APP <-->|制御（ループバック HTTP）| BR
  APP <--> DB
  BR <--> FS
  BR -->|HTTPS| PX -->|HTTPS| X
  APP -->|出口 IP 確認| IP
  APP -->|文面生成（任意）| AI
  APP -->|通知（任意）| DS
  MC -->|127.0.0.1 のみ| APP
```

外に出るのは、X への通信（プロキシ経由）、IP 確認、AI、Discord だけ。本アプリ独自のサーバーは無い。

## 3. コンポーネント図

```mermaid
flowchart TB
  subgraph Main["メインプロセス（python -m xam）"]
    UI["Flet UI<br/>src/ui（ベース）＋ xam/ui（追加画面）"]
    API["FastAPI /api/v1<br/>src/api（ベース）＋ xam/api（追加ルーター）"]
    MCP["MCP /mcp<br/>src/mcp_server（ベース）＋ xam/mcp（追加ツール）"]
    SVC["サービス層<br/>src/services（ベース）＋ xam/services"]
    REPO["リポジトリ（SQLite）<br/>xam/db"]
    SCH["スケジューラ／ジョブキュー<br/>xam/jobs"]
    ORC["X 操作オーケストレータ<br/>xam/xdriver/client.py"]
    NTF["通知<br/>xam/notify（トースト・OS・Discord）"]
    TRAY["トレイ・自動起動・スリープ抑止<br/>xam/platform/windows"]
    KS["鍵管理（DPAPI＋AES-GCM）<br/>xam/security"]
    BL["BrowserLauncher（ベース）<br/>src/services/browser/launcher.py"]
  end
  subgraph Runner["ブラウザ子プロセス（プロファイルごと）"]
    RUN["runner.py（ベース）＋ 起動フック<br/>xam/runner_hooks.py"]
    PC["PageController（ベース）<br/>control.py"]
    XA["X アクション層<br/>xam/xdriver/actions/*"]
    ENG["エンジンアダプタ<br/>xam/xdriver/engine.py"]
    PW["Playwright（Camoufox=Juggler / Chrome=CDP）"]
  end
  UI --> SVC
  API --> SVC
  MCP --> API
  SVC --> REPO
  SVC --> SCH
  SCH --> ORC
  ORC --> BL
  BL -->|spawn/stop| RUN
  ORC -->|POST /action（X-Control-Token）| PC
  PC --> XA --> ENG --> PW
  SVC --> NTF
  REPO --> KS
  TRAY --> SCH
```

要点:

- **X の操作は、ブラウザ子プロセスの中で動かす。** ベースの `PageController.dispatch()` に、`x.` で始まる高水準アクション（`x.post`、`x.read_profile` など）を登録する。メインプロセスはベースの制御チャネル（`BrowserLauncher.control(name, action, params)`、ループバック HTTP、トークン認証）で呼ぶだけ。Playwright のオブジェクトをプロセス間で渡さずに済む。
- メインプロセスのサービス層は、ベースの `Container`（`src/core/container.py`）を継承した `XamContainer` で組み立てる。ベースの UI・API・MCP は `IProfileManager` などのプロトコル（`src/interfaces/protocols.py`）越しに動くので、DB 版の実装に差し替えても動く。

## 4. プロセスモデル

### 4.1 プロセスとスレッド

```
python -m xam  （1 つのメインプロセス）
 ├─ メインスレッド: Flet UI（ウィンドウを閉じてもプロセスは残り、トレイに常駐）
 ├─ API スレッド: uvicorn（ベースの APIServer と同じ方式。127.0.0.1:既定 8000 → 個人版既定 39200）
 ├─ ジョブスレッド: asyncio ループ（スケジューラ・ワーカー・監視）
 ├─ トレイスレッド: pystray（推測: ライブラリ選定は P0 で確定）
 └─ 子プロセス × N: ブラウザ runner（プロファイルごとに 1 つ）
       python src/services/browser/runner.py …        （Camoufox）
       python -m chrome_engine.runner …                （Chrome、任意）
       stdout: CONTROL:<port>:<token> / BROWSER_STARTED / BROWSER_CLOSED / LAUNCH_FAILED:…
       127.0.0.1:<乱数ポート> の制御サーバ（aiohttp、ヘッダ X-Control-Token）
```

- ベースの `src/main.py` は「API をスレッドで起動 → Flet UI を実行 → UI 終了で API 停止」。本アプリでは `xam/__main__.py` で同じ順に組み立て、UI を閉じたらプロセスを終わらせず**トレイに残す**（PLT-12）。終了はトレイメニューの「終了」だけ。
- 二重起動は名前付きミューテックス（`Global\XAM-<ユーザーSID>`、推測: ctypes で CreateMutexW）で防ぐ。2 つ目は既存ウィンドウを前に出して終わる。

### 4.2 ブラウザの起動の種類

| 種類 | 画面 | 同時起動上限（PRF-29） | 用途 |
|---|---|---|---|
| 表示起動 | 出す | 数える | ユーザーが開く・ブラウザ方式の投稿 |
| 裏起動 | 出さない（ヘッドレス） | 数えない（別枠 `jobs.max_background_browsers`、既定 3） | 予約の実行、情報取得、検索、判定 |
| 借用 | すでに表示起動中ならそれを使う | — | 起動中のプロファイルへのジョブは新しく起動しない |

ベースの `HEADLESS` は環境変数（`FOXPROFILE_HEADLESS`）でプロセス全体に効く。裏起動だけヘッドレスにするため、`src/services/browser/process.py` の `spawn_browser()` に **環境変数の上書き引数を 1 つ足す**（ベース改変 B-02、5.3 節）。

### 4.3 1 プロファイル 1 ジョブ

同じプロファイルで 2 つのジョブを同時に走らせない（SEC-10）。ジョブワーカーはプロファイル単位のロック（DB の `profile_locks` と、ベースの `BrowserLauncher.exclusive(name)`）を取ってから動く（04 の 5 節）。

## 5. フォークのディレクトリ構成

ベースのファイルはできるだけ触らない。追加コードは `xam/` に置く。

```
xam-app/                        ← FoxProfile のフォーク（リポジトリ名は仮）
├─ LICENSE                      ← FoxProfile の MIT（著作権表示を残す）
├─ NOTICE.md                    ← 新設: 第三者ライセンス一覧（Camoufox MPL-2.0 ほか）
├─ README.md                    ← 自製品用に書き換え
├─ requirements.txt             ← ベース＋追加（cryptography, pywin32 or ctypes, pystray, pillow, httpx …）
├─ run.bat                      ← 新設: venv で python -m xam
├─ src/                         ← ベース（FoxProfile）。改変は 5.3 の一覧だけ
│  ├─ api/ core/ interfaces/ mcp_server/ models/ services/ ui/ utils/ web/
│  └─ main.py                   ← 使わない（xam/__main__.py が代わり）
├─ chrome_engine/               ← ベース（任意のエンジン）
├─ xam/                         ← 追加コード
│  ├─ __main__.py               ← 起動（単一インスタンス、Container、API、UI、トレイ、スケジューラ）
│  ├─ container.py              ← XamContainer(Container)
│  ├─ config.py                 ← XAM_* の設定と既定値
│  ├─ db/                       ← SQLite 接続、リポジトリ、migrations/0001_init.sql …
│  ├─ security/                 ← keystore.py（DPAPI）、crypto.py（AES-GCM）、redact.py
│  ├─ services/                 ← profiles.py（IProfileManager の DB 実装）、groups.py、proxies.py、
│  │                               posts.py、schedules.py、templates.py、media.py、searches.py、
│  │                               monitor.py、analytics.py、ai.py、settings.py、backup.py
│  ├─ jobs/                     ← scheduler.py、worker.py、types/*.py（ジョブ種別ごと）、pacing.py
│  ├─ xdriver/                  ← client.py（メイン側）、actions/*.py（runner 側）、engine.py、
│  │                               registry/（セレクタ台帳 YAML）、detect.py、health.py、internal.py
│  ├─ runner_hooks.py           ← runner 起動設定の拡張（アドオン、prefs、ヘッドレス、uBO）
│  ├─ api/                      ← routers/*.py（/api/v1 に追加）、schemas/*.py
│  ├─ mcp/                      ← tools.py（ベースの MCP に追加）
│  ├─ notify/                   ← toast.py、windows_toast.py、discord.py
│  ├─ platform/windows/         ← tray.py、autostart.py、power.py（SetThreadExecutionState）、mutex.py、window.py（ドック）
│  ├─ ui/                       ← shell.py、pages/*.py、components/*.py、strings_ja.py
│  └─ tests/                    ← 追加分のテスト
├─ tests/                       ← ベースのテスト（459 件、そのまま回す）
└─ docs/                        ← 本設計書（design/）を置く
```

### 5.1 ベースのどこに乗るか（拡張点）

| 拡張点 | ベースの場所 | 使い方 |
|---|---|---|
| サービスの差し替え | `src/core/container.py` の `Container`（`profile_manager` などのプロパティ） | `XamContainer` で `profile_manager` を DB 版に差し替え、`x_client`、`scheduler` などを追加 |
| プロトコル | `src/interfaces/protocols.py`（`IProfileManager`、`IBrowserLauncher`、`IProxyService`） | DB 版の `ProfileManager` はこのプロトコルを満たす |
| REST | `src/api/app.py` の `create_app(container)`（`/api/v1` に router を include、Bearer、`LocalOnlyGuard`） | `xam/api/app.py` で `create_app()` の結果に追加ルーターを include |
| MCP | `src/mcp_server/server.py`（FastMCP、REST を呼ぶ薄い層） | 同じ方式で `xam/mcp/tools.py` を登録 |
| ページ操作 | `src/services/browser/control.py` の `PageController.ACTIONS` と `dispatch()` | `x.*` アクションを登録できるようにする（B-01） |
| 起動設定 | `src/services/browser/runner.py` の `run_browser()` の `launch_config` | 起動直前にフックを呼ぶ（B-03） |
| 文字列 | `src/core/strings.py` の `STRINGS`（en / vi） | `ja` を追加。既定言語は `FOXPROFILE_LANG=ja` |
| イベント | `src/core/events.py` の `EventBus`（引数なし通知） | そのまま使い、詳細は `xam` 側の型付きイベントバスで流す |

### 5.2 データの置き場（既定）

```
%LOCALAPPDATA%\XAM\                ← XAM_HOME（PRF-34 で変更可）
├─ xam.sqlite3                      ← アプリの DB（01）
├─ keystore.bin                     ← DPAPI で包んだデータ鍵（01 の 4 節）
├─ profiles.json                    ← ベース互換のミラー（DB が正）
├─ camoufox_data\<プロファイル名>\  ← ベースと同じ（FOXPROFILE_DATA_DIR）
├─ media\                           ← 画像ライブラリ（SCH-17）、sha256 名
├─ downloads\                       ← X 画像・動画の保存既定（UI-08 で変更可）
├─ registry\                        ← セレクタ台帳の上書き分（02 の 5 節）
├─ backups\                         ← バックアップ（06）
└─ logs\                            ← app.log（ローテーション）、jobs\
```

ベースは作業ディレクトリ基準の相対パス（`profiles.json`、`camoufox_data`）。本アプリは起動時に `os.chdir(XAM_HOME)` してから環境変数 `FOXPROFILE_DATA_DIR` などを設定する。runner は `os.getcwd()` 基準でデータを探すので、これで揃う（`runner.py` の `profile_dir = os.path.join(os.getcwd(), DATA_DIR, profile_name)`）。

### 5.3 ベース改変の一覧（最小にする）

| ID | ファイル | 改変 | 理由 |
|---|---|---|---|
| B-01 | `src/services/browser/control.py` | `PageController` にアクション登録の口（`register_actions(prefix, obj)`）を足し、`dispatch()` が登録済みの `x.*` も呼べるようにする | X アクションを子プロセス内で動かす |
| B-02 | `src/services/browser/process.py` | `spawn_browser(profile, env_overrides=None)` | 裏起動だけヘッドレスにする |
| B-03 | `src/services/browser/runner.py` | `launch_config` を作った直後に `xam.runner_hooks.extend(profile_dir, launch_config)` を呼ぶ（環境変数 `XAM_HOOKS=1` のときだけ） | アドオン、prefs、uBO の除外、画像ブロック、制御アクション登録 |
| B-04 | `src/core/strings.py` | `ja` 辞書の取り込み | 日本語 UI |
| B-05 | `src/services/browser/launcher.py` | 起動の種類（表示/裏）を受け取り、表示起動だけを `running_count` に数える | PRF-29 |
| B-06 | `src/core/config.py` | 既定ポートと既定言語を環境変数で上書き（コード変更なし、`.env` で対応できるなら改変しない） | — |

どれも数十行の想定（推測）。上流に PR として出せる形（汎用の拡張点）で作る。

## 6. 主要な流れ（例: 予約投稿の実行）

```mermaid
sequenceDiagram
  participant S as スケジューラ
  participant W as ワーカー
  participant O as X オーケストレータ
  participant L as BrowserLauncher
  participant R as runner（子プロセス）
  participant X as x.com
  S->>W: 期限到来ジョブ（post_publish, profile=A）
  W->>W: プロファイルAのロック取得・ペース確認
  W->>O: publish(post_id)
  O->>L: 起動中か？ なければ裏起動（ヘッドレス）
  L->>R: spawn（XAM_HOOKS=1, HEADLESS=true）
  R-->>L: CONTROL:port:token / BROWSER_STARTED
  O->>R: POST /action {action:"x.health_probe"}
  R->>X: ホームを開いて状態判定
  R-->>O: {state:"ok"}
  O->>R: POST /action {action:"x.post", params:{text, media, …}}
  R->>X: 投稿画面を操作
  R-->>O: {x_post_id, url}
  O->>L: 裏起動なら停止
  W->>W: posts を posted に、job を succeeded に
  W-->>S: 次の実行を計算
```

## 7. 決定ログ

| # | 日付（JST） | 決定 | 決めた人 | 根拠・備考 |
|---|---|---|---|---|
| D-01 | 2026-11-29 | 公式 X API は使わない。ブラウザ自動操作 | Koki | ターン2 |
| D-02 | 2026-11-29 | FoxProfile（MIT）＋ Camoufox（MPL-2.0）をベースにする | Koki | ターン3 |
| D-03 | 2026-11-29 | 個人利用のみ。P0〜P4 だけ作る。P5 は作らない | Koki | 本ターン |
| D-04 | 2026-11-29 | P6 は作らない（設計にも入れない） | Koki | 本ターン |
| D-05 | 2026-11-29 | 既定エンジンは Camoufox。Chrome への切替は Koki に相談してから | Koki | 本ターン、07 の 6 節のゲート |
| D-06 | 2026-11-29 | 実装はせず詳細設計を作る | Koki | [pt310u] |
| D-07 | 2026-11-29 | スタックは Python 3.12 ＋ Flet ＋ FastAPI ＋ Playwright（ベースと同じ） | 設計 | architecture.md 2 節。Python 3.12 はベース CI の対象版（推測: 3.13 でもテストは通った） |
| D-08 | 2026-11-29 | DB は SQLite（WAL）。profiles.json はミラーとして残す | 設計 | 01 |
| D-09 | 2026-11-29 | X 操作は runner 子プロセス内の `x.*` アクションとして動かす | 設計 | 3 節。Playwright の参照をプロセス間で渡さない |
| D-10 | 2026-11-29 | 書き込み（投稿・設定変更）は DOM 操作が既定。内部リクエストは読み取り中心 | 設計 | 02 の 4 節。人の操作に近く、壊れたときも気づきやすい |
| D-11 | 2026-11-29 | ブラウザはアプリに埋め込まない。別ウィンドウ＋ドック | 設計 | Flet では埋め込めない。P1 ゲート 2.7.4 で再検討 |
| D-12 | 2026-11-29 | X ページ内の操作バー（UI-05）は、アプリ側のコンパニオンバーで代替 | 設計 | Camoufox の隠蔽方針（ページに自動化コードを見せない）と整合 |
| D-13 | 2026-11-29 | 秘密は DPAPI（CurrentUser）で包んだデータ鍵による AES-256-GCM | 設計 | 01 の 4 節 |
| D-14 | 2026-11-29 | Camoufox 本体は改変しない（MPL-2.0 の公開義務を出さない） | 設計 | 06 の 7 節 |
| D-15 | 2026-11-29 | ローカル API の既定ポートを 39200 にする（ベース既定 8000 と衝突しにくい値） | 設計 | 推測: 空いている前提。設定で変更可（ADM-07） |
| D-16 | 2026-11-29 | 1 投稿 = 1 アカウント。別アカウントで同じ本文を 24 時間使えない（同文ガード） | 設計 | PST-01 を作らない代わりの守り。02 の 6 節、03-P2 |
| D-17 | 2026-11-29 | ローカル API はトークン必須、`LocalOnlyGuard` を常に付ける。既定 OFF | 設計 | ベースはトークンありだとガードを付けない（app.py で確認）。05 の 1 節 |
| D-18 | 2026-11-29 | このアプリの予約は起動中だけ動く。過ぎた予約は 6 時間まで実行、以降は期限切れ | 設計 | 確実に出したいものは X の予約を案内。04 の 6 節 |
| D-19 | 2026-11-29 | 送信後に成功を確かめられない投稿（UNCONFIRMED）は再試行せず、照合ジョブで確かめる | 設計 | 二重投稿を避ける。02 の 8 節、04 の 9 節 |
| D-20 | 2026-11-29 | 拡張機能は Firefox アドオン（展開済みフォルダ）に読み替え。Chrome 拡張は Chrome エンジン採用時だけ | 設計 | camoufox 0.5.9 の `addons` は manifest.json 付きのフォルダを要求（確認済み）。PRX-08 |

## 8. 未決事項（Koki に確認）

| # | 内容 | 既定の扱い |
|---|---|---|
| Q-01 | アプリ名 | 仮称 XAM のまま設計 |
| Q-02 | SCH-09 の「指定アカウントのメディア付き投稿を自分の投稿として出す」は、他人の画像・動画を再利用するので著作権・X 規約の面で注意が要る。作るか | 設計はするが既定 OFF。初回に注意を表示 |
| Q-03 | Camoufox で X が不安定だったときに Chrome エンジンへ切り替えるか（P0 ゲート） | Koki に相談するまで Camoufox |
| Q-04 | AI の既定事業者（Anthropic / OpenAI）と、月の上限金額の目安 | 両方対応、上限は設定で（既定なし） |
| Q-05 | 自動ログイン用に X のパスワード・2FA キーを保存するか | 保存しない（auth_token のみ）。保存は設定で ON にしたときだけ |
| Q-06 | P0 の実測と E2E に使うテスト用 X アカウント（2〜3 個、本番と別）とプロキシを用意できるか | 用意されるまで、実測は模擬 X とローカルの確認だけ |
| Q-07 | P0 ゲートの目安（07 の 6.2: 7 日間で再ログイン 0・CAPTCHA 0・投稿失敗 0 など）でよいか | この目安で測り、結果を持って相談 |
| Q-08 | ペースの既定（02 の 6 節: 投稿は同じアカウントで 60〜180 秒あける、1 日 30 件まで等）でよいか | 保守的なこの値で始める |


---

<!-- 01-data-model.md -->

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


---

<!-- 02-x-driver.md -->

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
    C["XClient<br/>xam/xdriver/client.py"]
    P["Pacer<br/>xam/jobs/pacing.py"]
    H["HealthService<br/>xam/xdriver/health.py"]
    RG["RegistryLoader<br/>xam/xdriver/registry/"]
  end
  subgraph Runner["runner 子プロセス（プロファイルごと）"]
    PCN["PageController（ベース）<br/>dispatch(action, params)"]
    XA["XActions（x.*）<br/>xam/xdriver/actions/"]
    SEL["SelectorResolver"]
    IR["InternalRequester<br/>xam/xdriver/internal.py"]
    DET["Detector<br/>xam/xdriver/detect.py"]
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
# xam/xdriver/engine.py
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
# xam/xdriver/internal.py（runner 側）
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
| `x.login_assist` | DOM | `username, password?, totp_secret?` | `{state}` | PRF-16（保存した資格情報での入力補助。Captcha は人に渡す） |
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

アプリに同梱する `xam/xdriver/registry/x-web-<版>.yaml` と、利用者が上書きする `XAM_HOME\registry\overrides.yaml`。起動時に「同梱 → 上書き」の順に重ねる。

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
- 自動ログイン（パスワード・2FA）は、設定で保存を許可した場合だけ `x.login_assist` が入力を補助する。2FA は TOTP（`pyotp` 相当で 6 桁を作る、推測: ライブラリは P1 で決める）。Captcha や本人確認が出たら止める。

## 10. 起動フック（runner_hooks）

```python
# xam/runner_hooks.py（runner 子プロセスで呼ばれる。B-03）
def extend(profile_dir: str, launch_config: dict) -> None:
    opts = _read_json(os.path.join(profile_dir, "xam_launch.json"))   # 本体が spawn 前に書く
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

`xam_launch.json` の例:

```json
{"addons": ["C:/Users/k/AppData/Local/XAM/extensions/3"],
 "adblock": false,
 "headless": true,
 "block_images": true,
 "firefox_user_prefs": {"media.autoplay.default": 5},
 "registry_version": "2026.12.1"}
```

- uBlock Origin は Camoufox では既定で入る（Camoufox README）。XDeck では広告ブロックの既定が「無効」なので、本アプリも既定 OFF（`exclude_addons`）にする。ON にすると X のプロモ投稿も隠れる（uBO の既定リストの範囲。推測）。
- `firefox_user_prefs`、`exclude_addons` は camoufox 0.5.9 の起動引数（`utils.py` の `launch_options`）。版を上げるときは 06 の 6 節の手順で確かめる。


---

<!-- 03-features-P0.md -->

# 03-P0 土台（フォーク・データ層・鍵・日本語化・エンジン実測）

作成日: 2026-11-29（JST）／ 対象機能: PRF-34, SEC-01, SEC-09 ／ WBS: 1.5.x, 2.1.x, 2.5.1, 2.5.2, 2.7.x

各機能の書式: 目的 / 画面 / 流れ / 入力・検証 / データ / API / エラー / 受入基準（AC）。受入基準は [07-test-plan.md](07-test-plan.md) のテストケース `AT-<機能ID>` で確かめる。

## 1. P0 でやること（機能ID に紐づかない土台）

| # | 作業 | 完了の形 | WBS |
|---|---|---|---|
| 1 | FoxProfile をフォークし、`xam/` を作る。LICENSE（MIT 表示）を残し NOTICE.md を作る | `python -m xam` で空のシェル画面が出る | 1.5.1, 2.1.1 |
| 2 | ベース改変 B-01〜B-05（00 の 5.3） | ベースの既存テスト 459 件が通る＋改変分のテスト | 2.7.6 |
| 3 | `XamContainer` と DB（01）・マイグレーション 0001/0002 | 既存の `profiles.json` を取り込んで同じ一覧が出る | 2.5.1, 2.7.5 |
| 4 | 鍵管理（DPAPI＋AES-GCM） | SEC-09 の AC | 2.5.2 |
| 5 | 日本語化（`strings.py` に `ja`、`xam/ui/strings_ja.py`） | 全画面が日本語 | 2.7.3 |
| 6 | UI とコアの分離の第一段（サービス層を API と UI で共用） | UI からの操作と API からの操作で同じ結果 | 2.7.2 |
| 7 | Windows 実機でベースの起動を再現（venv、`python -m camoufox fetch`、`run.bat`） | 手順書と既知の不具合一覧 | 1.5.4, 2.7.1 |
| 8 | **エンジン実測と判断ゲート**（07 の 6 節） | 実測レポート、Koki の判断の記録 | 1.5.6 |
| 9 | Camoufox バイナリの扱い（`camoufox fetch` を初回起動時に案内、版を固定） | 06 の 6 節の固定表 | 1.5.3, 1.5.5 |

### 1.1 起動シーケンス（`python -m xam`）

```mermaid
sequenceDiagram
  participant M as xam.__main__
  participant MX as 単一インスタンス
  participant CFG as 設定
  participant DB as Database
  participant KS as KeyStore
  participant API as APIServer（ベース）
  participant JOB as Scheduler
  participant UI as Flet App
  participant TR as Tray
  M->>MX: CreateMutex（既にあれば既存を前面化して終了）
  M->>CFG: XAM_HOME を決め、chdir、FOXPROFILE_* を設定
  M->>DB: open → migrate（前に自動バックアップ）
  M->>KS: keystore.bin を開く（無ければ作る）
  M->>M: Cookie の平文残りを暗号化（01 の 4.4）
  M->>API: create_app(XamContainer) ＋ 追加ルーター → 別スレッドで起動
  M->>JOB: スケジューラ起動（取りこぼし判定、04 の 6 節）
  M->>TR: トレイアイコン
  M->>UI: Flet 起動（前回開いていたプロファイルを開き直す: PRF-28）
```

## 2. 機能

### PRF-34 プロファイルデータ保存先の指定

- **目的**: プロファイル（ブラウザデータ）と DB をどのフォルダに置くか選べるようにする。容量の大きいドライブに移したい場合のため。
- **画面**: 設定 › 保存場所。現在の場所（`XAM_HOME`）、使用量（DB・プロファイル・メディア・ダウンロードの内訳）、「変更…」ボタン、「フォルダを開く」ボタン。
- **流れ**:
  1. 「変更…」→ フォルダ選択 → 空き容量と書き込み可否を確認。
  2. 確認ダイアログ「全プロファイルを停止し、データを移動してアプリを再起動します」。
  3. 起動中のブラウザとジョブを止める → DB を閉じる → ファイルを新しい場所へコピー → 検証（ファイル数・サイズ・DB の `PRAGMA integrity_check`）→ 旧場所は「`<旧>.moved-<日時>`」に名前を変えて残す。
  4. `HKCU\Software\XAM\Home`（レジストリ）に新しい場所を書き、アプリを再起動。
- **入力・検証**: 絶対パス。ネットワークドライブ・クラウド同期フォルダ（OneDrive 等の配下）は警告（推測: SQLite の WAL が壊れやすい）。空き容量が必要量の 1.2 倍未満なら不可。パスに 200 文字超は不可（Firefox のプロファイルのパス長対策、推測）。
- **データ**: レジストリ `HKCU\Software\XAM\Home`、環境変数 `XAM_HOME`（起動時に設定）、`FOXPROFILE_DATA_DIR`。DB 内は相対パスで持つので書き換え不要。
- **API**: `GET /api/v1/system/info`（`home`、使用量）、`POST /api/v1/system/relocate` `{ "target_dir": str }` → `202 {job_id}`。
- **エラー**: `409 BUSY`（停止できないジョブがある）、`400 INVALID_PATH`、`507 INSUFFICIENT_SPACE`、コピー失敗時は旧場所のまま起動し通知。
- **受入基準**:
  - AC1: 別ドライブを指定して移動すると、再起動後に全プロファイルが同じログイン状態で開ける。
  - AC2: 移動中に失敗させても（コピー先を途中で読み取り専用にする）、旧場所のまま起動しデータが失われない。
  - AC3: OneDrive 配下を指定すると警告が出る。

### SEC-01 X のパスワード・閲覧内容・DM を外に出さない設計

- **目的**: X の資格情報や閲覧内容を、本アプリの外（作者のサーバー等）に送らない。個人版ではサーバー自体が無い。
- **画面**: 設定 › バージョン情報に「外部への送信」欄。送信先の一覧（X〔プロキシ経由〕、IP 確認サービス、AI 事業者〔使う場合〕、Discord〔設定した場合〕）と、それぞれ何を送るかの説明。
- **流れ**: 送信するコードを 4 か所に限定し、送信のたびに `app_events`（category=`egress`）に宛先ホストと目的を記録する（本文は記録しない）。
  - `xam/egress.py` に許可リスト（X 側の `x.com`、`twimg.com`、`t.co` など。推測: P0 で観測して確定）を置き、AI と Discord は設定で ON のときだけ許可。
  - ブラウザ内の通信（X のページが行う通信）はこの管理の対象外（ブラウザが直接行う）。
- **入力・検証**: なし。
- **データ**: `app_events`、`settings.ai.*`、`settings.notify.discord_kinds`。
- **API**: `GET /api/v1/system/egress` → `[{host, purpose, enabled}]`。
- **エラー**: 許可リスト外への送信をコードが試みたら例外 `EgressDenied`（テストで検出）。
- **受入基準**:
  - AC1: AI と Discord を OFF にした状態で 1 日動かし、メインプロセスの外向き通信先が X 系・IP 確認のホストだけである（Windows の `netstat`／Sysmon 等で確認）。
  - AC2: AI を使うとき、送る文面がダイアログで確認できる（AI-01 の画面）。
  - AC3: ログ・診断出力に auth_token、ct0、パスワードが出ない（SEC-05 と共通の検査）。

### SEC-09 AI キー・ログイン情報の OS 安全保管

- **目的**: auth_token、パスワード、AI キーなどを、Windows の DPAPI で守った鍵で暗号化して保存する。
- **画面**: 設定 › アカウントの安全。
  - 「鍵の状態」（作成日、版、DPAPI で開けるか）
  - 「鍵を入れ替える」ボタン（全秘密を再暗号化）
  - 「X のパスワード・2FA キーを保存する」スイッチ（既定 OFF、Q-05）
  - 「停止中の Cookie を暗号化する」スイッチ（既定 ON）
- **流れ**: 01 の 4 節。保存は `SecretRepository.put()` だけを通す。読み出しは必要なときだけ（runner に渡す直前など）で、メモリ上の平文は使い終わったら参照を捨てる（Python では完全な消去は保証できない。推測）。
- **入力・検証**: 保存する値は 1〜8 KiB。auth_token は 40 桁の 16 進（推測: 観測して確定。違っても保存は許可し警告のみ）。
- **データ**: `keystore.bin`、`secrets`、Cookie の `cookies.sqlite.xam`。
- **API**: 秘密そのものを返す API は作らない。`GET /api/v1/system/keystore` → `{created_at, key_version, ok}`、`POST /api/v1/system/keystore/rotate` → `202 {job_id}`。
- **エラー**: DPAPI で開けない（別ユーザー・別 PC）→ 起動時に「秘密を読めません。バックアップから復元するか、再入力してください」を出し、秘密を使う機能だけ止める。
- **受入基準**:
  - AC1: DB ファイルを直接開いても auth_token・プロキシのパスワード・AI キーが平文で見つからない（`strings` で検索）。
  - AC2: 別の Windows ユーザーで `keystore.bin` と DB を開いても復号できない。
  - AC3: 鍵の入れ替え後も、全プロファイルが起動・ログイン状態のまま使える。
  - AC4: プロファイル停止後 10 秒以内に、`cookies.sqlite` の平文が消えて `.xam` だけになる（設定 ON のとき）。


---

<!-- 03-features-P1.md -->

# 03-P1 アカウント管理（プロファイル・プロキシ・画面の骨格）

作成日: 2026-11-29（JST）／ 対象機能 47 件 ／ WBS: 2.4.1〜2.4.5, 2.4.7, 2.4.8, 2.6.1, 2.7.4, 3.x, 4.1.1, 12.1, 12.2

書式は [03-features-P0.md](03-features-P0.md) と同じ。API の詳細スキーマは [05-api.md](05-api.md)。

## 1. 画面（共通）

### S-01 メイン画面（シェル）

Flet の 1 ウィンドウ。左にアカウントの木、上にバー、中央に「ページ」。X 自体は**別ウィンドウ（または右にドック）**の Camoufox で開く。

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ XAM  [＋投稿] [予約] [検索] [監視] [分析] [AI] [プロキシ] [設定] [≡ツール]  🔔3 ⌘K │ ← 上部バー UI-02
├───────────────────────┬──────────────────────────────────────────────────────┤
│ 🔍 名前/@ID/グループ   │  ページ: アカウント一覧 ／ 投稿 ／ 予約 …            │
│ [起動中のみ] [＋] [⋯] │                                                      │
│ ▼ 📁 本業 (12)         │                                                      │
│   ▼ ■ 告知用 (5)       │                                                      │
│     🟢 @alpha   1.2万  │                                                      │
│     🟡 @beta     340 ▶│                                                      │
│     🔴 @gamma      -   │                                                      │
│   ▶ ■ 雑談用 (7)       │                                                      │
│ ▶ 📁 実験 (4)          │                                                      │
│ ── グループなし (2)    │                                                      │
├───────────────────────┴──────────────────────────────────────────────────────┤
│ ● 起動 3/5 ・ ジョブ 2 実行中 ・ 最後のログ: @beta 要再ログイン（10:21）     │ ← 左下ログ UI-11
└──────────────────────────────────────────────────────────────────────────────┘
```

- 行: 状態アイコン（PRF-15）・@ID・フォロワー数・起動中は ▶。行クリック = 詳細（PRF-14）、ダブルクリック = ブラウザを開く。
- 右クリック = 行メニュー（開く / 別ウィンドウで開く / 停止 / 編集 / auth_token ログイン / X 情報更新 / シャドウバン判定 / 予約投稿 / 鍵 / 日本語化 / ゴミ箱へ）。

### S-02 プロファイル作成・編集ダイアログ

```
┌ 新規プロファイル ───────────────────────────────────────┐
│ 名前 [            ]  作成数 [1 ]（2 以上は 名前-01, -02…）│
│ グループ [告知用 ▼]   色 [■]   タグ [告知, 2026 ]        │
│ プロキシ (●登録済み [jp-01 ▼]  ○直接入力 [           ]) │
│          (○なし ※設定でプロキシ必須なら不可)             │
│ OS [Windows ▼]  タイムゾーン [IP に従う ▼] 言語 [IP に従う ▼] │
│ 起動 URL [https://x.com/home]                            │
│ エンジン [Camoufox（既定） ▼]  ※作成後は変更不可         │
│ □ X アカウントも登録する  auth_token [••••••••]           │
│ メモ [                                              ]    │
│                                  [キャンセル] [作成]     │
└──────────────────────────────────────────────────────────┘
```

### S-03 管理画面: プロファイル一覧（表）

```
┌ プロファイル ─────────────────────────────────────────────────────────────┐
│ [すべて▼ 正常/要再ログイン/凍結/鍵/ロック]  🔍 名前/@ID/メモ/タグ  [列▼] │
│ ☐ │状態│名前    │@ID     │グループ│プロキシ │出口IP     │OS/画面 │最終使用│
│ ☐ │🟢  │A-01    │alpha   │告知用  │jp-01    │203.0.113.4│Win     │今日    │
│ ☐ │🟡  │B-02    │beta    │告知用  │jp-02    │—          │Win     │3日前   │
│ … 選択 2 件: [グループ移動] [プロキシ変更] [Cookie書き出し] [起動] [停止]  │
│              [X情報更新] [ゴミ箱へ]                                       │
└───────────────────────────────────────────────────────────────────────────┘
```

### S-04 プロキシ画面

```
┌ プロキシ ──────────────────────────────────────────────────────────────┐
│ [＋追加] [一括追加(貼り付け)] [すべて検査] [空きを割り当て]  グループ[全部▼] │
│ 名前  │種類  │ホスト:ポート      │状態│出口IP     │地域/TZ        │遅延│稼働率│使用│
│ jp-01 │socks5│198.51.100.7:1080 │🟢  │203.0.113.4│JP/Asia/Tokyo  │120 │99% │1/1 │
│ jp-02 │http  │198.51.100.8:3128 │🔴  │—          │—              │—   │71% │1/1 │
└────────────────────────────────────────────────────────────────────────┘
```

## 2. 主な流れ

### 2.1 プロファイルを開く（表示起動）

```mermaid
sequenceDiagram
  actor U as 利用者
  participant UI as Flet
  participant PS as ProfileService
  participant BL as BrowserLauncher（ベース）
  participant R as runner
  participant WM as WindowManager（ドック）
  U->>UI: 行をダブルクリック
  UI->>PS: open(profile_id, mode)
  PS->>PS: ゴミ箱でない／プロキシ必須なら設定あり／同時起動上限（表示のみ数える）
  PS->>PS: Cookie 復号（01 の 4.4）、xam_launch.json を書く
  PS->>BL: start_thread(Profile, log_cb, on_ready=…)
  BL->>R: spawn（process.runner_command）
  R-->>BL: CONTROL:… / BROWSER_STARTED
  BL-->>PS: on_ready
  PS->>WM: mode=dock ならウィンドウ位置を合わせる
  PS->>PS: info_fetched_at が古ければ x.read_profile をジョブ投入（PRF-17）
```

### 2.2 auth_token でログイン

```mermaid
sequenceDiagram
  actor U as 利用者
  participant PS as ProfileService
  participant XC as XClient
  participant R as runner
  U->>PS: auth_token を入力（S-02 か詳細から）
  PS->>PS: secrets に保存
  PS->>XC: login_with_token(profile)
  XC->>R: x.login_with_token {auth_token}
  R->>R: context.add_cookies(auth_token) → x.com/home → detect()
  R-->>XC: {state:"ok", screen_name:"alpha"}
  XC->>PS: x_accounts 更新・health=ok
```

## 3. 機能

### PLT-11 アプリ内ブラウザ表示方式切替

- **目的**: X のブラウザを「別ウィンドウ」か「ドック（アプリの右に並べて追従）」で表示する。XDeck の「埋め込み」は Flet で実現できないため、ドックで代える（D-11）。
- **画面**: 設定 › 表示方式（全体の既定）、詳細パネルで個別上書き。ドック時はアプリの幅を左 40%・ブラウザを右 60% に並べる（比率は設定）。
- **流れ**: `xam/platform/windows/window.py` がブラウザのトップレベルウィンドウを探し（runner の PID の子プロセスのウィンドウを `EnumWindows` で列挙、推測）、`SetWindowPos` で位置・サイズを合わせる。アプリが移動・リサイズしたら 200 ms 間引きで追従。最小化は連動。
- **入力・検証**: 比率 30〜70%。
- **データ**: `settings.browser.display_mode`、`profiles.display_mode`。
- **API**: `POST /api/v1/x/profiles/{id}/open` `{ "mode": "window" | "dock" }`。
- **エラー**: ウィンドウが見つからない（5 秒）→ 別ウィンドウのまま表示し、ログに記録。
- **ゲート**: P1 終了時に WBS 2.7.4 で「埋め込み（`SetParent`）を試すか」を判断（推測: Firefox の子ウィンドウ化は描画や入力で問題が出やすい）。
- **受入基準**:
  - AC1: ドックでアプリを動かすと 0.5 秒以内にブラウザが追従する。
  - AC2: 別ウィンドウとドックを設定で切り替えると、次に開いたときから反映される。
  - AC3: 画面外に出たウィンドウを「画面内に戻す」（ツールメニュー）で戻せる。

### PLT-12 トレイ常駐・OS ログイン時自動起動

- **目的**: ウィンドウを閉じても予約やインプ通知が止まらないようにする。
- **画面**: トレイアイコンのメニュー（開く / 実行中のジョブ数 / 次の予約時刻 / すべてのブラウザを停止 / 終了）。設定 › 起動（「閉じたらトレイに残す」既定 ON、「Windows ログイン時に起動」既定 OFF、「起動時はトレイのみ」）。
- **流れ**: ウィンドウの閉じるボタン → ウィンドウを隠す（推測: Flet の閉じる操作を止めて非表示にする API を使う。版で名前が違うので P1 で確認）。初回だけ「トレイで動いています」通知。自動起動は `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` に `"<pythonw.exe>" -m xam --tray`（パッケージ版は exe）を書く。
- **データ**: `settings.startup.*`、レジストリ。
- **API**: `PATCH /api/v1/settings`（`startup.autostart` 等）。
- **エラー**: レジストリ書き込み失敗 → 設定を戻し通知。
- **受入基準**:
  - AC1: ウィンドウを閉じても 5 分後のローカル予約が実行される。
  - AC2: 自動起動 ON で Windows に再ログインすると、トレイに常駐して起動する。
  - AC3: トレイの「終了」で全ブラウザとジョブが止まりプロセスが残らない。

### PRF-01 アカウント別独立ブラウザ環境

- **目的**: 1 アカウント = 1 プロファイルで、Cookie・ストレージ・指紋・プロキシを分ける。**ベースの機能をそのまま使う**。
- **画面**: なし（S-02 の項目に反映）。
- **流れ**: ベースの `BrowserLauncher.start_thread()` → runner が `AsyncCamoufox(user_data_dir=camoufox_data\<名前>, persistent_context=True, fingerprint=load_or_create(...))`。指紋は初回生成で固定（ベース `fingerprint.py`）。
- **データ**: `camoufox_data\<名前>\`（ベース）、`profiles`。
- **API**: ベースの `POST /api/v1/browser/{name}/launch` と本アプリの `POST /x/profiles/{id}/open`。
- **エラー**: ベースの `LAUNCH_FAILED:` をそのまま表示。
- **受入基準**:
  - AC1: 2 つのプロファイルで別の X アカウントにログインし、同時に開いても混ざらない。
  - AC2: 各プロファイルの指紋（`GET /profiles/{name}/fingerprint`）が別で、再起動後も同じ。

### PRF-02 埋め込みブラウザ（本アプリでは別ウィンドウ＋ツールバー）

- **目的**: X を開き、タブ・戻る・更新・URL 欄・出口 IP・状態を扱う。本アプリではブラウザ自体のツールバーを使い、アプリ側に**コンパニオンバー**（UI-05）で補う。
- **画面**: Camoufox の標準 UI（Firefox と同じ）。アプリ側の詳細パネル上部に「このプロファイルのブラウザ」欄: 現在の URL、出口 IP（PRX-07）、状態ボタン、[戻る][更新][ホーム][URL を開く][外部ブラウザで開く]。
- **流れ**: アプリ側のボタンはベースの制御（`page/back`、`page/navigate`、`page/tabs`）を呼ぶ。「外部ブラウザで開く」は既定ブラウザで URL を開く（Cookie は共有しない旨を表示）。
- **データ**: なし（状態はメモリ）。
- **API**: ベースの `/api/v1/browser/{name}/page/*`。
- **エラー**: 制御が応答しない（10 秒）→ 「ブラウザが応答しません」＋[強制停止]。
- **受入基準**:
  - AC1: アプリの [ホーム] で、そのプロファイルのブラウザが `https://x.com/home` に移る。
  - AC2: 出口 IP と状態がアプリ側に表示される。

### PRF-03 タブ操作

- **目的**: 開いているタブの確認と、よく使う X の画面（ホーム・通知・メッセージ・検索・プロフィール）へのブックマーク。
- **画面**: 詳細パネルの「タブ」欄に一覧（タイトル・URL・選択中）、[＋]、[×]、★（ホーム/通知/メッセージ/検索/プロフィール）。縦タブは Firefox 標準の機能に任せる（推測: Firefox の版で有無が違う）。
- **流れ**: ベースの `page/tabs`、`tabs`（新規）、`tabs/{i}/select`、`DELETE tabs/{i}`。タブの復元はベース（`session.py`、`tabs.json`、最大 30）。
- **データ**: `camoufox_data\<名前>\tabs.json`（ベース）。
- **API**: ベースの `GET/POST /api/v1/browser/{name}/page/tabs` ほか。
- **エラー**: 最後のタブは閉じられない（ベースの仕様）→ 「停止」を案内。
- **受入基準**:
  - AC1: ★「通知」で新しいタブに `https://x.com/notifications` が開く。
  - AC2: 再起動後に前回のタブが開き直る。

### PRF-04 アカウントを別ウィンドウで開く

- **目的**: ドック中でも、特定のアカウントを別ウィンドウで開く。
- **画面**: 行メニュー「別ウィンドウで開く」。すでに開いていれば行に「別ウィンドウで開いています」。
- **流れ**: `open(profile_id, mode="window")`。起動中なら、そのウィンドウを前面化（`SetForegroundWindow`、推測）。
- **API**: `POST /api/v1/x/profiles/{id}/open {"mode":"window"}`。
- **エラー**: なし（起動失敗は PRF-01 と同じ）。
- **受入基準**:
  - AC1: ドック設定でも、このメニューで開いたものはドックしない。
  - AC2: 起動中に再度選ぶと、新しく起動せず前面に出る。

### PRF-05 新規プロファイル作成

- **目的**: プロファイルを 1 件または連番で作る。X アカウント（auth_token）も同時に登録できる。
- **画面**: S-02。
- **流れ**: 入力 → 検証 → `DbProfileManager.add_profile()`（ベースの `validate_profile_name` を使う）→ `x_accounts` 行を作る → auth_token があれば保存しログインジョブ（2.2）。
- **入力・検証**: 名前はベースの規則（空・重複〔大文字小文字無視〕・使えない文字は不可）。作成数 1〜100。プロキシ必須設定（PRX-05）なら未指定は不可。タグはカンマ区切り、各 1〜30 文字。
- **データ**: `profiles`、`profile_tags`、`x_accounts`、`secrets`、`profiles.json` ミラー。
- **API**: `POST /api/v1/x/profiles` `{name, count, group_id, color, tags[], proxy_id | proxy_text | null, os_type, timezone, locale, start_url, engine, memo, x_login: {auth_token}?}` → `201 {created: [ProfileOut]}`。
- **エラー**: `409 NAME_EXISTS`、`400 PROXY_REQUIRED`、`400 INVALID_PROXY`。
- **受入基準**:
  - AC1: 作成数 3 で「A-01〜A-03」ができ、同じグループに入る。
  - AC2: auth_token を付けて作ると、1 分以内に状態が緑になり @ID が表示される（有効なトークンの場合）。
  - AC3: 既存と大文字小文字だけ違う名前は作れない。

### PRF-06 一括インポート（JSON/CSV/貼り付け）

- **目的**: 多数のアカウントを表形式で取り込む。
- **画面**: 取込ウィザード 3 段: ①ファイルを選ぶ／貼り付け（形式自動判定、文字コード: 自動 / UTF-8 / Shift_JIS）②列の対応付け（見出しの自動対応。日本語見出し可）とプレビュー（先頭 50 行、行ごとの検証結果）③オプション（PRF-07）と実行。
- **流れ**: `ImportService.parse()` → `validate()` → プレビュー → `commit()`（1 行ずつ作成、失敗行は飛ばして一覧に残す）→ ログイン情報がある行はログインジョブを順番に投入（並列 2）。
- **入力・検証**: 対応列: 名前・グループ・フォルダ・プロキシ（`host:port:user:pass` / URL / 登録名）・プロキシグループ・OS・言語・タイムゾーン・メモ・タグ・auth_token・ユーザー名・パスワード・2FA キー・メール。JSON は 1 件 / 配列 / 複数ファイル。CSV は 1 行目が見出し。1 回 1,000 行まで。他ツールの書き出し形式は「列の対応付けを保存」（プリセット）で吸収する（特定ツールの形式は推測で決め打ちしない）。
- **データ**: `profiles` ほか PRF-05 と同じ。パスワード等は設定で保存許可がある場合だけ（Q-05）。
- **API**: `POST /api/v1/x/profiles/import/preview`（multipart か `{text}`）→ `{rows:[{index, values, errors[]}], columns_guess}`、`POST /api/v1/x/profiles/import/commit` `{token, mapping, options}` → `202 {job_id}`。
- **エラー**: 行ごと: `NAME_EXISTS`、`INVALID_PROXY`、`UNKNOWN_GROUP`（PRF-07 の選択次第）。ファイル: `ENCODING_ERROR`、`TOO_MANY_ROWS`。
- **受入基準**:
  - AC1: Shift_JIS・日本語見出しの CSV 100 行が文字化けせず取り込める。
  - AC2: 不正な行だけが飛ばされ、理由付きで一覧に残る。
  - AC3: auth_token 付きの行は、取込後にログインジョブが走る。

### PRF-07 一括インポート時のグループ/プロキシ自動割当

- **目的**: 取込時にグループとプロキシを自動で決める。
- **画面**: ウィザード ③ のオプション: 「無いグループは作る / 作らずグループなし」、プロキシ「行の指定を優先 → 無ければ空きを自動割当」「1 プロキシあたり N 件」「アカウントのグループと同名のプロキシグループから配る」。
- **流れ**: 行のグループ名 → 既存を検索（大文字小文字無視）→ 無ければ選択に従う。プロキシ: 行の値（文字列なら `proxies` に登録して参照）→ 無ければ `ProxyAllocator.allocate(group_hint, per_proxy)`（PRX-03 と同じ部品）。
- **データ**: `groups`、`proxies`、`profiles.proxy_id`。
- **API**: commit の `options`: `{create_missing_groups: bool, auto_assign_proxy: bool, per_proxy: int, proxy_group_from_account_group: bool}`。
- **エラー**: 空きプロキシが足りない → 足りない行は「プロキシなし」で作るか中止するかを事前に表示（プレビューで件数を出す）。
- **受入基準**:
  - AC1: 存在しないグループ名 3 種を含む CSV で「作る」を選ぶと 3 グループができる。
  - AC2: 「1 プロキシあたり 2」で 10 行・空きプロキシ 5 件のとき、各プロキシが 2 件ずつ使われる。

### PRF-08 プロファイル編集

- **目的**: 名前・メモ・タグ・グループ・色・プロキシ・起動 URL・指紋（OS・TZ・言語）を変える。
- **画面**: S-02 の編集版。指紋欄に「指紋を作り直す」（ベースの `DELETE /profiles/{name}/fingerprint`）。
- **流れ**: 起動中は「次回起動から反映」と表示（プロキシ・指紋・言語）。名前変更はベースの `update_profile` と同じくフォルダを移す（起動中は不可）。
- **入力・検証**: PRF-05 と同じ。エンジンは変えられない（ベースの `engine_locked`）。
- **データ**: `profiles`、`profile_tags`、`profiles.json`。
- **API**: `PATCH /api/v1/x/profiles/{id}`。
- **エラー**: `409 RUNNING`（名前変更）、`409 NAME_EXISTS`。
- **受入基準**:
  - AC1: 起動中にプロキシを変えると、次回起動で新しい出口 IP になる。
  - AC2: 名前を変えても Cookie（ログイン状態）が保たれる。

### PRF-10 フォルダー › グループ › アカウント階層

- **目的**: アカウントを 2 段で整理する。
- **画面**: S-01 の木。フォルダ・グループに色とメモ、折りたたみ。ドラッグで移動（アカウント→グループ、グループ→フォルダ）。投稿対象の選択画面でもグループで絞れる。
- **流れ**: ドロップ → `move(profile_ids, group_id)` → 並び順を振り直す。
- **入力・検証**: 名前 1〜40 文字、重複不可。フォルダ削除時は中のグループを「フォルダなし」へ。グループ削除時は中のアカウントを「グループなし」へ（アカウントは消さない）。
- **データ**: `folders`、`groups`、`profiles.group_id`、`sort_order`。
- **API**: `GET/POST /api/v1/folders`、`PATCH/DELETE /folders/{id}`、`GET/POST /groups`、`PATCH/DELETE /groups/{id}`、`POST /groups/reorder`、`POST /x/profiles/reorder`。
- **エラー**: `409 NAME_EXISTS`。
- **受入基準**:
  - AC1: アカウントを別グループへドラッグすると、再起動後もそこにある。
  - AC2: グループを消しても中のアカウントは「グループなし」に残る。

### PRF-11 アカウント並べ替え・並び順固定

- **目的**: 自由に並べ、固定したものは動かないようにする。
- **画面**: 行のドラッグ、行の 🔒（固定）。固定行はグループ内の先頭に固定順で並ぶ。
- **流れ**: 選択や起動で並びを変えない（「最近使った順」の自動並べ替えはしない）。フォルダ見出しへのドロップは移動。
- **データ**: `profiles.sort_order`、`pinned`。
- **API**: `POST /api/v1/x/profiles/reorder {group_id, ordered_ids[]}`、`PATCH /x/profiles/{id} {pinned}`。
- **受入基準**:
  - AC1: 固定した行は、他の行を動かしても位置が変わらない。
  - AC2: 並び順は再起動後も同じ。

### PRF-12 サイドバー一覧の検索

- **目的**: 名前・@ID・グループ名・フォルダ名で絞る。**ベースの検索**を拡張。
- **画面**: S-01 左上の検索欄。入力ごとに絞り込み（150 ms 間引き）。一致した親（フォルダ・グループ）は自動で開く。
- **流れ**: メモリ上の一覧に対して部分一致（大文字小文字・全角半角を区別しない。NFKC）。
- **API**: `GET /api/v1/x/profiles?q=…`。
- **受入基準**:
  - AC1: 「alp」で @alpha が出る。グループ名で検索すると、そのグループのアカウントが全部出る。
  - AC2: 1,000 件でも入力から 100 ms 以内に表示が変わる（07 の性能条件）。

### PRF-13 サイドバーのメニュー

- **目的**: よく使う一括操作の入口。
- **画面**: 左上 [⋯]: 起動中のみ表示 / 新規 / 整理（フォルダ・グループ編集）/ シャドウバン一括判定（P3 の MON-03 へ）/ 未登録アカウント判定（MON-04）/ 一括操作（S-03 を開く）/ 全アカウントの X 情報確認（PRF-20）/ 一覧更新 / 管理画面 / 予約投稿 / すべて停止。
- **流れ**: 各項目は該当画面かジョブを開くだけ。P3・P2 の機能はそのフェーズで有効化（それまでは灰色）。
- **API**: 各機能の API。`POST /api/v1/x/profiles/stop-all`。
- **受入基準**:
  - AC1: 「起動中のみ表示」で起動中の行だけになる。
  - AC2: 「すべて停止」で全ブラウザが止まり、実行中のジョブは中止される（確認あり）。

### PRF-14 アカウント詳細

- **目的**: 1 アカウントの情報と操作をまとめて見る。
- **画面**: 右ペインの詳細: アイコン・表示名・@ID・フォロワー/フォロー/投稿数・グループ・フォルダ・プロキシ（出口 IP）・ログイン状態（状態と理由・変化日時）・最終投稿（PST-15）・ボタン（開く / auth_token ログイン / X 情報更新 / シャドウバン判定 / 予約投稿 / 鍵 / 日本語化）。
- **流れ**: 表示時に `info_fetched_at` が 6 時間より古ければ、裏で `x_info_refresh`（PRF-17）を入れる（設定で無効化可）。
- **API**: `GET /api/v1/x/profiles/{id}`（`ProfileDetailOut`）。
- **受入基準**:
  - AC1: 全項目が表示され、ボタンから各機能へ移れる。
  - AC2: 状態の理由（例「ログイン画面に移動した」）が出る。

### PRF-15 アカウント状態アイコン

- **目的**: 正常・要再ログイン・凍結・鍵などを一目で分かるようにする。
- **画面**: 02 の 7.2 の色と記号。ホバーで理由と時刻。アイコンを押すと `x.health_probe` を実行し結果を通知。
- **流れ**: `HealthService.set_state()` がイベントを流し、UI は該当行だけ再描画。
- **データ**: `x_accounts.health_*`、`is_protected`、`health_events`。
- **API**: `POST /api/v1/x/profiles/{id}/health/probe` → `{state, reason}`。
- **受入基準**:
  - AC1: Cookie を消したプロファイルで probe すると黄（要再ログイン）になる。
  - AC2: 鍵アカウントは状態色に加えて鍵が出る。

### PRF-16 auth_token ログイン／自動ログイン

- **目的**: auth_token で（再）ログインする。設定で許可した場合は保存した資格情報で入力を補助する。
- **画面**: 詳細の [auth_token ログイン]（入力欄、保存済みなら「保存した値で再ログイン」）。[自動ログイン]（資格情報を保存しているときだけ表示）。
- **流れ**: 2.2 の図。自動ログインは `x.login_assist`：ID → パスワード → 2FA（TOTP を生成）。本人確認や Captcha が出たら止め、表示起動して利用者に任せる（02 の 7.3）。
- **入力・検証**: auth_token は空白を除去。保存許可が OFF のときパスワード欄は出さない。
- **データ**: `secrets`（`auth_token`、任意で `x_password`、`x_totp`、`x_email`）、`x_accounts.login_method`。
- **API**: `POST /api/v1/x/profiles/{id}/login/token {auth_token?}`（省略時は保存値）、`POST /x/profiles/{id}/login/assist`。
- **エラー**: `NEEDS_LOGIN`（トークン無効）、`ACCOUNT_LOCKED`、`CAPTCHA`。
- **受入基準**:
  - AC1: 有効な auth_token で、要再ログインのアカウントが緑に戻る。
  - AC2: 無効なトークンでは黄のままで、理由「トークンが無効」が出る。
  - AC3: Captcha が出たら自動入力を止め、ブラウザを表示して通知する。

### PRF-17 X 情報の取得（フォロワー数等）

- **目的**: フォロワー数・フォロー数・投稿数・凍結・鍵を取る。登録直後にも自動で取る（設定）。
- **画面**: 詳細と一覧の数値。取得日時をホバーで表示。
- **流れ**: `x_info_refresh` ジョブ → `x.read_profile`（内部→失敗時 DOM）→ `x_accounts` と `follower_snapshots`（ANA-05）を更新。
- **データ**: `x_accounts`、`follower_snapshots`、`avatars\`。
- **API**: `POST /api/v1/x/profiles/{id}/refresh-info` → `202 {job_id}`。
- **エラー**: 02 の 8 節。
- **受入基準**:
  - AC1: 取得後、X の画面と同じフォロワー数（表示の丸め〔例 1.2 万〕の範囲内）になる。
  - AC2: 凍結アカウントは赤になる。

### PRF-18 プロファイル一覧（管理画面）

- **目的**: 全プロファイルを表で見る。
- **画面**: S-03。状態で絞り込み（すべて / 正常 / 要再ログイン / 凍結 / 鍵 / ロック / 起動中）、検索（名前・@ID・メモ・タグ）、列（状態・名前・@ID・グループ・プロキシ・出口 IP・OS・最終使用・フォロワー・タグ）の表示切替、列見出しで並べ替え。1 ページ 100 行。
- **API**: `GET /api/v1/x/profiles?health=&q=&group_id=&tag=&running=&sort=&page=`。
- **受入基準**:
  - AC1: 「凍結」で絞ると凍結のアカウントだけが出る。
  - AC2: メモの語で検索できる。

### PRF-19 プロファイル一括操作

- **目的**: 選んだ複数プロファイルに同じ管理操作をする（X への書き込みは含まない）。
- **画面**: S-03 の選択バー: グループ移動 / プロキシ変更（PRF-21）/ Cookie 書き出し（PRF-22）/ 起動 / 停止 / X 情報更新 / ゴミ箱へ。
- **流れ**: 起動は同時起動上限（PRF-29）に従い順番待ち。ゴミ箱は起動中を除外して件数を表示（ベースの `bulk_skip_running` と同じ考え方）。
- **API**: `POST /api/v1/x/profiles/bulk {ids[], op, params}` → 管理操作は同期 `200 {done, skipped[]}`、起動・情報更新は `202 {batch_id}`。
- **受入基準**:
  - AC1: 20 件を選んで「グループ移動」が 1 秒以内に終わる。
  - AC2: 起動中を含めて「ゴミ箱へ」すると、起動中は飛ばされ理由が出る。

### PRF-20 フォロワー数の一括取得

- **目的**: 多数のアカウントの X 情報をまとめて取る。
- **画面**: ダイアログ: 対象（未取得のみ / 未取得＋6 時間以上古い / 全部）、方式（内部リクエスト〔既定〕/ ブラウザ〔ヘッドレス〕）、同時に開く数（1〜5、既定 2）。進み具合パネル（ACT-06）と [中止]。
- **流れ**: `x_info_refresh` を対象ごとに投入（同じ `batch_id`）。内部リクエストで失敗したら同じジョブ内で DOM に切り替える。裏起動は同時起動上限に数えない。
- **データ**: PRF-17 と同じ。
- **API**: `POST /api/v1/x/profiles/refresh-info {scope, method, parallel, ids?}` → `202 {batch_id, count}`。
- **受入基準**:
  - AC1: 50 件で、成功・失敗の件数と失敗理由がパネルに出る。
  - AC2: [中止] で 10 秒以内に新しい取得が止まる。
  - AC3: 読み取り間隔が `pacing.read_gap_per_account_s` を下回らない。

### PRF-21 プロキシ一括変更

- **目的**: 選んだプロファイルのプロキシを、配る・揃える・外す。
- **画面**: ダイアログ: 「プロキシグループから順に配る」（1 プロキシあたりの上限を考慮）/「1 つに揃える」/「外す」。各プロキシの使用数を表示。起動中は「次回から反映」。
- **流れ**: `ProxyAllocator` が上限（`proxies.max_profiles`）を守って割り当て。足りなければ割り当てられない件数を事前に表示。
- **API**: `POST /api/v1/x/profiles/bulk {op:"set_proxy", params:{strategy:"distribute"|"single"|"clear", proxy_group_id?, proxy_id?}}`。
- **受入基準**:
  - AC1: 「配る」で各プロキシの使用数が上限を超えない。
  - AC2: プロキシ必須（PRX-05）が ON のとき「外す」には警告が出る。

### PRF-22 Cookie 一括書き出し

- **目的**: 選んだプロファイルの Cookie を `@handle.json` で書き出す。
- **画面**: 出力先フォルダを選ぶ → 進み具合 → 結果（書き出した数・飛ばした数）。
- **流れ**: 停止中のプロファイルはベースの `cookie_tool.py export`（ヘッドレス）、起動中は制御経由で取得（推測: ベースは起動中も `GET /profiles/{name}/cookies` に対応。P1 で確認）。ファイル名は `@<screen_name>.json`（無ければプロファイル名）。Cookie が無いものは飛ばす。
- **データ**: 書き出しファイル（平文）。書き出し前に「Cookie はログインそのもの。扱いに注意」を表示。
- **API**: `POST /api/v1/x/profiles/bulk {op:"export_cookies", params:{dir, format:"json"|"netscape"}}`。
- **受入基準**:
  - AC1: 10 件で 10 ファイルができ、別プロファイルへ取り込むとログインできる。
  - AC2: Cookie の無いプロファイルは飛ばされ、結果に出る。

### PRF-23 プロファイル並べ替え（管理画面）

- **目的**: 表の行をドラッグで並べ替える（絞り込みが無いときだけ）。
- **画面**: S-03 で絞り込み・列ソートが無いときだけドラッグ可能。
- **API**: `POST /api/v1/x/profiles/reorder`。
- **受入基準**:
  - AC1: 並べ替えがサイドバーにも反映される。
  - AC2: 絞り込み中はドラッグできない（理由を表示）。

### PRF-24 ゴミ箱（復元 7 日）

- **目的**: 削除を 7 日間取り消せるようにする。
- **画面**: 管理画面 › ゴミ箱: 名前・削除日時・残り日数・[復元][完全に削除]。ゴミ箱のプロファイルは起動できない。
- **流れ**: 削除 → `deleted_at` を設定、関連する予約（未実行）を停止状態にし一覧に表示。7 日後の掃除ジョブで `purge()`（データフォルダ、`secrets`、DB 行を消す）。
- **データ**: `profiles.deleted_at`。
- **API**: `GET /api/v1/x/trash`、`POST /x/trash/{id}/restore`、`DELETE /x/trash/{id}`。
- **エラー**: 復元時に同名がある → `409 NAME_EXISTS`（名前変更を促す）。
- **受入基準**:
  - AC1: 削除から 7 日以内なら、ログイン状態のまま復元できる。
  - AC2: 7 日を過ぎると完全に削除され、フォルダも消える。
  - AC3: ゴミ箱のプロファイルは API からも起動できない（`409 IN_TRASH`）。

### PRF-26 セッション切れ表示

- **目的**: ログインが切れたアカウントに印を付ける。
- **画面**: 黄アイコン＋一覧の絞り込み「要再ログイン」。通知「@beta のログインが切れました」。
- **流れ**: どのジョブでも `detect()` が `needs_login` を返したら状態を変える（02 の 7 節）。再ログインで解消。
- **受入基準**:
  - AC1: ジョブ中にログイン切れを検知すると、そのジョブは `NEEDS_LOGIN` で止まり、アイコンが黄になる。
  - AC2: 再ログインで緑に戻り、止まっていた予約は猶予内なら再実行される。

### PRF-27 Cookie/セッションの保存・復元

- **目的**: ログイン状態を保ち、書き出し・取り込みできる。**ベースの機能**。
- **画面**: 詳細 › Cookie: [書き出し（JSON / Netscape）][取り込み]（ベースのダイアログを日本語化）。
- **流れ**: ベースの `cookies.py` / `cookie_tool.py`。停止中の暗号化（01 の 4.4）を前後に挟む。
- **API**: ベースの `GET/POST /api/v1/profiles/{name}/cookies`。
- **受入基準**:
  - AC1: 書き出した Cookie を別プロファイルに取り込むとログインできる。
  - AC2: アプリを再起動してもログイン状態が保たれる。

### PRF-28 起動時に前回のアカウントを開く

- **目的**: アプリ終了時に開いていたプロファイルを、次の起動で開き直す。
- **画面**: 設定 › 起動「前回開いていたアカウントを開く」（既定 ON）。
- **流れ**: 終了時に `was_open_on_exit` を記録 → 起動時に同時起動上限の範囲で順に開く（間隔 3 秒）。各プロファイルのタブはベースのタブ復元で戻る。
- **API**: `PATCH /api/v1/settings {"browser.restore_last": bool}`。
- **受入基準**:
  - AC1: 3 件開いて終了 → 再起動で 3 件開き、前回のタブが表示される。
  - AC2: 上限 2 のときは 2 件だけ開き、残りは通知に出る。

### PRF-29 同時起動数の上限

- **目的**: 画面に出すブラウザの数を制限する（0=無制限）。裏起動は数えない。
- **画面**: 設定 › ブラウザ「同時に表示する数」。上限に達したら「上限です。どれかを閉じるか上限を上げてください」。
- **流れ**: `BrowserLauncher` に起動の種類を渡し（B-05）、表示起動の数だけ数える。裏起動は別枠（`jobs.max_background_browsers`）。
- **API**: `PATCH /api/v1/settings {"browser.max_visible": int}`。
- **エラー**: `409 VISIBLE_LIMIT`。
- **受入基準**:
  - AC1: 上限 2 で 3 件目を開くと拒否される。
  - AC2: 裏起動のジョブが動いていても、表示の上限には影響しない。

### PRF-30 軽量化（バックグラウンドタブ停止・音声）

- **目的**: メモリと CPU を節約する。
- **画面**: 設定 › 軽量化: 「裏のタブを N 分で休止」（0=しない）、「起動時にミュート」、プロファイルごとのミュート切替。
- **流れ**: `xam_launch.json` の `firefox_user_prefs` に反映（推測: タブ休止・音量の Firefox 設定名は P1 で確認して台帳化）。起動中のプロファイルのミュートは制御経由でページの音声を止める（推測）。
- **データ**: `settings.browser.bg_tab_suspend_min`、`mute_on_launch`、`profiles.muted`。
- **受入基準**:
  - AC1: ミュート ON のプロファイルで動画の音が出ない。
  - AC2: 休止 5 分の設定で、裏のタブのメモリが下がる（推測: 計測方法は 07 で定義）。

### PRF-31 ブラウザの UI を出さない／リンクを別タブで開く

- **目的**: X だけを見る簡素な表示にする。
- **画面**: 設定 › ブラウザの表示方式「シンプル表示（ツールバーを隠す）」「リンクは新しいタブで開く」。
- **流れ**: シンプル表示はプロファイルフォルダの `chrome\userChrome.css` と、それを読む設定（推測: Firefox の `toolkit.legacyUserProfileCustomizations.stylesheets`）で実現。Camoufox が許すかは P1 で確認し、だめなら「ツールバーの最小化」までに留める。
- **受入基準**:
  - AC1: シンプル表示 ON で、アドレスバーとタブ列が見えない（確認できた場合）。
  - AC2: 確認できない場合は設定が灰色になり理由が出る。

### PRF-32 広告ブロック

- **目的**: 広告・トラッカー・X のプロモ投稿を隠す。既定は OFF。
- **画面**: 設定 › ブラウザ「広告ブロック（全体の既定）」、プロファイルごとの上書き。
- **流れ**: Camoufox 同梱の uBlock Origin を使う。OFF のときは `exclude_addons=[DefaultAddons.UBO]`（02 の 10 節）。
- **データ**: `settings.browser.adblock_default`、`profiles.adblock`。
- **受入基準**:
  - AC1: OFF ではアドオン一覧に uBlock Origin が無い、ON ではある。
  - AC2: ON で X のプロモ投稿が隠れる（推測: uBO の既定リストに X のプロモ向けの規則がある場合。無ければ受入基準から外し、自前の規則を足すか判断）。

### PRF-33 新規プロファイルの既定値

- **目的**: 新規作成時の OS・言語・起動 URL・プロキシ必須を決めておく。
- **画面**: 設定 › 新規プロファイルの既定値。
- **データ**: `settings.profile.defaults`。
- **API**: `PATCH /api/v1/settings`。
- **受入基準**:
  - AC1: 既定の OS を macOS にすると、新規ダイアログの初期値が macOS になる。
  - AC2: プロキシ必須 ON で、プロキシ無しの作成ができない。

### PRF-35 ダイアログ前面表示

- **目的**: アプリのダイアログがブラウザの裏に隠れないようにする。
- **流れ**: 重要なダイアログ（確認・エラー・本人確認の案内）を開くとき、アプリのウィンドウを一時的に最前面にして前面化し、閉じたら戻す（推測: Flet のウィンドウ設定 `always_on_top` 相当）。
- **受入基準**:
  - AC1: ブラウザが前面のときに確認ダイアログが出ても、ダイアログが見える。

### UI-01 メイン画面レイアウト

- **目的**: 左一覧・上部バー・ページ・左下ログの骨格。
- **画面**: S-01。ベースの Flet UI（`src/ui/app.py`、`components/sidebar.py`、`content_area.py`）は残すが、本アプリの起動では `xam/ui/shell.py` を使う。
- **流れ**: ページ切替はシェル内のルーティング（`/profiles`、`/compose`、`/schedules`、`/search`、`/monitor`、`/analytics`、`/ai`、`/proxies`、`/settings`、`/logs`）。
- **受入基準**:
  - AC1: 1366×768 でも横スクロールなしで主要部分が見える。
  - AC2: 左の一覧幅をドラッグで変え、次回も保たれる。

### UI-02 上部バー

- **目的**: 主要機能への入口。
- **画面**: S-01 上段。P6 にあたる「ポスト操作」「アカウント操作（一括）」は置かない。通知ベル（未読数）と ⌘K（UI-04、P4）。
- **受入基準**:
  - AC1: 各ボタンで該当ページに移る。まだ無いフェーズの機能は灰色で「準備中」。

### UI-03 ツールメニュー

- **目的**: 全機能を一覧で並べたメニュー。
- **画面**: 上部バー [≡ツール]。カテゴリ（アカウント / 投稿・予約 / 検索・監視 / 分析 / AI / プロキシ・拡張 / 設定・ログ / ヘルプ）。
- **受入基準**:
  - AC1: 対象 138 機能のうち画面を持つものすべてに、ここから行ける（チェック表で確認）。

### UI-11 トースト通知・左下ログ表示

- **目的**: ジョブの成否などを短く知らせ、左下に最新ログを出す。
- **画面**: 右下トースト（成功は 3 秒、エラーは押すまで）。左下に最新 1 行、押すとログページ（ADM-03）。
- **流れ**: `NotificationService.emit(kind, severity, title, body, link)` → DB 保存 → UI（トースト）／ OS（UI-12）／ Discord（ADM-06）へ配る。
- **データ**: `notifications`、`app_events`。
- **API**: `GET /api/v1/notifications`、`POST /notifications/read`、SSE `GET /events`。
- **受入基準**:
  - AC1: ジョブ失敗時に、理由付きのトーストと左下ログが出る。
  - AC2: トーストのリンクで該当画面に移る。

### UI-12 OS 通知

- **目的**: アプリが隠れていても、重要なことを Windows の通知で知らせる。
- **画面**: 設定 › 通知: 種類ごとに ON/OFF（インプ達成・凍結/ロック・予約失敗・プロキシ断・新着検索）。
- **流れ**: Windows のトースト通知（推測: `windows-toasts` 等のライブラリか PowerShell 経由。P1 で決定）。押すとアプリを前面化して該当画面へ。
- **受入基準**:
  - AC1: トレイ常駐中に予約失敗が OS 通知で出る。
  - AC2: 種類を OFF にすると出ない。

### PRX-01 プロキシ設定（プロファイル毎）

- **目的**: プロファイルにプロキシを割り当てる。よく使うプロキシは登録して使い回す。**ベースの解析・接続を使う**。
- **画面**: S-02 のプロキシ欄、S-04 の登録。
- **流れ**: 直接入力された文字列はベースの `parse_proxy()` で解析し `proxies` に登録して参照（ラベル自動: `host:port`）。起動時に `xamproxy:<id>` を実文字列へ置換（01 の 5 節）。
- **入力・検証**: ベースが受ける形式（`user:pass@host:port`、`host:port:user:pass`、`socks5://…`）。種類は http/https/socks4/socks5。
- **データ**: `proxies`、`secrets`（パスワード）、`profiles.proxy_id`。
- **API**: `GET/POST /api/v1/proxies`、`PATCH/DELETE /proxies/{id}`。
- **受入基準**:
  - AC1: 認証付き SOCKS5 で起動し、出口 IP がプロキシのものになる。
  - AC2: 同じプロキシを 2 回入力しても 1 件にまとまる。

### PRX-02 プロキシ一覧・疎通確認

- **目的**: 登録プロキシの状態（出口 IP・地域・TZ・稼働率・遅延）を見る。
- **画面**: S-04。
- **流れ**: [検査] → ベースの `check_proxy_sync` と `geo_check` → `proxy_checks` に記録 → `proxies` を更新。稼働率は直近の検査の成功率。
- **API**: `POST /api/v1/proxies/{id}/check`、`POST /proxies/check-all` → `202 {batch_id}`。ベースの `POST /proxy/check` も残す。
- **受入基準**:
  - AC1: 検査で出口 IP・国・TZ・遅延が表示される。
  - AC2: 止まっているプロキシは赤になり、稼働率が下がる。

### PRX-03 空きプロキシ一括割当

- **目的**: プロキシの無いプロファイルに、空いているプロキシを配る。
- **画面**: S-04 [空きを割り当て]: 対象（プロキシ無しのプロファイル全部 / 選択中）、1 プロキシあたり N、プロキシグループの指定、状態が「up」のものだけ。
- **流れ**: `ProxyAllocator.allocate()`: 使用数が少ない順・同じグループ優先で割り当て。結果をプレビューして確定。
- **API**: `POST /api/v1/proxies/assign-free {profile_ids?, per_proxy, proxy_group_id?, only_up}` → `{plan:[{profile_id, proxy_id}], unassigned:[]}`、`?commit=true` で確定。
- **受入基準**:
  - AC1: 上限を守って割り当てられ、足りない分は一覧で示される。

### PRX-04 プロキシから地域・タイムゾーン自動設定

- **目的**: 出口 IP に合わせて TZ・言語・位置を自動で合わせる。**ベース（Camoufox の geoip）をそのまま使う**。
- **画面**: S-02 の TZ・言語「IP に従う」（既定）。
- **流れ**: ベースの runner が `exit_ip()` → `geoip=ip` → 未指定なら `stable_locale()`。
- **受入基準**:
  - AC1: 日本の出口 IP で、ページの `Intl` のタイムゾーンが Asia/Tokyo になる。

### PRX-05 プロキシ無しでは起動させない

- **目的**: うっかり自宅の IP で X を開かないようにする。
- **画面**: 設定 › プロキシ「プロキシ無しでは起動しない」（既定 ON）。
- **流れ**: 起動前チェック（2.1）で拒否。裏起動のジョブも同じ。
- **API**: 起動系 API が `400 PROXY_REQUIRED`。
- **受入基準**:
  - AC1: ON でプロキシ無しのプロファイルを開こうとすると拒否される（UI・API・ジョブのいずれでも）。

### PRX-06 ローカルアドレスは直結

- **目的**: `127.0.0.1` / `localhost` への通信はプロキシを通さない。
- **流れ**: Playwright の `proxy.bypass` に `localhost,127.0.0.1,::1` を入れる（推測: ベースの `parse_proxy()` の戻り値に `bypass` を足す。Camoufox が受け付けるか P1 で確認）。
- **受入基準**:
  - AC1: プロキシ設定中でも `http://127.0.0.1:<port>` のページが開ける。

### PRX-07 プロキシ接続設定の画面（出口 IP 表示）

- **目的**: いまの出口 IP をすぐ確かめる。**ベースの IP 確認**を使う。
- **画面**: 詳細パネルとコンパニオンバーに出口 IP・国旗・[再確認]。
- **流れ**: ベースの `GET /profiles/{name}/ip-check`（Cloudflare / ipinfo / ip-api）。
- **受入基準**:
  - AC1: [再確認] で 10 秒以内に出口 IP が更新される。

### PRX-10 Cookie/ブラウザ指紋の分離

- **目的**: 指紋（OS・画面・言語・TZ）をプロファイルごとに持つ。**ベースの機能**。
- **画面**: S-02 の OS、詳細の「指紋」（画面サイズ・GPU などの要約、`GET /profiles/{name}/fingerprint`）。
- **流れ**: ベースの `fingerprint.load_or_create()`。
- **受入基準**:
  - AC1: 2 つのプロファイルで、指紋確認サイト（07 で指定）の結果が別になる。


---

<!-- 03-features-P2.md -->

# 03-P2 投稿・予約（1 アカウントずつ・安全側）

作成日: 2026-11-29（JST）／ 対象機能 35 件 ／ WBS: 2.4.6, 2.4.9, 2.4.10, 5.1.1, 5.2〜5.7, 5.9, 6.1〜6.5, 20.3, 21.1, 21.2

**前提（D-03/D-04 の読み替え）**: 1 つの投稿は 1 つのアカウントのもの。複数アカウントへ同じ本文を配る機能（PST-01）と被アクション（PST-12）は作らない。複数アカウントの予約を一度に作る場合も、**本文はアカウントごとに別**（テンプレ抽選・スピン展開・手入力）で、同文ガード（02 の 6 節 `pacing.same_text_guard_h`）を必ず通す。

## 1. 画面

### S-10 投稿作成

```
┌ 投稿 ────────────────────────────────────────────────────────────────────────┐
│ 投稿するアカウント: [@alpha ▼]（グループで絞る [告知用 ▼]）  最後の投稿: 今日 09:12 │
│ 種類: (●ポスト ○リプ[返信先URL       ] ○コミュニティ[URL       ])              │
│ ┌本文──────────────────────────────────────────────┐ 残り 214 文字           │
│ │新作のお知らせ {です|だよ}！ #新作                 │ [テンプレ] [AIカード]    │
│ └──────────────────────────────────────────────────┘ [展開を確認]            │
│ 本文の出どころ: (●この本文 ○テンプレから抽選[グループ▼][ランダム/登録順])     │
│ メディア: [＋画像/動画] [ライブラリから N 枚 ▼]  [img1][img2]   投票: [＋]     │
│ スレッド: [＋続けて投稿]  1) 本文… すぐ後 ▼  2) 本文… 10 分後 ▼               │
│ 実行: 方式 (●ブラウザで表示 ○裏で実行)  日時 [今すぐ ▼ / 2026-12-01 21:00]   │
│       予約方式 (●X の予約 ○このアプリの予約)                                  │
│                                              [確認へ]                         │
├──────────────────────────────────────────────────────────────────────────────┤
│ 結果: 21:00 @alpha 予約済み（このアプリ）  ／ 09:12 @alpha 投稿済み 🔗           │
└──────────────────────────────────────────────────────────────────────────────┘
```

アカウント選択は 1 件。「複数アカウントで順に出す」ボタンは**置かない**。別アカウントで出すときは、アカウントを変えてもう一度作る（その際、同文ガードで直近の同文を警告・拒否）。

### S-11 予約一覧

```
┌ 予約 ──────────────────────────────────────────────────────────────────────────┐
│ [このアプリの予約] [X の予約] [X にある予約を確認]   🔍 本文/@ID/名前  [状態 ▼]  │
│ ☐│日時           │アカウント     │本文（先頭）       │方式      │状態     │      │
│ ☐│12/01 21:00    │🖼 Alpha @alpha │新作のお知らせ…    │アプリ     │待機     │[取消]│
│ ☐│12/01 08:30    │🖼 Beta  @beta  │おはよう…          │X の予約   │X と一致 │[取消]│
│ ☐│11/30 22:00    │🖼 Beta  @beta  │スレッド 1/3       │アプリ     │失敗 ⚠ 要再ログイン │
│ 選択 2: [取消] [この一覧から消す]                                                │
└──────────────────────────────────────────────────────────────────────────────┘
```

### S-12 テンプレ・画像ライブラリ

```
┌ テンプレ ─────────────────────────┬──────────────────────────────────────┐
│ グループ                           │ ☐ │本文                    │画像│使用│
│  ▸ 未分類 (12)                     │ ☐ │おはようございます…     │ 1  │ 3  │
│  ▸ 朝 (30)   ⋯                     │ ☐ │{今日|本日}も…          │ 0  │ 0  │
│  ▸ 夜 (25)                         │ 選択: [移動][削除][書き出し]          │
│ [＋グループ] [一括登録] [読み込み] │ [＋テンプレ]                          │
└───────────────────────────────────┴──────────────────────────────────────┘
```

### S-13 定時ランダム投稿（ルール）

```
┌ ルール「朝の投稿」 ───────────────────────────────────────────┐
│ アカウント [@alpha ▼]   状態 [停止中 ▶開始]                    │
│ 内容: (●テンプレ[朝, 夜 ▼] ＋画像ライブラリから[1 ▼]枚)         │
│       (○指定アカウントのメディア付き投稿 ⚠ 既定 OFF・Q-02)      │
│ 時刻: (●毎日 [08:30][21:00] ○曜日別 ○毎時 N 枠) ゆらぎ ±[10]分   │
│ 同じ文は [24] 時間空ける   予約方式 (●アプリ ○X の予約[3]日先まで)│
│ 投稿先 (●通常 ○コミュニティ[URL])                               │
│ 次の 7 日の予定: 12/01 08:37, 21:04, 12/02 08:24 …              │
│                                  [複製] [削除] [保存]            │
└────────────────────────────────────────────────────────────────┘
```

## 2. 主な流れ

### 2.1 投稿の確定（作成 → 確認 → 実行/予約）

```mermaid
sequenceDiagram
  actor U as 利用者
  participant UI as S-10
  participant PS as PostService
  participant G as SameTextGuard
  participant Q as JobQueue
  U->>UI: [確認へ]
  UI->>PS: preview(draft)
  PS->>PS: スピン展開・テンプレ抽選・メディア抽選（確定値を作る）
  PS->>G: check(content_hash, profile_id)
  G-->>PS: ok / warn（他アカウントで 24h 以内に同文）
  PS-->>UI: 確認画面（PST-14）
  U->>UI: [実行]
  UI->>PS: submit(draft, confirmed_preview_token)
  alt 今すぐ
    PS->>Q: post_publish（run_at=now）
  else このアプリの予約
    PS->>Q: post_publish（run_at, not_after=run_at+6h）
  else X の予約
    PS->>Q: x_native_schedule_create（run_at=now）
  end
  PS-->>UI: posts.id、結果欄に追加
```

確認画面で見せた展開後の本文・メディアを、そのまま実行に使う（実行時に抽選し直さない）。

### 2.2 このアプリの予約の実行

00 の 6 節の図。猶予（6 時間）を過ぎたら `expired`（SCH-20）。

## 3. 機能

### PST-02 投稿済みの印と「未投稿のみ」

- **目的**: どのアカウントで今日すでに出したかを一目で分かるようにする。
- **画面**: S-10 のアカウント選択と左の一覧に印: 緑の点=今日このアプリから投稿、灰=過去に投稿、点線=未投稿。ホバーで最終投稿の時刻と本文。選択リストに「未投稿のみ」フィルタ。
- **流れ**: `posts` の `status='posted'` の最新を引く（JST の日付で「今日」判定）。
- **データ**: `posts`（`ix_posts_profile_time`）。
- **API**: `GET /api/v1/posts/last-by-profile` → `[{profile_id, posted_at, body_head}]`。
- **受入基準**:
  - AC1: 投稿直後にそのアカウントの印が緑になる。
  - AC2: 日付が変わると灰になる。

### PST-03 通信方式（ブラウザで表示 / 裏で実行）

- **目的**: 投稿を「表示中のブラウザで行う」か「画面を出さず裏で行う」か選ぶ。
- **画面**: S-10 の「実行: 方式」。
- **流れ**: どちらも DOM 操作（02 の 4 節、D-10）。ブラウザ方式は表示起動（起動中なら借用）して操作を見せる。裏方式は裏起動（ヘッドレス）で行い、終わったら閉じる（起動中なら借用して閉じない）。
- **データ**: `posts.method`。
- **API**: `POST /api/v1/posts` の `method: "browser" | "background"`。
- **受入基準**:
  - AC1: 裏方式で、ブラウザのウィンドウが出ずに投稿される。
  - AC2: 裏方式で起動したブラウザは、終了後 10 秒以内に閉じる。

### PST-04 投稿種類（ポスト / リプ / コミュニティ）

- **目的**: 通常の投稿、返信、コミュニティへの投稿を作る。
- **画面**: S-10 の種類。リプは返信先 URL、コミュニティは URL（参加済みが必要）。
- **流れ**: `x.post(kind=…)`。リプは返信先を開いて返信欄に入力。コミュニティはコミュニティのページから投稿（推測: 画面の作りは P2 で観測）。
- **入力・検証**: 返信先 URL は `https://x.com/<user>/status/<数字>` の形（`twitter.com` も受けて正規化）。コミュニティ URL は `https://x.com/i/communities/<数字>`（推測）。
- **エラー**: 返信先が消えている → `X_REJECTED`（理由「返信先が見つからない」）。コミュニティ未参加 → `X_REJECTED`。
- **受入基準**:
  - AC1: 返信先 URL に対する返信が、そのスレッドにつながって投稿される。
  - AC2: 未参加コミュニティでは失敗し、理由が出る。

### PST-05 実行間隔と並列数

- **目的**: 連続して実行するときの待ち時間と、同時に動かすアカウント数を決める。
- **画面**: 設定 › 実行のペース（02 の 6 節の値）。S-10 では予約の「同じアカウントで N 回・M 分おき」を指定するときに、最短間隔より短い値を拒否。
- **流れ**: `Pacer`（02 の 6 節）と `parallel_accounts`。
- **データ**: `settings.pacing.*`。
- **受入基準**:
  - AC1: 同じアカウントの投稿が `write_gap_per_account_s` の下限より短い間隔で実行されない。
  - AC2: 並列 2 のとき、同時に動くアカウントは 2 つまで。

### PST-06 スピン記法

- **目的**: `{A|B|C}` で文面に揺らぎを持たせる。
- **画面**: S-10 の [展開を確認]（ランダムに 5 例を表示、全組合せ数も表示）。
- **流れ**: `SpinParser.expand(text, rng)`。入れ子を許す（`{a|{b|c}}`）。`\{` `\|` でエスケープ。展開は確認画面の時点で確定。
- **入力・検証**: 括弧の対応が取れないときはエラー位置を示す。展開後の文字数が上限（X の文字数。全角は 2 として数える、推測: 260 字相当の計算は P2 で確認）を超える組合せがあれば警告。
- **API**: `POST /api/v1/posts/preview {body, samples:5}` → `{samples[], combinations, max_len, errors[]}`。
- **受入基準**:
  - AC1: `{A|B}{1|2}` の組合せ数が 4、例に 4 種が現れる。
  - AC2: 括弧の閉じ忘れで、位置付きのエラーになる。

### PST-07 画像・動画添付

- **目的**: 画像（最大 20 枚）または動画・GIF（1 つ）を付ける。
- **画面**: S-10 のメディア欄（ドラッグで追加、並べ替え、削除）。
- **流れ**: 選んだファイルを `media` に取り込み（sha256 でアプリ内にコピー）、実行時に `set_files(paths)`。アップロードの完了を待つ（02 の 4.2）。
- **入力・検証**: 形式 png/jpg/webp/gif/mp4/mov。画像と動画の混在不可。枚数・サイズの上限は X 側の制限に合わせ、台帳の `limits` で持つ（推測: 20 枚という上限は XDeck の記載。X 側の実際の上限は P2 で確認し、低ければそちらに合わせる）。
- **データ**: `media`、`post_media`。
- **エラー**: `UPLOAD_TIMEOUT`、`X_REJECTED`（形式・サイズ）。
- **受入基準**:
  - AC1: 画像 4 枚の投稿が、順番どおりに表示される。
  - AC2: 動画 1 本の投稿が、処理完了後に送信される。
  - AC3: 画像と動画を混ぜると確認前に止められる。

### PST-08 投票

- **目的**: 選択肢 2〜4、期間 1 時間〜7 日の投票を付ける。
- **画面**: S-10 の [投票]: 選択肢欄、期間（日・時間・分）。
- **入力・検証**: 選択肢 1〜25 文字（推測: X の上限を P2 で確認）。メディアとは併用不可。X の予約（SCH-01）とは併用不可。
- **データ**: `posts.poll_json`。
- **受入基準**:
  - AC1: 3 択・1 日の投票が作られる。
  - AC2: 画像を付けた状態では投票ボタンが無効。

### PST-09 投稿ごとにテンプレから

- **目的**: 本文をテンプレから抽選する。
- **画面**: S-10 の「本文の出どころ: テンプレから抽選」: グループ（複数可）、方式（ランダム〔一巡するまで重複しない〕/ 登録順）、テンプレに付いた画像も使う。
- **流れ**: `TemplatePicker.pick(profile_id, group_ids, mode)`:
  1. 候補 = グループ内のテンプレ。
  2. 同文ガード: 他アカウントで `same_text_guard_h` 以内に投稿した本文（`posts.content_hash`）と同じテンプレを除く（テンプレ側は `templates.body_hash`）。SCH-11 のルールがあればその時間も除く。
  3. ランダム: `template_usage.cycle_no` が最小のものから一様に選び、選んだら `cycle_no+1`（偏りなし・一巡まで重複しない）。登録順: `sort_order` 順に次のもの。
  4. スピン記法があれば展開。
- **データ**: `templates`、`template_usage`、`posts.template_id`。
- **エラー**: 候補が無い → `NO_TEMPLATE_AVAILABLE`（予約なら `skipped` と通知）。
- **受入基準**:
  - AC1: 10 件のグループで 10 回抽選すると、全部が 1 回ずつ使われる。
  - AC2: 他アカウントで 24 時間以内に使った本文は選ばれない。

### PST-10 画像ライブラリからランダム添付

- **目的**: 画像ライブラリのグループから N 枚を自動で付ける。
- **画面**: S-10 の「ライブラリから N 枚」（グループ、枚数）。
- **流れ**: `MediaPicker.pick(profile_id, group_id, n)`: そのアカウントで使った回数が少ない順（`media_usage`）、同数ならランダム。2 枚以上は静止画だけ。動画/GIF だけのグループからは 1 つ。優先順位は「直接添付 > テンプレの画像 > 投票 > ライブラリ」（上位があればライブラリは付けない）。
- **データ**: `media`、`media_usage`。
- **受入基準**:
  - AC1: 同じアカウントで繰り返すと、使っていない画像から順に使われる。
  - AC2: 直接添付があるときはライブラリから付けない。

### PST-11 スレッド（続けて自分でリプ）

- **目的**: 投稿の後に、自分の投稿への返信を続けて出す（最大 10 件）。
- **画面**: S-10 の [＋続けて投稿]: 各項目に本文（スピン可）・画像・時間差（すぐ後 / N 分後 / N 時間後）。
- **流れ**: 親を投稿 → 成功したら `x_post_id` を返信先にして次を `run_at = 親の実際の投稿時刻 + 時間差` でジョブ化。前が失敗したら続きは `canceled`（理由「前の投稿が失敗」）。すべて「このアプリの予約」として扱う。
- **データ**: `posts.thread_root_id`、`thread_index`、`thread_delay_s`。
- **受入基準**:
  - AC1: 3 件のスレッドが、指定の時間差でつながって投稿される。
  - AC2: 2 件目が失敗すると 3 件目は投稿されない。

### PST-13 詳細設定（予約日時・予約方式）

- **目的**: 日時を入れれば予約にする。方式は X の予約 / このアプリの予約。
- **画面**: S-10 の日時と予約方式。X の予約では投票・リプ・スレッド・コミュニティを選べない（灰色）。
- **入力・検証**: 日時は未来（1 分以上先）。X の予約の可能な範囲（推測: 最大 18 か月先。P2 で確認）。表示・入力は JST、保存は UTC。
- **データ**: `schedules`。
- **受入基準**:
  - AC1: X の予約を選ぶと投票などが選べない。
  - AC2: 過去の日時は確認前に止められる。

### PST-14 入力内容の確認

- **目的**: 実行前に、展開後の内容を確かめる。
- **画面**: 確認ダイアログ: アカウント、種類、展開後の本文、メディアのサムネイル、投票、スレッド、日時と方式、同文ガードの警告。[戻る][実行]。実行後の結果は S-10 下の結果欄に 1 行ずつ（状態・リンク・失敗理由）。
- **受入基準**:
  - AC1: 確認画面の本文と実際の投稿の本文が一致する。
  - AC2: 失敗時、結果欄に理由が出る。

### PST-15 最後の投稿の記録

- **目的**: アカウントごとに、このアプリからの最終投稿を記録・表示する。
- **画面**: 詳細（PRF-14）と S-10 のアカウント欄、一覧のホバー。
- **データ**: `posts`（最新の `posted`）。
- **受入基準**:
  - AC1: 投稿後に、時刻と本文の先頭が表示される。

### PST-17 ポスト作成の「投稿テンプレ」呼出

- **目的**: 登録済みテンプレを本文に入れる。
- **画面**: S-10 の [テンプレ] → 検索付きの選択ダイアログ → 本文に挿入（置き換え / 末尾に追加）。
- **API**: `GET /api/v1/templates?q=&group_id=`。
- **受入基準**:
  - AC1: 選んだテンプレの本文（画像付きなら画像も）が入る。

### SCH-01 X の予約（X 純正予約）

- **目的**: X 側に予約を登録し、投稿は X のサーバーが行う（アプリが止まっていても出る）。
- **画面**: S-10 で予約方式「X の予約」。
- **流れ**: `x_native_schedule_create` ジョブ → `x.schedule_native`（投稿画面の予約機能を DOM で操作）→ 成功したら `schedules.x_state='pending'`。テンプレ・画像ライブラリからの抽選は確定時に済ませる。
- **入力・検証**: 投票・リプ・スレッド・コミュニティは不可（X 側の制約、XDeck の記載より）。
- **データ**: `posts(status='scheduled_x')`、`schedules(mode='x_native')`。
- **エラー**: `SELECTOR_NOT_FOUND`（予約 UI の変更）、`X_REJECTED`。
- **受入基準**:
  - AC1: 登録後、X の予約一覧（SCH-05）に同じ本文・時刻で出る。
  - AC2: アプリを終了していても、予約時刻に投稿される。

### SCH-02 このアプリの予約（ローカル予約）

- **目的**: このアプリが予約時刻に投稿する。投票・リプ・スレッド・コミュニティ・テンプレにも使える。
- **画面**: S-10 で予約方式「このアプリの予約」。
- **流れ**: `post_publish` ジョブ（`run_at`、`not_after = run_at + 6h`）。実行は 2.2。
- **データ**: `posts(status='scheduled_local')`、`schedules(mode='local')`、`jobs`。
- **受入基準**:
  - AC1: 予約時刻から 1 分以内に投稿が始まる（アプリ起動中・PC 起動中）。
  - AC2: アプリ停止中に時刻を過ぎ、6 時間以内に起動すると、起動後に投稿される。

### SCH-03 予約一覧 UI

- **目的**: 予約をアイコン・名前・@ID 付きで一覧し、失敗の理由を示す。
- **画面**: S-11。失敗行は「どのアカウントで何が起きたか」（エラーコードの日本語説明と対処: 例「要再ログイン → auth_token ログイン」へのリンク）。
- **API**: `GET /api/v1/schedules?mode=&status=&q=&page=`。
- **受入基準**:
  - AC1: 失敗した予約に、理由と対処のリンクが出る。

### SCH-04 X の予約の履歴・更新・まとめて取消

- **目的**: X 側の予約と照合して状態を更新し、まとめて取り消す。
- **画面**: S-11「X の予約」タブ: [X と照合]、選択して [取消]（ページをまたいで選択可）、[この一覧から消す]（X には触れない）。
- **流れ**: `x_native_sync` ジョブ → `x.list_native_schedules` → 本文の先頭と時刻で照合 → 一致=`pending`、X に無く時刻を過ぎた=`sent`（推測: 投稿済みかは自分の投稿一覧で確かめる）、X に無く時刻前=`missing`。取消は `x.cancel_native_schedule`。
- **データ**: `schedules.x_state`、`hidden`。
- **API**: `POST /api/v1/schedules/x-native/sync {profile_id}`、`POST /schedules/cancel {ids[]}`、`POST /schedules/hide {ids[]}`。
- **受入基準**:
  - AC1: X のアプリで消した予約が、照合後に `missing` になる。
  - AC2: 3 件選んで取消すと、X 側からも消える。
  - AC3: 「この一覧から消す」は X 側を変えない。

### SCH-05 X にある予約を直接確認

- **目的**: X のアプリなど別の場所で作った予約も含めて、X 側の予約を見る。
- **画面**: S-11「X にある予約を確認」: アカウントを選ぶ → 一覧（本文先頭・時刻・メディア数）→ [すべて取消]（確認 2 回、不可逆と明示）。
- **API**: `GET /api/v1/schedules/x-native/live?profile_id=` → `202 {job_id}` → 結果、`POST /schedules/x-native/cancel-all {profile_id, confirm:"DELETE"}`。
- **受入基準**:
  - AC1: X の公式アプリで作った予約も一覧に出る。
  - AC2: 「すべて取消」は 2 回目の確認で `DELETE` と入れないと実行されない。

### SCH-06 このアプリの予約の履歴と取消

- **目的**: このアプリの予約を検索し、1 件ずつ・同じ操作で作った分をまとめて取り消す。
- **画面**: S-11「このアプリの予約」: 検索（本文・@ID・名前）、行の [取消]、[同じ操作の分をまとめて取消]（`batch_id`）、スレッドの続きの表示。
- **流れ**: 取消 → `jobs.status='canceled'`、`posts.status='canceled'`。実行中は取り消せない（終わるのを待つ）。
- **API**: `POST /api/v1/schedules/cancel {ids[] | batch_id}`。
- **受入基準**:
  - AC1: スレッドの親を取り消すと、続きも取り消される。
  - AC2: 実行中の予約は取消できず、理由が出る。

### SCH-07 予約のスリープ抑止

- **目的**: 6 時間以内に予約があるとき、PC がアイドルでスリープしないようにする。
- **流れ**: スケジューラが 1 分ごとに「6 時間以内に `post_publish` があるか」を見て、あれば `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)`、無くなれば `ES_CONTINUOUS` に戻す（`xam/platform/windows/power.py`）。画面の消灯は妨げない。
- **画面**: 設定 › 予約「予約があるときはスリープしない」（既定 ON）、トレイのメニューに「スリープ抑止中」。
- **受入基準**:
  - AC1: 予約がある間は `powercfg /requests` に本アプリが出る。
  - AC2: 予約が無くなると出なくなる。

### SCH-08 定時ランダム投稿（ルール）

- **目的**: 決めた時刻に、テンプレなどから自動で投稿する。
- **画面**: S-13。ルール一覧（名前・アカウント・状態・次回）、[複製]（複製は停止状態で作られる）、[停止][削除]。
- **流れ**: `rule_planner` ジョブ（毎時）が、各ルールの次の予定を作る:
  1. 「このアプリの予約」なら約 24 時間先までの分の `posts`＋`post_publish` を作る。
  2. 「X の予約」なら `horizon_days` 日先まで `x_native_schedule_create` を作る。
  3. 本文は作成時ではなく **実行直前に抽選**（このアプリの予約）／**登録時に抽選**（X の予約）。
- **入力・検証**: 1 ルール = 1 アカウント（D-04 の読み替え。01 の `random_rules.profile_id`）。同じアカウントに複数ルールは可（時刻が重なったら `write_gap_per_account_s` で後ろへずらす）。
- **データ**: `random_rules`、`posts.rule_id`。
- **API**: `GET/POST /api/v1/random-rules`、`PATCH/DELETE /random-rules/{id}`、`POST /random-rules/{id}/duplicate`、`POST /random-rules/{id}/enable`、`/disable`。
- **受入基準**:
  - AC1: 毎日 08:30 ±10 分のルールで、3 日間、毎日その範囲内に 1 件投稿される。
  - AC2: 複製したルールは停止状態で作られる。
  - AC3: ルールを停止・削除すると、未来の予定（X の予約を含む）が取り消される。

### SCH-09 定時ランダム投稿: 投稿内容ソース

- **目的**: 本文の出どころを選ぶ。
- **画面**: S-13 の「内容」。
  - テンプレ（グループ指定、画像ライブラリから N 枚を足す）
  - **指定アカウントのメディア付き投稿**（最大 50 アカウント、期間指定、「画像をポスト」「動画をポスト」形式、From @元アカウント 表示、今日を含む期間なら 12 時間ごとに再収集）。**既定 OFF**。初回に著作権・X 規約の注意を表示し、同意が必要（Q-02）
- **流れ**: テンプレは PST-09 と同じ。指定アカウントは `rule_media_collect` ジョブ（読み取り用アカウントで `x.read_timeline`）→ `rule_media_cache` → 実行時に未使用のものから選び、メディアをダウンロードして添付し、本文に `From @元` を付ける。
- **データ**: `random_rules.source_json`、`rule_media_cache`。
- **受入基準**:
  - AC1: テンプレのグループ 2 つを指定すると、両方から選ばれる。
  - AC2: 指定アカウントのソースは、注意に同意するまで選べない。

### SCH-10 定時ランダム投稿: 時刻指定

- **目的**: 毎日同時刻 / 曜日別 / 毎時 N 枠で時刻を決める。
- **画面**: S-13 の「時刻」と「次の 7 日の予定」プレビュー。
- **流れ**: `timing_json`（01 の 3.6）→ `RulePlanner.next_times(rule, from, to)`。毎時 N 枠は、各時間を N 等分した枠の中でランダムな分、前の枠との差が最低 N 分。ゆらぎは各時刻に ±jitter 分の一様乱数。時刻は JST で解釈（設定のタイムゾーン）。
- **入力・検証**: 時刻は `HH:MM`。毎時の枠は 1〜6。最低間隔は `write_gap_per_account_s` 以上。
- **API**: `GET /api/v1/random-rules/{id}/preview?days=7`。
- **受入基準**:
  - AC1: 曜日別で土曜だけ 2 回の設定が、プレビューどおりに作られる。
  - AC2: 毎時 2 枠・最低 20 分で、同じ時間内の 2 件が 20 分以上離れる。

### SCH-11 定時ランダム投稿: 同じ文は N 時間空ける

- **目的**: 同じ本文を短い間隔で繰り返さない。
- **画面**: S-13「同じ文は N 時間空ける」（0=制限なし）。
- **流れ**: 抽選時に、そのアカウントで N 時間以内に投稿した本文（`posts.content_hash`）と同じものを除外。使える文が無い枠は `skipped`（通知「使える文がないため 08:30 の投稿を飛ばしました」）。**別アカウントとの同文ガード（24 時間）は、この設定が 0 でも常に効く**。
- **受入基準**:
  - AC1: テンプレ 2 件・N=24・1 日 3 回のとき、3 回目は飛ばされ通知が出る。

### SCH-12 定時ランダム投稿: 予約方式と投稿先

- **目的**: 予約方式（このアプリ / X）と投稿先（通常 / コミュニティ）を決める。
- **画面**: S-13。X の予約は「N 日先まで預ける」、投票は不可。コミュニティはこのアプリの予約だけ。
- **流れ**: ルールを停止・変更・削除したら、未来分は X の予約も取消（`x.cancel_native_schedule`）。
- **受入基準**:
  - AC1: X の予約・3 日先の設定で、3 日分の予約が X 側に入る。
  - AC2: ルールを削除すると、X 側の未来の予約も消える。

### SCH-13 投稿テンプレ管理

- **目的**: テンプレをグループで管理し、画像・動画を紐づける。
- **画面**: S-12。グループの作成・名前変更・並べ替え・削除（中身を「未分類へ移す」か「全部消す」を選ぶ）、テンプレのドラッグ移動、画像の紐づけ（アプリ内にコピー）。
- **入力・検証**: 本文 1〜文字数上限、同じグループ内の同文（`body_hash`）は不可。
- **データ**: `template_groups`、`templates`、`template_media`、`media(in_library=0)`。
- **API**: `GET/POST /api/v1/templates`、`PATCH/DELETE /templates/{id}`、`GET/POST /template-groups`、`PATCH /template-groups/{id}`、`DELETE /template-groups/{id}?contents=move|delete`、`POST /template-groups/reorder`。
- **受入基準**:
  - AC1: グループを消すとき「未分類へ」を選ぶと、テンプレが未分類に残る。
  - AC2: 画像付きテンプレの画像は、元ファイルを消しても使える（アプリ内コピー）。

### SCH-14 テンプレ一括登録

- **目的**: たくさんの文をまとめて登録する。
- **画面**: 一括登録ダイアログ: 貼り付け欄、区切り（空行で区切る / 1 行 1 件〔`\n` か `<br>` で改行〕）、「{A|B} を全組合せに展開」（上限 500 件/1 文）、登録先グループ、プレビュー（件数・重複数）。AI で作る（AI-03、P4）への入口。
- **流れ**: 分割 → 正規化 → 重複（`body_hash`）を飛ばす → 登録。
- **API**: `POST /api/v1/templates/bulk-create {text, split, expand_spin, group_id, dry_run}` → `{created, skipped_duplicates, items_preview[]}`。
- **受入基準**:
  - AC1: 空行区切りの 30 件が 30 件登録され、既存と同じ文は飛ばされる。
  - AC2: `{A|B}{C|D}` の展開で 4 件になる。

### SCH-15 テンプレ書き出し・読み込み

- **目的**: テンプレを .zip（画像込み）/.json で出し入れする。
- **画面**: S-12 の [書き出し]（選択分 / グループ / 全部、形式）、[読み込み]（既存を消さずに追加）。
- **形式**: `templates.json`（`{version:1, groups:[{name, templates:[{body, tags, media:["media/<sha256>.<ext>"]}]}]}`）＋ ZIP 内 `media/`。
- **API**: `GET /api/v1/templates/export?format=zip|json&ids=&group_id=`、`POST /templates/import`（multipart）→ `{created, skipped}`。
- **受入基準**:
  - AC1: 書き出した ZIP を別環境で読み込むと、画像付きで同じテンプレができる。
  - AC2: 読み込みで既存のテンプレは消えない。

### SCH-16 テンプレ一括選択操作

- **目的**: 複数テンプレをまとめて移動・削除・書き出し。
- **画面**: S-12 の選択バー。
- **API**: `POST /api/v1/templates/bulk {ids[], op:"move"|"delete"|"export", params}`。
- **受入基準**:
  - AC1: 20 件を選んで別グループへ移動できる。
  - AC2: 予約で使用中のテンプレを削除しても、確定済みの予約本文は変わらない（予約は確定時に本文を持つ）。

### SCH-17 画像ライブラリ

- **目的**: 画像・動画（png/jpg/webp/gif/mp4/mov）を取り込み、グループ分けする。
- **画面**: メディア画面: グループ一覧、サムネイルのグリッド、[ファイルを追加]（複数選択）、[フォルダごと追加]、ドラッグで移動、[削除]。
- **流れ**: 取り込み時に sha256 を計算してアプリ内に保存（重複はまとめる）、寸法・長さを読む（推測: Pillow と ffprobe 相当。動画の長さの取得方法は P2 で決める）。使用中（未実行の予約で参照）の削除は警告し、続けたら予約は実行時に失敗（XDeck と同じ挙動）。
- **データ**: `media_groups`、`media`、`post_media`。
- **API**: `GET /api/v1/media?group_id=`、`POST /media`（multipart か `{paths[]}`）、`POST /media/import-folder {dir, group_id, recursive}`、`PATCH /media/{id}`、`DELETE /media/{id}`、`GET/POST /media-groups`。
- **受入基準**:
  - AC1: フォルダ取り込みで 100 枚が取り込まれ、同じ画像は 1 つにまとまる。
  - AC2: 予約で使用中の画像を消そうとすると警告が出る。

### SCH-20 予約の失敗リトライ / 遅延ルール

- **目的**: アプリ停止中に過ぎた予約を、6 時間以内なら起動後に実行し、過ぎたら失敗にする。
- **流れ**: 04 の 6 節（取りこぼし）。リトライは 02 の 8 節の表に従い、`not_after` を超えない範囲で。
- **受入基準**:
  - AC1: 予約時刻の 5 時間後に起動すると投稿される。
  - AC2: 7 時間後に起動すると `expired` になり通知が出る。

### ACT-05 ジョブの共通パラメータ

- **目的**: 時間のかかる処理（情報の一括取得・予約の実行・検索・判定）に、共通の上限・待ち・並列の設定を持たせる。XDeck の「一括系の共通パラメータ」を、P6 を除いたジョブ全般に読み替えたもの。
- **画面**: ジョブを始めるダイアログの「詳細」欄（1 アカウントあたりの件数上限、1 件ごとの待ち、アカウント間隔〔ランダム/範囲/固定〕、並列数、終了後にブラウザを閉じる）。既定値は 02 の 6 節。
- **流れ**: ジョブの `payload_json.params` に保存し、ワーカーと `Pacer` が使う。表示の同時起動上限には縛られない（裏起動）。
- **受入基準**:
  - AC1: 並列 1・待ち 5〜10 秒にすると、そのとおりに動く（ログの時刻で確認）。
  - AC2: 終了後にブラウザが自動で閉じる（借用したブラウザは閉じない）。

### ACT-06 進み具合パネル

- **目的**: ジョブのまとまり（`batch_id`）の進み具合と 1 件ごとのログを見て、中止できる。
- **画面**: 右下に折りたためるパネル: まとまりごとに「12/50 成功 10・失敗 2」、展開すると 1 件ごとのログ（時刻・アカウント・結果・理由）、[中止]。アカウントが要再ログインなどになったら、そのアカウントの残りは自動で中断。
- **API**: `GET /api/v1/jobs/batches/{batch_id}`、`POST /jobs/batches/{batch_id}/cancel`、SSE `GET /events`（`job.progress`）。
- **受入基準**:
  - AC1: 進み具合が 1 秒以内に更新される。
  - AC2: [中止] で未着手のジョブが `canceled` になり、実行中は今の 1 件を終えて止まる。

### SEC-10 同じアカウントで複数ジョブを同時に動かさない・待ち時間の既定を推奨

- **目的**: X のレート制限と凍結リスクを下げる。
- **画面**: ペースの設定で既定より短い値にすると、黄色の注意「X の制限にかかりやすくなります」。ジョブ開始時に同じアカウントが動いていれば「待機中（@alpha は別の処理中）」。
- **流れ**: `profile_locks`（04 の 5 節）と `Pacer`。
- **受入基準**:
  - AC1: 同じアカウントのジョブを 2 つ入れると、2 つ目は 1 つ目の終了後に始まる。
  - AC2: 既定より短い待ちを入れると注意が出る。


---

<!-- 03-features-P3.md -->

# 03-P3 検索・監視・分析・アカウント操作（読み取り中心）

作成日: 2026-11-29（JST）／ 対象機能 28 件 ／ WBS: 7.x（検索）, 8.x（監視）, 9.x（分析）, 4.4.4, 4.4.9, 4.4.10, 19.6

**前提**: P3 はほぼ読み取りで、02 の 4.1の「内部リクエスト（読み取り）」を主に使う。書き込み（反応・リプ・鍵・言語）は DOM で、1 件ずつ。**検索結果への一括反応・一括リプ（SRC-05/06）、URL 一括反応（ACT-07 等）は P6 なので作らない**。SRC-07 の反応・リプは「選んだ 1 件に、選んだ 1 アカウントで」に限る。

読み取りに使う「読み取り用アカウント」は、利用者が選んだログイン済みのアカウント（設定 › 分析・検査の既定、画面ごとに変更可）。読み取りにも `max_reads_per_account_hour` が効く。

## 1. 画面

### S-20 ポスト検索

```
┌ ポスト検索 ───────────────────────────────────────────────────────────────────┐
│ 条件 ▸ 新作 lang:ja (話題) ⟳30分 🔔 │ 種類 (●キーワード ○アカウントの投稿 ○ホーム ○リスト) │
│      ▸ @rival の投稿     ⟳停止     │ 語 [新作 lang:ja          ] (●話題 ○最新)  ページ [3]  │
│      ▸ リスト 1234…      ⟳1時間    │ 読み取り [@reader ▼]                                  │
│ [＋条件] [まとめて編集]             │ 絞り込み インプ≥[1000] 伸び≥[200]/時 いいね≥[ ] [24]時間以内 │
│                                    │   ☑リプ除外 ☑RT除外 ☐画像動画のみ ☑日本語のみ           │
│                                    │ 並び [伸び ▼]  自動 [30 分 ▼] ☑新着を通知  [▶ 検索]      │
│                                    ├────────────────────────────────────────────────────────┤
│                                    │ ☐│@user  │本文…                 │インプ │伸び/時│♥ │時刻 │ ⋯ │
│                                    │ ☐│@abc   │新作出ました…         │12,300 │1,020 │310│2時間│[⋯]│
│                                    │ 行の ⋯: Xで開く / URLコピー / いいね… / リプ… / 一覧から消す │
└────────────────────────────────────┴────────────────────────────────────────────────────────┘
```

### S-21 シャドウバン判定

```
┌ シャドウバン判定 ─────────────────────────────────────────────────┐
│ 対象 [@alpha ▼ / 手入力 @_____]  検査用 [@reader ▼]  [判定する]    │
├──────────────────────────────────────────────────────────────────┤
│ 総合: 注意（スコア 70/100）     検査用 @reader ・ 11/29 14:02 JST  │
│  サーチバン        問題なし   from:alpha で 20 件見つかった          │
│  検索デブースト    注意       「最新」に無く「話題」にある          │
│  メディア制限      問題なし                                        │
│  センシティブ      判定不能   対象のメディア付き投稿がない          │
│ 改善のヒント: …（固定文。推測を含む旨を表示）  対象ポスト: 🔗🔗     │
│ 通信内訳 ▸（どの検索で何件、HTTP 状態）                            │
└──────────────────────────────────────────────────────────────────┘
```

### S-22 分析

```
┌ 分析 ────────────────────────────────────────────────────────────────┐
│ アカウント [全部 ▼] 期間 [7日 ▼]  [今すぐ取得]   最終更新 14:00 JST     │
│ [概要][伸び 48h][反応の推移][時間帯][フォロワー][シャドウバン][話題落ち][インプ通知] │
│ ┌概要────────────────────────────────────────────────────────────┐     │
│ │ 表示 123,400 (+12%)  いいね 3,210  RT 410  フォロワー +52         │     │
│ │ アカウント別: @alpha ████████ 80k  @beta ███ 30k …                │     │
│ │ 上位の投稿: 1) 新作… 40k  2) …                                     │     │
│ └──────────────────────────────────────────────────────────────────┘     │
└──────────────────────────────────────────────────────────────────────┘
```

グラフは Flet の `LineChart`/`BarChart` を使う（推測: flet 1.1.4 のグラフ部品の有無と性能は P3 冒頭で確認。足りなければ matplotlib で画像を作って表示）。

## 2. 主な流れ

### 2.1 検索の実行

```mermaid
sequenceDiagram
  participant UI as S-20
  participant SS as SearchService
  participant Q as JobQueue
  participant W as Worker
  participant R as runner(@reader)
  UI->>SS: run(search_id)
  SS->>Q: search_run（profile=reader）
  Q->>W: 取り出し（reader のロック）
  W->>R: 裏起動 or 借用
  loop ページ数
    W->>R: x.search(q, tab, cursor)
    R-->>W: posts[], next_cursor
    W->>W: 絞り込み・重複除去・保存
  end
  W-->>SS: 新着 N 件
  SS-->>UI: SSE search.updated、通知（新着があり通知 ON のとき）
```

### 2.2 シャドウバン判定

```mermaid
sequenceDiagram
  participant S as ShadowbanService
  participant R as runner(検査用)
  S->>R: x.read_profile(target)（存在・鍵・投稿数）
  S->>R: x.search("from:target", 最新)
  S->>R: x.search(対象の最近の投稿の一節を "…", 最新)
  S->>R: x.search(同じ一節, 話題)
  S->>R: x.read_my_posts / メディア付き投稿の状態（センシティブ表示）
  S->>S: 判定表（MON-01）で総合判定とスコア
```

## 3. 機能

### SRC-01 ポスト収集

- **目的**: キーワード（X の検索演算子可、話題/最新）、アカウントの投稿（@、最大 50）、ホーム（おすすめ/フォロー中）、リスト（URL か ID）から投稿を集める。
- **画面**: S-20 の右上。
- **流れ**: 2.1。キーワード=`x.search`、アカウント=`x.read_timeline(kind="user", handles)`、ホーム=`x.read_timeline(kind="home_for_you"|"home_following")`、リスト=`x.read_timeline(kind="list", id)`。1 ページ約 20 件（推測: X の返す件数は変わる）。
- **入力・検証**: 語は 1〜500 文字。@ は最大 50。ページは 1〜10。読み取りアカウントはログイン済み（`health_state='ok'`）。
- **データ**: `searches`、`search_results`、`x_posts_seen`。
- **API**: `GET/POST /api/v1/searches`、`PATCH/DELETE /searches/{id}`、`POST /searches/{id}/run` → `202 {job_id}`、`GET /searches/{id}/results?sort=&page=`。
- **エラー**: `SELECTOR_NOT_FOUND`/内部リクエストの失敗 → 02 の 4.2 の DOM 読み取りにフォールバック。両方ダメなら `READ_FAILED`。
- **受入基準**:
  - AC1: キーワード・3 ページで、最大約 60 件が一覧に出る。
  - AC2: 存在しない @ は「見つからない」と表示され、他の @ は集まる。
  - AC3: ホームとリストで集められる。

### SRC-02 絞り込み

- **目的**: インプ・伸び速度（1 時間あたりインプ）・いいね・N 時間以内・リプ除外・RT 除外・画像動画のみ・日本語のみで絞る。
- **流れ**: 収集時に全件保存し、表示時に絞る（条件を変えても取り直さない）。伸び速度 = インプ ÷ 投稿からの経過時間（時、最小 0.25）。日本語のみ = 投稿の `lang == "ja"`（内部データ）か、無ければ本文のかな・漢字の比率 ≥ 30%（推測: 閾値は調整）。
- **受入基準**:
  - AC1: インプ ≥ 1000 にすると、1000 未満が消える。
  - AC2: リプ除外で返信が消える。

### SRC-03 並び順

- **目的**: 見つけた順 / インプ / 伸び / いいね / 新しい順。
- **API**: `GET /api/v1/searches/{id}/results?sort=found|impressions|velocity|likes|newest`。
- **受入基準**:
  - AC1: 伸び順で、1 時間あたりインプが大きい順に並ぶ。

### SRC-04 自動検索と新着通知

- **目的**: N 分〜N 時間おきに検索し、新着を通知する。
- **画面**: S-20 の「自動」（しない / 15 分 / 30 分 / 1 時間 / 3 時間 / 6 時間）、「新着を通知」。左の条件一覧に ⟳ と間隔。
- **流れ**: `recurring`（type=`search_run`、`ref_id`=検索 ID、`interval_s`）。新着 = `x_posts_seen` に無かった投稿。初回は通知しない（基準作り）。ホーム条件は自動にできない（XDeck と同じ。ホームは毎回中身が変わるため）。
- **データ**: `searches.auto_interval_min`、`notify_new`、`recurring`。
- **受入基準**:
  - AC1: 30 分おきに自動で実行される（ジョブの履歴で確認）。
  - AC2: 新着があったときだけ通知が出る。
  - AC3: ホーム条件では自動の選択肢が無効。

### SRC-07 一覧からの個別操作

- **目的**: 選んだ 1 件を X で開く / URL コピー / いいね・RT・ブックマーク / リプ / 一覧から消す。
- **画面**: 行の ⋯ メニュー。いいね等とリプは「どのアカウントで」を 1 つ選ぶダイアログ。リプは本文入力（テンプレ・AI カード可）。
- **流れ**: `x_react` / `x_reply` ジョブ（1 件・1 アカウント）。リプは待ち行列で 1 件ずつ、画面を閉じても続く。**複数の行を選んで一度に反応・リプする操作は置かない**（P6）。
- **データ**: `search_results.hidden`。どのアカウントで何をしたかは `jobs`（`payload_json` に `search_result_id`）で追う。
- **API**: `POST /api/v1/search-results/{id}/act {profile_id, action:"like"|"repost"|"bookmark"|"reply", body?}` → `202 {job_id}`、`POST /search-results/{id}/hide`。
- **受入基準**:
  - AC1: 選んだアカウントで、その 1 件にいいねされる。
  - AC2: 複数選択時に、反応・リプのメニューが出ない。
  - AC3: 一覧から消した投稿は、次の検索でも表示されない。

### SRC-08 検索条件のまとめて操作

- **目的**: 複数の条件をまとめて編集し、自動を止める・再開する。
- **画面**: [まとめて編集]: 対象の条件を選び、変更項目（読み取りアカウント、語の置換「A→B」、絞り込み、自動の間隔）にチェックを入れて値を入れる。[自動を全部止める] [再開]。XDeck の「リプパターン」は P6（自動リプ）なので無い。
- **API**: `POST /api/v1/searches/bulk {ids[], set:{...}, replace?:{from,to}, auto?: "pause"|"resume"}`。
- **受入基準**:
  - AC1: 3 条件の読み取りアカウントを一度に変えられる。
  - AC2: 「全部止める」で自動の検索が止まり、再開で戻る。

### MON-01 シャドウバン判定（4 種）

- **目的**: サーチバン・検索デブースト・メディア制限・センシティブを調べ、総合判定（問題なし / 注意 / 制限の疑い / 判定不能）を出す。
- **流れ**: 2.2。判定表（推測: X は判定基準を公開していないので、これは公開情報から作る目安。結果画面にもそう書く）:

| 項目 | 方法 | 「問題」の条件 |
|---|---|---|
| サーチバン | `from:handle` を「最新」で検索 | 投稿があるのに 0 件 |
| 検索デブースト | 最近の投稿の一節を `"…"` で「最新」と「話題」で検索 | 「最新」に無く「話題」にある →「最新のみ非表示」、両方に無い → 問題 |
| メディア制限 | `from:handle filter:media` | メディア付き投稿があるのに 0 件 |
| センシティブ | 検査用アカウントで対象のメディア付き投稿を見る | 「センシティブな内容」の表示が出る |

  総合: 全部問題なし → 問題なし、1 つ注意 → 注意、問題 1 つ以上 → 制限の疑い、半分以上が判定不能 → 判定不能。スコア = 100 − 問題×30 − 注意×15（0 未満は 0）。
- **データ**: `shadowban_checks`（`search_ban`/`search_deboost`/`media_restricted`/`sensitive`、`overall`、`score`、`checker_profile_id`、`evidence_json`、`hints_json`）。
- **API**: `POST /api/v1/monitor/shadowban {target_handle | profile_id, checker_profile_id?}` → `202 {job_id}`、`GET /monitor/shadowban/{id}`。
- **受入基準**:
  - AC1: 問題の無いアカウントで 4 項目が「問題なし」、総合が「問題なし」になる。
  - AC2: 投稿が 0 件のアカウントは、サーチバンが「判定不能」になる。
  - AC3: 結果に検査用アカウントと時刻（JST）が出る。

### MON-02 判定の実行方式

- **目的**: 対象とは別のログイン済み検査用アカウントで、画面を出さずに調べる。
- **流れ**: 検査用アカウントを裏起動（ヘッドレス）→ 内部リクエストで検索（02 の 4.1。読み取りなので D-10 の範囲内）→ 閉じる。対象と検査用が同じなら拒否（`SAME_ACCOUNT`）。
- **入力・検証**: 検査用は `health_state='ok'`。
- **受入基準**:
  - AC1: 判定中にブラウザのウィンドウが出ない。
  - AC2: 対象と同じアカウントを検査用にできない。

### MON-03 判定の入口

- **目的**: 行のボタン・アカウント操作・コンパニオンバー（UI-05）・左下メニュー・分析画面から判定を始める。
- **画面**: 各入口から S-21 を対象入りで開く。一括（左下メニュー・分析）は MON-07 へ。
- **受入基準**:
  - AC1: 一覧の行のボタンから、そのアカウントの判定が始まる。

### MON-04 未登録アカウントの判定

- **目的**: このアプリに無い @ も判定する。
- **画面**: S-21 の「手入力」。
- **入力・検証**: `^[A-Za-z0-9_]{1,15}$`（推測: X のハンドルの規則）。
- **受入基準**:
  - AC1: 未登録の @ を入れると判定され、履歴に残る（`profile_id` は空）。

### MON-05 判定の根拠・スコア・改善ヒント・対象ポスト

- **目的**: 項目ごとの結果、通信の内訳、スコア、改善のヒント、使った投稿を見せる。
- **画面**: S-21 の下半分。改善のヒントは項目ごとの固定文（例: 検索デブースト → 「短時間の大量投稿・同じ文の繰り返しを控える」）で、「X の公式見解ではない」と明記。
- **データ**: `shadowban_checks.evidence_json`（検索語、件数、HTTP 状態、使った投稿 ID）。
- **受入基準**:
  - AC1: 通信内訳に、どの検索で何件見つかったかが出る。
  - AC2: 対象ポストのリンクから X の投稿が開く。

### MON-06 判定の自動実行

- **目的**: 決めた日数ごとに全アカウントを判定する。
- **画面**: 設定 › 分析・検査「シャドウバン自動判定: しない / 1 / 3 / 7 日ごと」、検査用アカウント。
- **流れ**: `recurring`（type=`shadowban_batch`）。アカウントごとに 1 ジョブ、`read_gap` と検査用アカウントの読み取り上限を守る。前回から結果が悪くなったら通知（ADM-06 の Discord にも）。
- **受入基準**:
  - AC1: 1 日ごとにすると、毎日 1 回全アカウントが判定される。
  - AC2: 「問題なし」→「制限の疑い」で通知が出る。

### MON-07 シャドウバン一覧

- **目的**: 全アカウントの最新の判定と履歴を見て、未判定分をまとめて判定する。
- **画面**: 分析 › シャドウバン: 表（アカウント・総合・スコア・各項目・判定日時）、行を開くと履歴、[未判定をまとめて判定]。
- **API**: `GET /api/v1/monitor/shadowban?latest=1`、`GET /monitor/shadowban?profile_id=`、`POST /monitor/shadowban/batch {profile_ids[] | "unchecked"}`。
- **受入基準**:
  - AC1: 判定していないアカウントだけを、まとめて判定できる。

### MON-08 話題落ちチェック

- **目的**: 投稿が検索の「話題」に載っているかを調べる。
- **画面**: 分析 › 話題落ち: 投稿 URL（複数行）、検索語（空なら本文のハッシュタグ → 無ければ先頭の語）、検索用アカウント、読む件数（既定 40）。結果: 話題に掲載（N 位）/ 最新のみ / 話題落ち / 判定不能。
- **流れ**: 投稿を `x.read_post` で読む → 語を決める → 「話題」で N 件まで検索して ID を探す → 無ければ「最新」でも探す。
- **データ**: `trend_checks`。
- **API**: `POST /api/v1/monitor/trend-check {urls[], query?, checker_profile_id, depth}` → `202 {job_id}`、`GET /monitor/trend-checks`。
- **受入基準**:
  - AC1: 話題に載っている投稿で「話題に掲載（N 位）」が出る。
  - AC2: 語が空のとき、ハッシュタグが語に使われる。
  - AC3: 消えた投稿は「判定不能」になる。

### MON-09 インプ達成通知

- **目的**: 投稿が目標の表示数に届いたら知らせる。
- **画面**: 分析 › インプ通知: 投稿 URL、目標（1,000 / 5,000 / 1 万 / 5 万 / 10 万 / 100 万 / 手入力）、[今すぐ確認]、一覧（今の表示数・達成日時）。
- **流れ**: `recurring`（10 分ごと、`imp_alert_check`）→ 内部リクエストで表示数 → 達成ならアプリ内・Windows 通知・Discord。登録時に達成済みならすぐ達成。達成したら監視をやめる。
- **データ**: `imp_alerts`。
- **API**: `GET/POST /api/v1/monitor/imp-alerts`、`DELETE /monitor/imp-alerts/{id}`、`POST /monitor/imp-alerts/{id}/check-now`。
- **受入基準**:
  - AC1: 目標に届いた後、10 分以内に通知が出る。
  - AC2: 登録時にすでに届いていれば、すぐ達成になる。

### MON-10 アカウント状態の自動検知

- **目的**: 凍結・ロック・鍵・要再ログインを自動で見つける。
- **流れ**: どの操作でも `Detector`（02 の 7 節）が状態を見て `x_accounts.health_state` を更新し、`health_events` に記録、変化を通知。加えて `recurring`（設定の間隔、既定 6 時間）で `x.health_probe` を全アカウントに（裏起動、`read_gap` あり）。
- **画面**: 一覧の状態の印（P1）、通知、分析 › 概要の「要対応」。
- **受入基準**:
  - AC1: ログアウトしたアカウントが、次の操作か定期確認で「要再ログイン」になる。
  - AC2: 状態が変わると通知が 1 回だけ出る（同じ状態が続いても繰り返さない）。

### MON-11 プロキシ死活監視

- **目的**: プロキシを定期的に調べ、落ちたら知らせる。
- **画面**: 設定 › プロキシ「自動検査: 15 / 30 / 60 分 / しない」。
- **流れ**: `recurring`（`proxy_check_batch`）→ ベースの `ProxyService` の確認（P1 の PRX-05 と同じ）→ `proxy_checks`。生→死で通知（Discord にも）、死→生で回復通知。
- **API**: `GET /api/v1/monitor/proxy-health`。
- **受入基準**:
  - AC1: 止めたプロキシが、間隔内に「死」になり通知が出る。
  - AC2: 戻すと回復通知が出る。

### ANA-01 投稿成果の記録

- **目的**: 表示・いいね・RT などを、投稿直後 → 15 分 → 1 時間 → 6 時間 → 24 時間 → 72 時間で記録する。
- **流れ**: このアプリの投稿が成功したら `metric_snapshot` ジョブを各節目に入れる（`run_at`、猶予は節目の間隔の半分）。内部リクエスト（`tweet_detail`）で数値を取り、`metric_snapshots` に保存。この節目は個人用には固定（XDeck の ANA-08 の設定は P5）。
- **データ**: `metric_snapshots(profile_id, x_post_id, milestone, impressions, likes, reposts, replies, bookmarks, quotes, captured_at)`。
- **受入基準**:
  - AC1: 投稿から 72 時間後までに 6 回の記録がある。
  - AC2: アプリが止まっていて節目を逃した分は、猶予内なら起動後に記録、過ぎたら飛ばす。

### ANA-02 伸び（直近 48 時間）

- **目的**: 直近 48 時間の投稿の伸びを見る（推測: XDeck は画面名だけ公開。内容はこの設計で決めたもの）。
- **画面**: 48 時間以内の投稿を、最新の表示数と「伸び速度」（直近 2 回の記録の差 ÷ 時間）で並べ、各行に節目ごとの小さな折れ線。
- **API**: `GET /api/v1/analytics/growth48h?profile_ids=` → `[{x_post_id, profile_id, body_head, posted_at, latest:{…}, velocity, series:[…]}]`。
- **受入基準**:
  - AC1: 48 時間より前の投稿は出ない。
  - AC2: 伸び速度の順に並べ替えられる。

### ANA-03 反応の推移

- **目的**: いいね・RT・リプなどの日ごとの推移を見る（推測: 内容はこの設計で決めたもの）。
- **画面**: 期間内の日ごと合計の折れ線（項目の表示/非表示）。
- **API**: `GET /api/v1/analytics/reactions?profile_ids=&from=&to=&bucket=day`。
- **受入基準**:
  - AC1: 期間を変えるとグラフが変わる。

### ANA-04 時間帯別

- **目的**: 投稿した時刻（JST）ごとの平均成果を見る（推測: 集計方法はこの設計で決めたもの）。
- **画面**: 曜日×時刻の表（色の濃さ = 24 時間時点の表示数の平均）。
- **API**: `GET /api/v1/analytics/hourly?profile_ids=&from=&to=&metric=impressions_24h`。
- **受入基準**:
  - AC1: 時刻は JST で集計される。

### ANA-05 フォロワー推移

- **目的**: フォロワー・フォロー・投稿数の推移を見る。
- **流れ**: `x.read_profile`（X 情報更新 ACT-09、定期確認）の結果を `follower_snapshots` に保存（同じ日は最後の 1 件を残す）。
- **API**: `GET /api/v1/analytics/followers?profile_ids=&from=&to=`。
- **受入基準**:
  - AC1: 1 日 1 点以上の推移が表示される。

### ANA-06 複数アカウント横断表示

- **目的**: 複数アカウントをまとめて見る。
- **画面**: S-22 の「アカウント」で全部 / グループ / 複数選択。概要にアカウント別の棒。
- **API**: `GET /api/v1/analytics/overview?profile_ids=&group_id=&from=&to=`。
- **受入基準**:
  - AC1: グループを選ぶと、そのグループの合計とアカウント別が出る。

### ANA-07 今すぐ取得

- **目的**: アカウントの直近の投稿を今すぐ取り直す。
- **画面**: S-22 の [今すぐ取得]（選択中のアカウント）。
- **流れ**: アカウントごとに `analytics_refresh` ジョブ → `x.read_my_posts(limit=40)` → 数値を `metric_snapshots`（`milestone='manual'`）に保存。このアプリ以外から投稿したものも入る（`x_posts_seen` で管理）。XDeck は「起動中のアカウント」だが、個人用では裏起動も可とする。
- **API**: `POST /api/v1/analytics/refresh {profile_ids[]}` → `202 {batch_id}`。
- **受入基準**:
  - AC1: 取得後、X のアプリから出した投稿も一覧に出る。

### ACT-04 鍵の付け外し

- **目的**: アカウントを非公開（鍵）にする・外す。
- **画面**: アカウント操作メニュー、コンパニオンバー。複数選択して実行可（各アカウントの自分の設定なので P6 ではない。1 件ずつ順に実行）。
- **流れ**: `x_set_protected` ジョブ → `x.set_protected(on)`: 設定 › プライバシー › オーディエンスの画面を DOM で操作（裏方式なら裏起動）。表示言語が日本語/英語以外だと文字での特定が効かないので、台帳は `data-testid` を先に使う（02 の 5 節）。
- **API**: `POST /api/v1/x/profiles/{id}/protected {on: bool, method}`。
- **エラー**: パスワードの再入力を求められたら `NEEDS_USER`（自動で入れない。表示起動に切り替えて利用者に任せる）。
- **受入基準**:
  - AC1: 鍵をかけると、X 情報更新で `x_accounts.is_protected=1` になる。
  - AC2: パスワードを求められたら止まり、利用者に知らせる。

### ACT-09 X 情報更新

- **目的**: フォロワー数・凍結・鍵の状態などを取り直す。
- **画面**: 行の操作、アカウント操作、コンパニオンバー、[全部更新]。
- **流れ**: `x_info_refresh` ジョブ → `x.read_profile(self)` と `x.health_probe` → `x_accounts`（名前・アイコン・フォロワー・`is_protected` 等）、`follower_snapshots`、状態。
- **API**: P1 の PRF-17/20 と同じ `POST /api/v1/x/profiles/{id}/refresh-info`、`POST /x/profiles/refresh-info {scope:"ids"|"all", ids?, method, parallel}`（別の入口を作らない）。
- **受入基準**:
  - AC1: X 側で名前を変えた後、更新すると一覧の名前が変わる。
  - AC2: 凍結されたアカウントは「凍結」になる。

### UI-14 X の表示言語を日本語に

- **目的**: X の表示言語を日本語にする（他の自動操作が安定するため）。
- **流れ**: `x_set_language` ジョブ → `x.set_language("ja")`（設定 › アクセシビリティ、表示、言語 › 表示言語、DOM）。
- **API**: `POST /api/v1/x/profiles/{id}/language {lang:"ja"}`。
- **エラー**: パスワード再入力 → `NEEDS_USER`。
- **受入基準**:
  - AC1: 英語表示のアカウントが、実行後に日本語表示になる。

### ADM-06 Discord 通知

- **目的**: 落ちたプロキシ・凍結などの状態変化・インプ達成・新着検索・予約の失敗を Discord に送る。
- **画面**: 設定 › Discord: Webhook URL（暗号化して保存）、送る種類のチェック、[テスト送信]、ダイジェスト（毎日 HH:MM に前日のまとめ、既定 OFF）。XDeck の「バズ通知」は条件が公開されていないので作らない（推測不可。必要なら SRC-04 の新着通知で代わりにする）。
- **流れ**: `Notifier` が通知を作るとき、Discord が ON で種類が対象なら `discord_send` ジョブ（429 は `Retry-After` に従う、最大 3 回）。本文にトークン・Cookie・パスワードを入れない（SEC-05 の伏せ字を通す）。
- **入力・検証**: URL は `https://discord.com/api/webhooks/` か `https://discordapp.com/api/webhooks/` で始まる。
- **データ**: `secrets(kind='discord_webhook')`、`settings.discord.*`。
- **API**: `PUT /api/v1/settings/discord {webhook_url?, kinds[], digest_at?}`、`POST /notifications/discord/test`。
- **受入基準**:
  - AC1: テスト送信が Discord に届く。
  - AC2: プロキシが落ちると Discord に届く。
  - AC3: Webhook URL がログや設定の書き出しに平文で出ない。


---

<!-- 03-features-P4.md -->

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


---

<!-- 04-scheduler-jobs.md -->

# 04 スケジューラとジョブ

作成日: 2026-11-29（JST）／ 関係: SCH-02, SCH-07, SCH-20, PLT-12, ACT-05, ACT-06, SEC-10, SRC-04, MON-06/09/10/11, ANA-01

## 1. 方針

- 予約・定期処理・時間のかかる処理は、すべて **`jobs` テーブルの 1 行**として持つ。メモリだけの予定は持たない（アプリが落ちても消えない）。
- ジョブの実行は 1 つのメインプロセスの中の asyncio ループ（00 の 4.1 の「ジョブスレッド」）。外部のジョブ基盤（Celery、Windows タスクスケジューラ）は使わない。個人用で 1 台なので十分で、DB 1 つで完結する。
- **アプリが動いていないときは、このアプリの予約は動かない。** 確実に出したいものは X の予約（SCH-01）を使う、と画面で案内する。
- 時刻はすべて UTC の ISO 8601 で保存し、表示と入力だけ JST（`settings` のタイムゾーン、既定 `Asia/Tokyo`）。

## 2. 構成

```mermaid
flowchart LR
  subgraph JobThread[ジョブスレッド（asyncio）]
    T[Ticker 1秒] --> SCH[Scheduler]
    REC[RecurringPlanner 30秒] --> DB[(jobs)]
    SCH -->|期限到来・取り出し| POOL[WorkerPool max_workers]
    POOL --> H[JobHandler 種別ごと]
    H --> XC[XClient → runner]
    WD[Watchdog 30秒] --> DB
    PW[PowerKeeper 60秒] --> WIN[SetThreadExecutionState]
  end
  UI[Flet UI] -->|enqueue / cancel| DB
  API[FastAPI] -->|enqueue / cancel| DB
  H -->|進み具合| BUS[EventBus → SSE /events・UI]
```

```python
# xam/jobs/core.py（形だけ）
class JobSpec(TypedDict, total=False):
    type: str; profile_id: int | None; payload: dict
    run_at: datetime; not_after: datetime | None
    priority: int; max_attempts: int; batch_id: str | None
    parent_job_id: int | None; dedupe_key: str | None

class JobQueue:
    def enqueue(self, spec: JobSpec) -> int: ...                    # dedupe_key が同じ pending があれば既存 id を返す
    def enqueue_many(self, specs: list[JobSpec]) -> list[int]: ...   # 1 トランザクション
    def cancel(self, job_id: int, reason: str = "user") -> bool: ...  # pending/paused だけ。running は cancel_requested を立てる
    def cancel_batch(self, batch_id: str) -> int: ...
    def claim_due(self, now: datetime, limit: int) -> list[Job]: ... # 5 節の条件で取り出して running にする

class JobHandler(Protocol):
    type: str
    needs_profile: bool
    launch: Literal["background", "visible", "borrow_or_background", "none"]
    async def run(self, job: Job, ctx: JobContext) -> dict: ...      # 例外は JobError(code, detail, retry_after_s=None)

class JobContext(Protocol):
    x: XClient; pacer: Pacer; db: Db; bus: EventBus
    def progress(self, done: int, total: int, note: str = "") -> None: ...
    def cancelled(self) -> bool: ...                                 # 中止の要求を見る（長いループの中で呼ぶ）
```

## 3. ジョブ種別

| type | 何をする | プロファイル | 起動 | 優先 | 試行 | 猶予（not_after） | 主な機能 |
|---|---|---|---|---|---|---|---|
| `post_publish` | 1 投稿を出す（スレッドの続きも 1 件ずつ） | 要 | posts.method（browser=表示/借用、background=裏/借用） | 10 | 2（押す前の失敗だけ） | run_at + `jobs.grace_hours`（6h） | PST-*, SCH-02, SCH-08 |
| `post_reconcile` | `UNCONFIRMED` の投稿を自分の最新投稿と照合 | 要 | 裏/借用 | 15 | 3（5, 15, 60 分後） | なし | 02 の 8 節 |
| `x_native_schedule_create` | X の予約を登録 | 要 | 裏/借用 | 20 | 1 | なし（すぐ実行） | SCH-01, SCH-12 |
| `x_native_sync` | X の予約一覧と照合 | 要 | 裏/借用 | 40 | 1 | なし | SCH-04 |
| `x_native_list` | X の予約をその場で一覧 | 要 | 裏/借用 | 20 | 1 | なし | SCH-05 |
| `x_native_cancel` | X の予約を取消（1 件 / 全部） | 要 | 裏/借用 | 20 | 1 | なし | SCH-04/05/12 |
| `rule_planner` | 定時ランダムの予定を作る | 不要 | なし | 30 | 1 | なし | SCH-08〜12 |
| `rule_media_collect` | 指定アカウントのメディア付き投稿を集める（SCH-09、既定 OFF） | 要（読み取り用） | 裏/借用 | 60 | 1 | なし | SCH-09 |
| `search_run` | 検索を 1 回 | 要（読み取り用） | 裏/借用 | 50 | 1 | なし | SRC-01〜04 |
| `x_react` / `x_reply` | 1 件に反応 / 返信（1 件・1 アカウント） | 要 | 裏/借用 | 30 | 1 | なし | SRC-07 |
| `shadowban_check` | 1 アカウントを判定 | 要（検査用） | 裏 | 50 | 1 | なし | MON-01〜05 |
| `shadowban_batch` | 判定ジョブを並べる（親） | 不要 | なし | 60 | 1 | なし | MON-06/07 |
| `trend_check` | 話題落ちを調べる | 要（読み取り用） | 裏/借用 | 50 | 1 | なし | MON-08 |
| `imp_alert_check` | インプ通知の確認（全件まとめて） | 要（読み取り用） | 裏/借用 | 60 | 1 | 次の周期まで | MON-09 |
| `x_health_probe` | 状態確認 | 要 | 裏/借用 | 70 | 1 | 次の周期まで | MON-10 |
| `x_info_refresh` | X 情報更新 | 要 | 裏/借用 | 40 | 1 | なし | PRF-17/20, ACT-09 |
| `x_set_protected` / `x_set_language` | 鍵 / 表示言語 | 要 | posts と同じ選択（既定 裏/借用） | 30 | 1 | なし | ACT-04, UI-14 |
| `metric_snapshot` | 投稿の数字を記録 | 要（投稿したアカウント） | 裏/借用 | 60 | 1 | 節目の間隔の半分 | ANA-01 |
| `analytics_refresh` | 直近の投稿を取り直す | 要 | 裏/借用 | 40 | 1 | なし | ANA-07 |
| `media_download` | メディアの保存 | 要 | 借用（無ければ裏） | 30 | 2 | なし | UI-07 |
| `proxy_check_batch` | プロキシの死活確認 | 不要 | なし | 60 | 1 | 次の周期まで | MON-11, PRX-05 |
| `discord_send` | Discord に送る | 不要 | なし | 80 | 3（Retry-After） | 24h | ADM-06 |
| `backup_create` | 自動バックアップ | 不要 | なし | 90 | 1 | 24h | 06 の 5 節 |
| `retention_cleanup` | 保持期間を過ぎたデータを消す（毎日 04:00 JST） | 不要 | なし | 95 | 1 | 24h | 01 の 7 節 |

- P1 の「起動」「Cookie の出し入れ」などの短い操作は、ジョブにせず UI/API から直接呼ぶ（ただし同じロック 5.2 を取る）。
- AI の生成（AI-*）はジョブにしない（API の呼び出しを待つだけ。プロファイルを使わない）。
- **P6 のジョブ種別（一括フォロー・一括 DM・自動返信・一括反応など）は定義しない。** ハンドラの登録表に無い type は `enqueue` が拒否する。

## 4. ジョブの状態

```mermaid
stateDiagram-v2
  [*] --> pending: enqueue
  pending --> running: claim（5 節の条件を満たす）
  pending --> canceled: cancel
  pending --> expired: now > not_after
  pending --> paused: アカウントが要対応（02 の 7 節）
  paused --> pending: 健全性が ok に戻る
  paused --> canceled: cancel
  running --> succeeded
  running --> failed: リトライしないエラー / 試行回数切れ
  running --> pending: リトライ（run_at = now + 待ち）
  running --> canceled: 中止要求をハンドラが受けた
  succeeded --> [*]
  failed --> [*]
  canceled --> [*]
  expired --> [*]
```

- `paused`: アカウントが `needs_login`/`locked`/`captcha`/`suspended`/`restricted` になったら、そのアカウントの `pending` を全部 `paused` にする（CAPTCHA やロックは自動で解かない。人が解決したら戻る）。`paused` の間も `not_after` は進み、過ぎたら `expired`。
- `posts.status` はジョブの結果に合わせて更新する（`succeeded`→`posted`、`failed`→`failed`、`expired`→`failed`〔理由 EXPIRED〕、`canceled`→`canceled`、本文が無い→`skipped`）。

## 5. 同時実行の制御

### 5.1 上限

| 上限 | 既定 | 何を数えるか |
|---|---|---|
| `jobs.max_workers` | 4 | 同時に動くジョブ（プロファイル不要のものも含む） |
| `pacing.parallel_accounts` | 2 | 同時に X を操作しているアカウント数 |
| `jobs.max_background_browsers` | 3 | 裏起動中のブラウザ数（表示起動は `browser.max_visible` で別に数える。00 の 4.2） |
| `jobs.max_per_proxy` | 1 | 同じプロキシ（出口）を同時に使うジョブ数 |
| プロファイル | 1 | 1 プロファイルで同時に 1 ジョブ（SEC-10） |

### 5.2 取り出しの条件（`claim_due`）

1 秒ごとに、次をすべて満たす `pending` を `priority, run_at` の順に取る。

1. `run_at <= now`、`not_after` が空か `now <= not_after`（過ぎていれば `expired` にする）。
2. プロファイル要なら: そのプロファイルのロックが空いている。`profile_locks` に行を `INSERT`（主キーで排他）できたら取れたとみなす。手動で表示起動している場合は「借用」できるジョブだけ通す（ユーザーの操作中に書き込みをしないよう、`post_publish` の `method=browser` 以外は、表示中のブラウザが前面にあるとき 30 秒待つ。推測: 前面判定は Win32 `GetForegroundWindow`）。
3. 稼働中アカウント数 < `parallel_accounts`。
4. 裏起動が要るなら、裏起動数 < `max_background_browsers`。
5. プロファイルのプロキシについて、使用中 < `max_per_proxy`（`jobs.proxy_id` を起動時に確定して数える）。
6. `Pacer.peek(profile_id, kind)` が 0（待ちがあれば `run_at` をその分後ろへずらして次へ）。

ロックは `BrowserLauncher.exclusive(name)`（ベース）と `profile_locks`（DB）の両方を取る。DB 側はクラッシュ回復（9 節）と、UI に「何が使っているか」を出すため。

```python
# xam/jobs/locks.py（形だけ）
class ProfileLocks:
    def try_acquire(self, profile_id: int, job_id: int | None, holder: str) -> bool: ...
    def heartbeat(self, profile_id: int) -> None: ...      # 10 秒ごと
    def release(self, profile_id: int) -> None: ...
    def reap_stale(self, older_than_s: int = 60) -> list[int]: ...   # 9 節
```

### 5.3 1 つのジョブの中の流れ

```mermaid
sequenceDiagram
  participant W as Worker
  participant L as ProfileLocks
  participant P as Pacer
  participant X as XClient
  W->>L: try_acquire(profile)
  W->>X: ensure_browser(profile, launch)（借用 / 裏起動）
  W->>X: x.health_probe（書き込み系だけ。直前 10 分以内に ok なら省略）
  loop ハンドラの処理
    W->>P: acquire(profile, read|write)
    W->>X: x.*
    W->>W: ctx.cancelled() を見る
  end
  W->>X: 裏起動したものだけ stop
  W->>L: release(profile)
```

## 6. 取りこぼし（アプリ停止・スリープ）

起動時と、スリープ復帰を検知したとき（Ticker の 1 回の間隔が 30 秒以上空いたら復帰とみなす）に次を行う。

| 種別 | 予定時刻を過ぎていたら |
|---|---|
| `post_publish` | `now <= not_after`（予定 + 6 時間）なら実行。過ぎていれば `expired`、通知「アプリが止まっていたため 12/01 21:00 の投稿をしませんでした」（SCH-20） |
| 同じアカウントの `post_publish` が複数たまっていた | 古い順に、`write_gap_per_account_s` を空けて実行（一気に出さない） |
| スレッドの続き | 親の実際の投稿時刻 + 時間差で再計算 |
| `metric_snapshot` | 猶予内なら実行、過ぎたら飛ばす（`expired`、通知しない） |
| 周期もの（`recurring`） | 過ぎた回はまとめて 1 回だけ実行し、次回を `now + interval` に |
| `rule_planner` | 起動時に必ず 1 回実行（作り損ねた予定を補う。過去の枠は作らない） |
| X の予約（SCH-01） | X 側が出すので関係なし。起動時に `x_native_sync` を 1 回（前回から 12 時間以上空いていれば） |

起動直後は 60 秒待ってから取りこぼし分を始める（ブラウザの起動やログイン確認と重ならないよう）。

## 7. 定期ジョブ（`recurring`）

`RecurringPlanner` が 30 秒ごとに `next_run_at <= now` の行を見て、対応するジョブを `enqueue`（`dedupe_key = "<type>:<ref_id>"` で重複を防ぐ）し、`next_run_at = now + interval_s`（±5% のゆらぎ）にする。

| type | ref_id | 間隔の出どころ |
|---|---|---|
| `search_run` | searches.id | `searches.auto_interval_min`（home は不可） |
| `shadowban_batch` | NULL | `monitor.shadowban_auto_days` |
| `imp_alert_check` | NULL | 10 分固定 |
| `x_health_probe`（全アカウント分を並べる親） | NULL | `monitor.health_probe_interval_h` |
| `proxy_check_batch` | NULL | `proxy.health_interval_min` |
| `rule_planner` | NULL | 1 時間 |
| `rule_media_collect` | random_rules.id | 12 時間（今日を含む期間のとき） |
| `x_native_sync`（X の予約があるアカウント分） | NULL | 12 時間 |
| `backup_create` | NULL | `backup.auto_days` |
| `retention_cleanup` | NULL | 毎日 04:00 JST（間隔ではなく時刻。特別扱い） |

設定を 0（しない）にしたら `recurring.enabled = 0`。

## 8. 常駐・トレイ・スリープ抑止

- **常駐（PLT-12）**: メインウィンドウを閉じてもプロセスは残り、トレイに常駐。トレイのメニュー: 開く / 次の予約（時刻とアカウント）/ すべての自動処理を一時停止（`paused_all` フラグ。Scheduler が取り出しを止める）/ スリープ抑止中の表示 / 終了。終了時に実行中のジョブがあれば「N 件実行中。終わってから終了 / 今すぐ終了」を聞く。
- **トレイの実装**: pystray（推測: Flet と同じプロセスで動くかを P0 で確かめる。駄目なら pywin32 の `Shell_NotifyIcon`）。
- **スリープ抑止（SCH-07）**: `PowerKeeper` が 60 秒ごとに「`grace_hours` 以内に `post_publish` の pending があるか」を見て、あれば `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)`、無ければ `SetThreadExecutionState(ES_CONTINUOUS)`。この呼び出しはスレッド単位で効くので、ジョブスレッドの同じスレッドから呼ぶ（推測: asyncio ループのスレッドに固定する。`run_in_executor` からは呼ばない）。
- **Windows のスリープ・休止**: 抑止はアイドルスリープだけを防ぐ。ふたを閉じる・手動スリープは防げないので、復帰後に 6 節で扱う。

## 9. クラッシュ回復

- ワーカーは実行中のジョブの `jobs.heartbeat_at` と `profile_locks.heartbeat_at` を 10 秒ごとに更新。
- `Watchdog`（30 秒ごと）と起動時: `running` なのに `heartbeat_at` が 60 秒より古いジョブ = 持ち主が死んだ。
  - `post_publish` で「送信ボタンを押したか」が分からないもの（`result_json.stage` が `submitted` 以降、または不明）→ `failed`（`UNCONFIRMED`）にして `post_reconcile` を入れる。**再実行しない**（二重投稿を避ける）。
  - `stage` が `before_submit` のもの、その他の冪等なジョブ → `pending` に戻す（試行回数 +1）。
  - 対応する `profile_locks` を消し、その runner 子プロセスが残っていれば `process.terminate`（ベース）。
- runner だけ落ちた（`BROWSER_CLOSED` が来ないまま制御に失敗）→ そのジョブは `LAUNCH_FAILED` 扱い（02 の 8 節）。

## 10. 進み具合と通知

- ハンドラは `ctx.progress(done, total, note)` を呼ぶ → `job_events` に記録 → `EventBus` で UI と SSE（`/api/v1/events`、イベント名 `job.progress`、`job.finished`）。
- `batch_id` ごとの集計（ACT-06）は `jobs` から `GROUP BY status`。
- 通知（UI-11/12、ADM-06）を出すのは: 予約の失敗・期限切れ・飛ばし、アカウントの状態変化、プロキシの死活、インプ達成、検索の新着、取りこぼし。成功は既定では出さない（設定で ON）。

## 11. テストの観点（07 へ）

- 時計を差し替えられるように、`Clock` を注入する（`now()` を直接呼ばない）。
- 取りこぼし: 予定 5 時間後 / 7 時間後に起動、スリープ復帰。
- 同時実行: プロファイル 1 / プロキシ 1 / 並列 2 / 裏起動 3 の上限を、ダミーのハンドラで確認。
- クラッシュ: `post_publish` を `submitted` の直後で強制終了 → 再実行されず `post_reconcile` が入る。


---

<!-- 05-api.md -->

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


---

<!-- 06-nonfunctional.md -->

# 06 非機能（安全・ログ・性能・ビルド・バックアップ・上流追従・ライセンス）

作成日: 2026-11-29（JST）／ 関係: SEC-01, SEC-05, SEC-09, SEC-10, PLT-01, PRF-34

## 1. 安全（個人用の脅威モデル）

### 1.1 守るもの

| もの | どこにある | 守り方 |
|---|---|---|
| X のセッション（Cookie、auth_token） | プロファイルのフォルダ（`cookies.sqlite`）、`secrets` | 停止中は暗号化（01 の 4.4）、DB 内は AES-256-GCM（01 の 4 節） |
| プロキシの認証情報 | `secrets` | 同上。ブラウザへは起動時に子プロセスの引数でなく環境変数・一時ファイル経由で渡す（推測: ベースは `proxy_str` を引数で渡す。B-02 の「参照文字列 `xamproxy:<id>` → runner 側で復号」に置き換え、プロセス一覧に平文を出さない） |
| AI キー、Discord Webhook、API トークン | `secrets` | 同上。画面は下 4 文字だけ |
| 鍵（DEK） | `keystore.bin`（DPAPI CurrentUser で包む） | 同じ Windows ユーザーでしか開けない。PC を他人と共有する場合の保護にはならない（受け入れるリスクとして明記） |

### 1.2 考える攻撃と対策

| 脅威 | 対策 |
|---|---|
| ブラウザで開いた悪いサイトから、ローカル API を叩かれる（CSRF・DNS リバインディング） | トークン必須＋`LocalOnlyGuard` を常に付ける（ADM-07、05 の 1.2）。CORS は許可しない |
| 同じ PC の別プロセスからローカル API を叩かれる | トークン必須。API は既定 OFF |
| runner の制御ポートを叩かれる | ベースの `X-Control-Token`（乱数、プロセスごと）と 127.0.0.1。本アプリは変えない |
| 制御チャネルで任意 JS を実行される | ベースの `evaluate` は残るが、トークンが無ければ呼べない。`x.*` は決まった操作だけ |
| ログ・書き出しからの漏れ | `Redactor`（SEC-05）を書く時と出す時の 2 回 |
| バックアップファイルの持ち出し | パスフレーズで暗号化（5 節） |
| MCP クライアントへの漏れ | 秘密を返すツールを足さない。ベースの `export_cookies` は残るので「信頼できるクライアントだけ」と設定画面に注意 |
| 外への勝手な送信 | 送信先の許可リスト（SEC-01）: x.com・twimg.com・t.co など X 側、プロキシ確認先、Camoufox の取得元（GitHub）、AI（設定したときだけ）、Discord（設定したときだけ）。テレメトリは無い |

### 1.3 X に対する安全（アカウントを守る）

- CAPTCHA・ロック・本人確認は**検知して止める**。自動で解かない、外部の解決サービスを使わない（02 の 7 節）。
- ペースの既定は保守的（02 の 6 節）。既定より攻めた値には注意を出す（SEC-10）。
- 同じ本文を別アカウントで 24 時間以内に使えない（同文ガード）。P6（一括・自動の交流）は作らない。

## 2. ログ

- 形式: JSON Lines、1 日 1 ファイル、`%LOCALAPPDATA%\XAM\logs\xam-YYYY-MM-DD.jsonl`。項目 `ts`（UTC）、`level`、`kind`（app / job / xdriver / api / runner / ui）、`msg`、`job_id?`、`profile_id?`、`code?`、`extra{}`。
- ベースのログ（`LOG_DIR`、runner の stdout/stderr）は `logs\base\` にまとめる（`LOG_DIR` を環境変数で向ける。B-06）。
- レベル既定 INFO。DEBUG は設定で 24 時間だけ ON（自動で戻る）。
- 保持: 30 日（01 の 7 節）。合計 500 MB を超えたら古い順に消す。
- 書かないもの: 本文の全文（先頭 30 字まで）、Cookie・トークン・パスワード、ページの HTML 全体。失敗時のスクリーンショットは `logs\shots\` に 7 日（DEBUG のときだけ）。
- `Redactor` の規則は SEC-05。単体テストで全規則を確認（07）。

## 3. 性能の目標

推測: 個人の PC（4 コア・16 GB RAM 程度）を想定した目安。P0 の計測（07 の 6 節）で見直す。

| 項目 | 目標 |
|---|---|
| アプリの起動（トレイ常駐まで） | 5 秒以内（ブラウザは起動しない） |
| プロファイル 500 件の一覧表示・検索 | 表示 1 秒以内、検索の反応 200 ms 以内 |
| ブラウザの表示起動 | 15 秒以内（初回の指紋作成を除く） |
| 裏起動 → 投稿完了（画像なし） | 60 秒以内（ペースの待ちを除く） |
| 予約の遅れ | 予定時刻から 60 秒以内に開始（アプリ起動中、ロック待ちが無いとき） |
| 同時のブラウザ | 表示 5 ＋ 裏 3 で操作が詰まらない（P0 で 1 ブラウザのメモリを測って既定を決める） |
| DB | 1 年分の投稿・記録で 500 MB 以内、主要な一覧のクエリ 100 ms 以内（索引は 01） |
| メモリ（ブラウザを除く本体） | 400 MB 以内 |

## 4. Windows の個人用ビルド（PLT-01）

- **形**: PyInstaller の one-folder（推測: Flet と Playwright の同梱可否を P4 の最初に確かめる。駄目なら「埋め込み用 Python（python.org の embeddable）＋ `run.bat`」に切り替える）。インストーラ・コード署名・自動更新は作らない（P5）。
- **中身**: `XAM\XAM.exe`、Python 本体とライブラリ、`src\`（ベース）、`xam\`、`registry\`（セレクタ台帳）、`NOTICE.md`、`LICENSES\`。
- **ブラウザ本体**: 同梱しない。初回起動で `camoufox fetch` 相当を実行して `%LOCALAPPDATA%` の Camoufox の置き場に取得（camoufox 0.5.9 の `browser-pin.json` が固定する版: `v158.0.1-beta.41`、取得元 GitHub の `daijro/camoufox`）。Playwright の Firefox は不要（Camoufox が自前の Firefox を使う）。
- **データ**: `%LOCALAPPDATA%\XAM`（`XAM_HOME` で変更可、PRF-34）。プログラムのフォルダには書かない。
- **作り方**（開発者の PC で）: `python -m venv .venv` → `pip install -r requirements.txt` → `pyinstaller xam.spec` → `dist\XAM\` をコピー。`dist` は消えてもよい出力（作り直せる）。
- **更新**: `git pull` → 作り直す → 古いフォルダと入れ替え。DB の形は起動時にマイグレーション（01 の 6 節）。更新の前に自動でバックアップ（5 節）。
- **Windows Defender**: 署名なしの exe は SmartScreen の警告が出る（推測）。個人用なので「詳細情報 → 実行」で進む手順を README に書く。

## 5. バックアップと復元

- **対象**: `xam.db`（SQLite の `VACUUM INTO` で一貫したコピー）、`keystore.bin` の中身（DEK）、プロファイルのフォルダ（停止中のもの。起動中は飛ばして一覧に出す）、`media\`、`extensions\`、`registry\` の上書き分、設定。ログは含めない。
- **形式**: `xam-backup-YYYYMMDD-HHMM.xambak` = ZIP を AES-256-GCM で暗号化。鍵はパスフレーズから scrypt（N=2^17, r=8, p=1）で作る。DEK は DPAPI ではなくこのパスフレーズで包み直して入れる（別の PC・別のユーザーでも戻せるように）。
- **自動**: `backup.auto_days`（既定 0 = しない）、`backup.keep`（既定 7 世代）。自動のときはパスフレーズを「バックアップ用」として `secrets` に保存する（DPAPI で守られる。別 PC で戻すにはパスフレーズを覚えておく必要があると画面で説明）。
- **復元**: UI だけ（API は 403）。アプリの自動処理を全部止める → 今の状態を退避（`XAM_HOME\pre-restore-…`）→ 展開 → DEK を DPAPI で包み直す → マイグレーション → 再起動。
- **受け入れ**: 別の Windows ユーザーで復元して、Cookie が使えて X にログイン済みで開ける（07 の E2E）。

## 6. 上流の追従（FoxProfile・Camoufox）

### 6.1 固定する版（2026-11-29 時点で確認したもの）

| もの | 版 | 確認元 | ライセンス |
|---|---|---|---|
| FoxProfile | v2.5.0（commit `c0c4806d`） | oss/foxprofile の clone | MIT |
| camoufox（Python ランチャー） | 0.5.9 | PyPI のメタデータ | MIT |
| Camoufox ブラウザ本体 | v158.0.1-beta.41 | camoufox 0.5.9 の `browser-pin.json` | MPL-2.0 |
| Playwright（Python） | 1.62.0 | venv | Apache-2.0 |
| Flet | 1.1.4 | venv | Apache-2.0 |
| FastAPI / uvicorn | 0.165.0 / 0.55.0 | venv | MIT / BSD-3-Clause |
| mcp | 1.30.0（ベースの指定 `>=1.2,<2`） | venv | MIT |
| aiohttp | 3.14.5 | venv | Apache-2.0 AND MIT |
| cryptography | 50.0.2 | venv | Apache-2.0 OR BSD-3-Clause |
| httpx | 0.29.0 | venv | BSD-3-Clause |
| pydantic | 2.14.4 | venv | MIT |
| python-dotenv | 1.2.4 | venv | BSD-3-Clause |
| pystray（トレイ、予定） | 0.19.5 | PyPI の wheel | LGPLv3 |
| GeoIP データ（camoufox[geoip] の既定） | 「GeoIP AIO by daijro」（毎週更新） | camoufox 0.5.9 の `repos.yml` | 推測: 未確認。使う前に配布元のライセンスを確かめる |

固定は `requirements.lock`（`pip-compile` の出力）と、ベースは git のサブツリー（`src/` をそのまま取り込み、改変は B-01〜B-06 だけ）。

### 6.2 追従の手順（月 1 回、または X が変わって困ったとき）

1. FoxProfile の新しいタグの変更履歴を読み、`src/services/browser/{control,process,runner,launcher}.py`、`src/core/{container,events,config}.py`、`src/interfaces/protocols.py`、`src/api/*` の差分を見る（本アプリが依存する場所）。
2. 別ブランチでサブツリーを更新 → B-01〜B-06 の当たり方を確認（それぞれ数十行。00 の 5.3）。
3. camoufox（PyPI）を上げる場合は、`launch_options` の引数（`firefox_user_prefs`、`exclude_addons`、`addons`、`main_world_eval`）と `browser-pin.json` を確認。
4. 07 の結合テスト＋E2E のスモーク（ログイン確認・投稿 1 件・検索 1 件）を通す。
5. 通れば `requirements.lock` とピン表（この表）を更新。
- B-01〜B-06 は汎用の拡張点なので、上流に PR を出して改変を減らす（受け入れられたら、その改変を消す）。

### 6.3 セレクタ台帳の追従

02 の 5.3（X の画面が変わったときの直し方）。台帳はアプリと別に版を持ち、`registry\` に置いた上書きファイルで、アプリを作り直さずに直せる。

## 7. ライセンス

- **自分のコード（`xam/`）**: 個人用で配布しないので、ライセンスの表示義務は実質ない。将来人に渡すときに困らないよう、ファイルの先頭に著作権表示だけ書く（推測: 渡すことになったら MIT を想定）。
- **FoxProfile（MIT）**: `LICENSE` と著作権表示を残す。改変（B-01〜B-06）は自由。
- **Camoufox ブラウザ（MPL-2.0）**: ファイル単位のコピーレフト。**本体を改変しない**（D-14）ので、公開の義務は生じない。配布しない個人利用では、改変しても公開義務は無い（推測: MPL-2.0 の義務は「配布」に伴う。念のため改変しない方針を続ける）。
- **camoufox ランチャー（MIT）、Playwright・Flet・aiohttp（Apache-2.0）ほか**: 表示を `NOTICE.md` と `LICENSES\` にまとめる。
- **pystray（LGPLv3）**: 動的に import して使う。配布しないので義務は生じないが、将来配布するなら差し替え可能な形（one-folder のまま）にしておく。
- **uBlock Origin（GPLv3）**: Camoufox が既定で入れるアドオン。本アプリは既定で外す（`exclude_addons`、02 の 10 節）。利用者が ON にした場合も、本アプリは再配布しない（Camoufox の取得物を使うだけ）。
- **XDeck**: 名前・ロゴ・画面の文言・画像は使わない。XDeck のアプリを入手・解析しない（XDeck の規約 6 条）。機能は公開ページの説明から自分で設計したもの（features.md の出典列）。
- **X**: 公式 API を使わず、ブラウザの自動操作で使う。X の利用規約上の自動化の扱いは利用者の判断と責任（00 の 1 節。P6 を作らないのはこのリスクを下げるため）。


---

<!-- 07-test-plan.md -->

# 07 テスト計画

作成日: 2026-11-29（JST）／ 関係: 全機能の受入基準、P0 のエンジン実測と判断ゲート

## 1. 方針

- **受入テストは機能 ID ごとに 1 つ**（`AT-<機能ID>`）。中身は 03-P0〜P4 の各機能の受入基準（AC1, AC2, …）そのもの。付録 A に全 138 件の一覧（03 から自動で抜き出したもの）。
- 実際の X に対するテストは、**Koki が持つテスト用アカウント（本番とは別）だけ**で行う。本番アカウントでは試さない。回数は少なく、ペースは既定のまま。
- CAPTCHA・ロックが出たら、テストもそこで止める（解かない）。その発生自体を記録する（6 節の材料になる）。
- X の画面の偽物（XDeck のものではなく、本アプリのセレクタ台帳に合わせて作る最小の HTML）を「模擬 X」として用意し、自動テストはそれを相手にする。本物の X とのずれは、E2E とセレクタの健康状態（02 の 5 節）で見つける。

## 2. テストの層

| 層 | 道具 | 対象 | いつ |
|---|---|---|---|
| 単体 | pytest, pytest-asyncio, hypothesis（スピン記法） | 純粋な処理: スピン展開、同文ガード、テンプレ・メディアの抽選、`RulePlanner.next_times`、ペース（トークンバケット）、`Redactor`、暗号（SecretBox）、設定の検証、取りこぼし判定、健全性の遷移、判定表（MON-01） | コミットごと |
| 結合（ローカル） | pytest＋一時 DB＋偽の `XClient` | サービス層と DB、ジョブキュー（同時実行・取りこぼし・クラッシュ回復）、FastAPI（`TestClient`）、MCP ツール（REST の包み）、マイグレーション（空 → 最新、FoxProfile の `profiles.json` 取り込み） | コミットごと |
| 結合（ブラウザ） | 本物の Camoufox ＋ 模擬 X（ローカル HTTP） | runner の `x.*` アクション、セレクタの解決、`Detector`（模擬の CAPTCHA・ロック画面）、アップロード待ち、`UNCONFIRMED` の扱い | 毎日（手元）／リリース前 |
| E2E（本物の X） | テスト用アカウント 2〜3 個、手順書＋一部自動 | 付録 A のうち X と通信するもの | 各フェーズの終わり、上流更新の後、セレクタ台帳の更新の後 |
| UI | 手動の確認表（Flet の自動 UI テストは使わない。推測: 安定した手段が無い） | 画面の配置・文言・操作 | 各フェーズの終わり |
| Windows 実機 | 手動 | ビルド・トレイ・スリープ抑止・DPAPI・ドック | P0、P4、更新の後 |

ベースの既存テストもすべて通すこと（B-01〜B-06 の改変で壊していないことの確認）。

## 3. 単体テストの主な観点

| 対象 | 観点 |
|---|---|
| `SpinParser` | 入れ子、エスケープ、閉じ忘れの位置、組合せ数、最大長。hypothesis で「展開結果は必ず括弧を含まない」 |
| `SameTextGuard` | 正規化（空白・全角半角・URL の扱いは 01 の 4.5）、24 時間の境界、同じアカウントは対象外 |
| `TemplatePicker` | 一巡するまで重複なし、登録順、ガードで全部除外 → `NO_TEMPLATE_AVAILABLE` |
| `MediaPicker` | 使用回数の少ない順、動画は 1 つ、優先順位 |
| `RulePlanner` | 毎日・曜日別・毎時 N 枠、ゆらぎの範囲、JST の日付またぎ、夏時間の無いことの確認 |
| `Pacer` | 最短間隔、1 日の上限、429 後の停止 |
| `Redactor` | SEC-05 の全規則と誤検知しない例 |
| `SecretBox` | 往復、AAD 違いで失敗、鍵の入れ替え |
| 健全性 | 02 の 7.2 の遷移表どおり。CAPTCHA から自動で ok に戻らない |
| ジョブ | 4 節の状態遷移、`claim_due` の 6 条件、`paused` と `expired` |

## 4. 結合テストの主なシナリオ

1. 予約 3 件（同じアカウント）を同時刻に入れる → 1 件ずつ、`write_gap_per_account_s` を空けて実行。
2. 予定の 5 時間後に起動 → 実行。7 時間後 → `expired`＋通知。
3. `post_publish` を「送信後」で強制終了 → 再起動で `UNCONFIRMED`、`post_reconcile` が入り、再投稿しない。
4. アカウントが `captcha` になる → そのアカウントの pending が全部 `paused`、他のアカウントは続く。
5. プロキシ 1 本に 3 アカウント → 同時に使うのは 1 つ（`max_per_proxy=1`）。
6. API: トークン無し 401、Origin が外部サイト → 拒否、`/settings/api` の PUT → 403。
7. MCP: `xam_schedule_create` → S-11 の一覧に出る。
8. マイグレーション: v2.5.0 の `profiles.json`（10 件）→ DB に取り込み、ベースの UI・API で同じ一覧。
9. バックアップ → 別ユーザーで復元 → 秘密が読める。

## 5. E2E（本物の X）

- テスト用アカウント: 2〜3 個（Koki が用意。プロキシはそれぞれ別）。読み取り用 1 個を含む。
- 1 回の E2E で行う書き込み: 投稿 3 件以内（すぐ消す）、X の予約 1 件（取り消す）、鍵の付け外し 1 回、言語の切替 1 回。いいね・返信は自分のテスト用アカウントの投稿にだけ。
- 毎回の結果（成功・失敗・所要時間・CAPTCHA/ロックの有無）を `test-runs/<日付>.md` に残す。

## 6. P0 のエンジン実測と Koki の判断ゲート

### 6.1 目的

既定エンジン（Camoufox）が、X を長く安定して使えるかを実測で確かめる。結果が悪ければ Chrome 系エンジンへの切替を**提案**するが、**切り替えるかどうかは Koki が決める**（D-05）。設計はエンジン抽象（02 の 3 節）を持つので、どちらに決まっても上の層は変わらない。

### 6.2 測るもの

| # | 指標 | 測り方 | 目安（推測: 初期値。Koki と合意して確定） |
|---|---|---|---|
| E1 | ログインの持ち（再起動をまたいで） | 毎日 2 回、起動 → `x.health_probe` | 7 日間 `needs_login` が 0 回 |
| E2 | CAPTCHA・ロック・本人確認の発生 | `Detector` の記録 | 7 日間で 0 回（1 回でも出たら原因を調べてから続ける） |
| E3 | 投稿の成功率 | 1 日 1 件 × アカウント（テスト用） | 失敗 0（X 側の拒否は除く） |
| E4 | 読み取りの成功率 | 1 日 20 回の検索・プロフィール読み取り | 98% 以上 |
| E5 | セレクタの当たり | `selector_health` | 全滅 0 |
| E6 | 起動時間・メモリ・CPU | 表示起動 10 回の中央値、5 ブラウザ同時の合計 | 起動 15 秒以内、1 ブラウザ 600 MB 以内 |
| E7 | 表示の不具合 | X の主要画面（ホーム・投稿・設定・検索）の目視 | 文字化け・崩れ・動画の再生不可が無い |
| E8 | 指紋の一貫性 | 同じプロファイルで再起動 10 回、指紋の主要値が変わらない（`fingerprint.py` の保存値） | 変化 0 |

### 6.3 手順

1. テスト用アカウント 3 個を、それぞれ別プロキシ・別プロファイルで Camoufox（ベースの既定設定＋本アプリの起動フック）に用意。
2. 7 日間、上の操作を本アプリのジョブで行う（ペースは既定）。
3. 比較用に、同じ操作を Chrome 系（Playwright の Chromium、または PC に入っている Chrome を Playwright で起動）で **1 アカウントだけ** 3 日間行う（推測: 比較のための最小の Chrome アダプタを P0 で試作。本番の切替ではない）。
4. 結果を `p0-engine-report.md` にまとめる: 指標ごとの値、発生した事象、ログの抜粋、所見。

### 6.4 判断ゲート（Koki に上げる）

```mermaid
flowchart TD
  R[実測レポート] --> A{E1〜E3 と E5 が目安を満たす?}
  A -- はい --> K1[Camoufox のまま進める<br/>Koki に結果を報告（承認は不要）]
  A -- いいえ --> C{原因が設定・ペース・プロキシで直せる?}
  C -- はい --> F[直して 3 日再測定] --> A
  C -- いいえ --> P[切替の提案書: 比較結果・切替の工数・失うもの<br/>（指紋の偽装・Camoufox 前提の機能）]
  P --> Q[[Koki の判断]]
  Q -- Camoufox を続ける --> K2[目安を下げて続行・記録]
  Q -- Chrome に切り替える --> K3[ChromeEngine を正式実装<br/>既定エンジンを変更・D-05 を更新]
  Q -- 保留 --> K4[Camoufox で P1 を進め、P1 の終わりに再判断]
```

- **Koki の明示的な判断が無いまま既定エンジンを変えない。** 判断は 00 の 7 節（決定の記録）に日付付きで書く。
- 提案書に入れるもの: 2 つのエンジンの指標の表、Chrome にすると変わること（ベースの指紋の仕組みが使えない、`fingerprint.py`・`runner.py` の代わりが要る、工数の見積り）、Camoufox を続けるときのリスク。

## 7. 合格の基準（フェーズの終わり）

- 単体・結合: 全部通る。カバレッジは `xam/` で 80% 以上（推測: 目安）。
- そのフェーズの `AT-*` がすべて合格（E2E は 5 節の範囲で）。不合格は理由と対処を `test-runs/` に記録し、Koki の了承があれば次へ。
- 08 の追跡表で、そのフェーズの機能に未対応が 0。

## 付録 A 受入テスト一覧（`AT-<機能ID>`）

03-P0〜P4 の受入基準を、スクリプト（`datasrc/trace.py`）で抜き出したもの。手で書き換えず、03 を直してから作り直す。

「層」は主に確かめる層: E2E = 本物の X（テスト用アカウント）、ブラウザ = Camoufox＋模擬 X、結合 = DB・API・ジョブ、UI = 画面の手動確認、Win = Windows 実機。


### P0（3 件）

| テスト | 機能 | 層 | 確かめること |
|---|---|---|---|
| AT-PRF-34 | PRF-34 プロファイルデータ保存先の指定 | Win | AC1: 別ドライブを指定して移動すると、再起動後に全プロファイルが同じログイン状態で開ける。<br>AC2: 移動中に失敗させても（コピー先を途中で読み取り専用にする）、旧場所のまま起動しデータが失われない。<br>AC3: OneDrive 配下を指定すると警告が出る。 |
| AT-SEC-01 | SEC-01 X のパスワード・閲覧内容・DM を外に出さない設計 | 結合 | AC1: AI と Discord を OFF にした状態で 1 日動かし、メインプロセスの外向き通信先が X 系・IP 確認のホストだけである（Windows の `netstat`／Sysmon 等で確認）。<br>AC2: AI を使うとき、送る文面がダイアログで確認できる（AI-01 の画面）。<br>AC3: ログ・診断出力に auth_token、ct0、パスワードが出ない（SEC-05 と共通の検査）。 |
| AT-SEC-09 | SEC-09 AI キー・ログイン情報の OS 安全保管 | Win | AC1: DB ファイルを直接開いても auth_token・プロキシのパスワード・AI キーが平文で見つからない（`strings` で検索）。<br>AC2: 別の Windows ユーザーで `keystore.bin` と DB を開いても復号できない。<br>AC3: 鍵の入れ替え後も、全プロファイルが起動・ログイン状態のまま使える。<br>AC4: プロファイル停止後 10 秒以内に、`cookies.sqlite` の平文が消えて `.xam` だけになる（設定 ON のとき）。 |

### P1（47 件）

| テスト | 機能 | 層 | 確かめること |
|---|---|---|---|
| AT-PLT-11 | PLT-11 アプリ内ブラウザ表示方式切替 | Win | AC1: ドックでアプリを動かすと 0.5 秒以内にブラウザが追従する。<br>AC2: 別ウィンドウとドックを設定で切り替えると、次に開いたときから反映される。<br>AC3: 画面外に出たウィンドウを「画面内に戻す」（ツールメニュー）で戻せる。 |
| AT-PLT-12 | PLT-12 トレイ常駐・OS ログイン時自動起動 | Win | AC1: ウィンドウを閉じても 5 分後のローカル予約が実行される。<br>AC2: 自動起動 ON で Windows に再ログインすると、トレイに常駐して起動する。<br>AC3: トレイの「終了」で全ブラウザとジョブが止まりプロセスが残らない。 |
| AT-PRF-01 | PRF-01 アカウント別独立ブラウザ環境 | ブラウザ／E2E | AC1: 2 つのプロファイルで別の X アカウントにログインし、同時に開いても混ざらない。<br>AC2: 各プロファイルの指紋（`GET /profiles/{name}/fingerprint`）が別で、再起動後も同じ。 |
| AT-PRF-02 | PRF-02 埋め込みブラウザ（本アプリでは別ウィンドウ＋ツールバー） | Win | AC1: アプリの [ホーム] で、そのプロファイルのブラウザが `https://x.com/home` に移る。<br>AC2: 出口 IP と状態がアプリ側に表示される。 |
| AT-PRF-03 | PRF-03 タブ操作 | ブラウザ／E2E | AC1: ★「通知」で新しいタブに `https://x.com/notifications` が開く。<br>AC2: 再起動後に前回のタブが開き直る。 |
| AT-PRF-04 | PRF-04 アカウントを別ウィンドウで開く | ブラウザ／E2E | AC1: ドック設定でも、このメニューで開いたものはドックしない。<br>AC2: 起動中に再度選ぶと、新しく起動せず前面に出る。 |
| AT-PRF-05 | PRF-05 新規プロファイル作成 | ブラウザ／E2E | AC1: 作成数 3 で「A-01〜A-03」ができ、同じグループに入る。<br>AC2: auth_token を付けて作ると、1 分以内に状態が緑になり @ID が表示される（有効なトークンの場合）。<br>AC3: 既存と大文字小文字だけ違う名前は作れない。 |
| AT-PRF-06 | PRF-06 一括インポート（JSON/CSV/貼り付け） | ブラウザ／E2E | AC1: Shift_JIS・日本語見出しの CSV 100 行が文字化けせず取り込める。<br>AC2: 不正な行だけが飛ばされ、理由付きで一覧に残る。<br>AC3: auth_token 付きの行は、取込後にログインジョブが走る。 |
| AT-PRF-07 | PRF-07 一括インポート時のグループ/プロキシ自動割当 | ブラウザ／E2E | AC1: 存在しないグループ名 3 種を含む CSV で「作る」を選ぶと 3 グループができる。<br>AC2: 「1 プロキシあたり 2」で 10 行・空きプロキシ 5 件のとき、各プロキシが 2 件ずつ使われる。 |
| AT-PRF-08 | PRF-08 プロファイル編集 | ブラウザ／E2E | AC1: 起動中にプロキシを変えると、次回起動で新しい出口 IP になる。<br>AC2: 名前を変えても Cookie（ログイン状態）が保たれる。 |
| AT-PRF-10 | PRF-10 フォルダー › グループ › アカウント階層 | ブラウザ／E2E | AC1: アカウントを別グループへドラッグすると、再起動後もそこにある。<br>AC2: グループを消しても中のアカウントは「グループなし」に残る。 |
| AT-PRF-11 | PRF-11 アカウント並べ替え・並び順固定 | ブラウザ／E2E | AC1: 固定した行は、他の行を動かしても位置が変わらない。<br>AC2: 並び順は再起動後も同じ。 |
| AT-PRF-12 | PRF-12 サイドバー一覧の検索 | ブラウザ／E2E | AC1: 「alp」で @alpha が出る。グループ名で検索すると、そのグループのアカウントが全部出る。<br>AC2: 1,000 件でも入力から 100 ms 以内に表示が変わる（07 の性能条件）。 |
| AT-PRF-13 | PRF-13 サイドバーのメニュー | ブラウザ／E2E | AC1: 「起動中のみ表示」で起動中の行だけになる。<br>AC2: 「すべて停止」で全ブラウザが止まり、実行中のジョブは中止される（確認あり）。 |
| AT-PRF-14 | PRF-14 アカウント詳細 | ブラウザ／E2E | AC1: 全項目が表示され、ボタンから各機能へ移れる。<br>AC2: 状態の理由（例「ログイン画面に移動した」）が出る。 |
| AT-PRF-15 | PRF-15 アカウント状態アイコン | ブラウザ／E2E | AC1: Cookie を消したプロファイルで probe すると黄（要再ログイン）になる。<br>AC2: 鍵アカウントは状態色に加えて鍵が出る。 |
| AT-PRF-16 | PRF-16 auth_token ログイン／自動ログイン | ブラウザ／E2E | AC1: 有効な auth_token で、要再ログインのアカウントが緑に戻る。<br>AC2: 無効なトークンでは黄のままで、理由「トークンが無効」が出る。<br>AC3: Captcha が出たら自動入力を止め、ブラウザを表示して通知する。 |
| AT-PRF-17 | PRF-17 X 情報の取得（フォロワー数等） | ブラウザ／E2E | AC1: 取得後、X の画面と同じフォロワー数（表示の丸め〔例 1.2 万〕の範囲内）になる。<br>AC2: 凍結アカウントは赤になる。 |
| AT-PRF-18 | PRF-18 プロファイル一覧（管理画面） | ブラウザ／E2E | AC1: 「凍結」で絞ると凍結のアカウントだけが出る。<br>AC2: メモの語で検索できる。 |
| AT-PRF-19 | PRF-19 プロファイル一括操作 | ブラウザ／E2E | AC1: 20 件を選んで「グループ移動」が 1 秒以内に終わる。<br>AC2: 起動中を含めて「ゴミ箱へ」すると、起動中は飛ばされ理由が出る。 |
| AT-PRF-20 | PRF-20 フォロワー数の一括取得 | ブラウザ／E2E | AC1: 50 件で、成功・失敗の件数と失敗理由がパネルに出る。<br>AC2: [中止] で 10 秒以内に新しい取得が止まる。<br>AC3: 読み取り間隔が `pacing.read_gap_per_account_s` を下回らない。 |
| AT-PRF-21 | PRF-21 プロキシ一括変更 | ブラウザ／E2E | AC1: 「配る」で各プロキシの使用数が上限を超えない。<br>AC2: プロキシ必須（PRX-05）が ON のとき「外す」には警告が出る。 |
| AT-PRF-22 | PRF-22 Cookie 一括書き出し | ブラウザ／E2E | AC1: 10 件で 10 ファイルができ、別プロファイルへ取り込むとログインできる。<br>AC2: Cookie の無いプロファイルは飛ばされ、結果に出る。 |
| AT-PRF-23 | PRF-23 プロファイル並べ替え（管理画面） | ブラウザ／E2E | AC1: 並べ替えがサイドバーにも反映される。<br>AC2: 絞り込み中はドラッグできない（理由を表示）。 |
| AT-PRF-24 | PRF-24 ゴミ箱（復元 7 日） | ブラウザ／E2E | AC1: 削除から 7 日以内なら、ログイン状態のまま復元できる。<br>AC2: 7 日を過ぎると完全に削除され、フォルダも消える。<br>AC3: ゴミ箱のプロファイルは API からも起動できない（`409 IN_TRASH`）。 |
| AT-PRF-26 | PRF-26 セッション切れ表示 | ブラウザ／E2E | AC1: ジョブ中にログイン切れを検知すると、そのジョブは `NEEDS_LOGIN` で止まり、アイコンが黄になる。<br>AC2: 再ログインで緑に戻り、止まっていた予約は猶予内なら再実行される。 |
| AT-PRF-27 | PRF-27 Cookie/セッションの保存・復元 | ブラウザ／E2E | AC1: 書き出した Cookie を別プロファイルに取り込むとログインできる。<br>AC2: アプリを再起動してもログイン状態が保たれる。 |
| AT-PRF-28 | PRF-28 起動時に前回のアカウントを開く | ブラウザ／E2E | AC1: 3 件開いて終了 → 再起動で 3 件開き、前回のタブが表示される。<br>AC2: 上限 2 のときは 2 件だけ開き、残りは通知に出る。 |
| AT-PRF-29 | PRF-29 同時起動数の上限 | ブラウザ／E2E | AC1: 上限 2 で 3 件目を開くと拒否される。<br>AC2: 裏起動のジョブが動いていても、表示の上限には影響しない。 |
| AT-PRF-30 | PRF-30 軽量化（バックグラウンドタブ停止・音声） | ブラウザ／E2E | AC1: ミュート ON のプロファイルで動画の音が出ない。<br>AC2: 休止 5 分の設定で、裏のタブのメモリが下がる（推測: 計測方法は 07 で定義）。 |
| AT-PRF-31 | PRF-31 ブラウザの UI を出さない／リンクを別タブで開く | ブラウザ／E2E | AC1: シンプル表示 ON で、アドレスバーとタブ列が見えない（確認できた場合）。<br>AC2: 確認できない場合は設定が灰色になり理由が出る。 |
| AT-PRF-32 | PRF-32 広告ブロック | ブラウザ／E2E | AC1: OFF ではアドオン一覧に uBlock Origin が無い、ON ではある。<br>AC2: ON で X のプロモ投稿が隠れる（推測: uBO の既定リストに X のプロモ向けの規則がある場合。無ければ受入基準から外し、自前の規則を足すか判断）。 |
| AT-PRF-33 | PRF-33 新規プロファイルの既定値 | ブラウザ／E2E | AC1: 既定の OS を macOS にすると、新規ダイアログの初期値が macOS になる。<br>AC2: プロキシ必須 ON で、プロキシ無しの作成ができない。 |
| AT-PRF-35 | PRF-35 ダイアログ前面表示 | ブラウザ／E2E | AC1: ブラウザが前面のときに確認ダイアログが出ても、ダイアログが見える。 |
| AT-UI-01 | UI-01 メイン画面レイアウト | UI | AC1: 1366×768 でも横スクロールなしで主要部分が見える。<br>AC2: 左の一覧幅をドラッグで変え、次回も保たれる。 |
| AT-UI-02 | UI-02 上部バー | UI | AC1: 各ボタンで該当ページに移る。まだ無いフェーズの機能は灰色で「準備中」。 |
| AT-UI-03 | UI-03 ツールメニュー | UI | AC1: 対象 138 機能のうち画面を持つものすべてに、ここから行ける（チェック表で確認）。 |
| AT-UI-11 | UI-11 トースト通知・左下ログ表示 | UI | AC1: ジョブ失敗時に、理由付きのトーストと左下ログが出る。<br>AC2: トーストのリンクで該当画面に移る。 |
| AT-UI-12 | UI-12 OS 通知 | UI | AC1: トレイ常駐中に予約失敗が OS 通知で出る。<br>AC2: 種類を OFF にすると出ない。 |
| AT-PRX-01 | PRX-01 プロキシ設定（プロファイル毎） | ブラウザ | AC1: 認証付き SOCKS5 で起動し、出口 IP がプロキシのものになる。<br>AC2: 同じプロキシを 2 回入力しても 1 件にまとまる。 |
| AT-PRX-02 | PRX-02 プロキシ一覧・疎通確認 | ブラウザ | AC1: 検査で出口 IP・国・TZ・遅延が表示される。<br>AC2: 止まっているプロキシは赤になり、稼働率が下がる。 |
| AT-PRX-03 | PRX-03 空きプロキシ一括割当 | ブラウザ | AC1: 上限を守って割り当てられ、足りない分は一覧で示される。 |
| AT-PRX-04 | PRX-04 プロキシから地域・タイムゾーン自動設定 | ブラウザ | AC1: 日本の出口 IP で、ページの `Intl` のタイムゾーンが Asia/Tokyo になる。 |
| AT-PRX-05 | PRX-05 プロキシ無しでは起動させない | ブラウザ | AC1: ON でプロキシ無しのプロファイルを開こうとすると拒否される（UI・API・ジョブのいずれでも）。 |
| AT-PRX-06 | PRX-06 ローカルアドレスは直結 | ブラウザ | AC1: プロキシ設定中でも `http://127.0.0.1:<port>` のページが開ける。 |
| AT-PRX-07 | PRX-07 プロキシ接続設定の画面（出口 IP 表示） | ブラウザ | AC1: [再確認] で 10 秒以内に出口 IP が更新される。 |
| AT-PRX-10 | PRX-10 Cookie/ブラウザ指紋の分離 | ブラウザ | AC1: 2 つのプロファイルで、指紋確認サイト（07 で指定）の結果が別になる。 |

### P2（35 件）

| テスト | 機能 | 層 | 確かめること |
|---|---|---|---|
| AT-PST-02 | PST-02 投稿済みの印と「未投稿のみ」 | E2E | AC1: 投稿直後にそのアカウントの印が緑になる。<br>AC2: 日付が変わると灰になる。 |
| AT-PST-03 | PST-03 通信方式（ブラウザで表示 / 裏で実行） | E2E | AC1: 裏方式で、ブラウザのウィンドウが出ずに投稿される。<br>AC2: 裏方式で起動したブラウザは、終了後 10 秒以内に閉じる。 |
| AT-PST-04 | PST-04 投稿種類（ポスト / リプ / コミュニティ） | E2E | AC1: 返信先 URL に対する返信が、そのスレッドにつながって投稿される。<br>AC2: 未参加コミュニティでは失敗し、理由が出る。 |
| AT-PST-05 | PST-05 実行間隔と並列数 | E2E | AC1: 同じアカウントの投稿が `write_gap_per_account_s` の下限より短い間隔で実行されない。<br>AC2: 並列 2 のとき、同時に動くアカウントは 2 つまで。 |
| AT-PST-06 | PST-06 スピン記法 | 結合 | AC1: `{A／B}{1／2}` の組合せ数が 4、例に 4 種が現れる。<br>AC2: 括弧の閉じ忘れで、位置付きのエラーになる。 |
| AT-PST-07 | PST-07 画像・動画添付 | E2E | AC1: 画像 4 枚の投稿が、順番どおりに表示される。<br>AC2: 動画 1 本の投稿が、処理完了後に送信される。<br>AC3: 画像と動画を混ぜると確認前に止められる。 |
| AT-PST-08 | PST-08 投票 | E2E | AC1: 3 択・1 日の投票が作られる。<br>AC2: 画像を付けた状態では投票ボタンが無効。 |
| AT-PST-09 | PST-09 投稿ごとにテンプレから | E2E | AC1: 10 件のグループで 10 回抽選すると、全部が 1 回ずつ使われる。<br>AC2: 他アカウントで 24 時間以内に使った本文は選ばれない。 |
| AT-PST-10 | PST-10 画像ライブラリからランダム添付 | E2E | AC1: 同じアカウントで繰り返すと、使っていない画像から順に使われる。<br>AC2: 直接添付があるときはライブラリから付けない。 |
| AT-PST-11 | PST-11 スレッド（続けて自分でリプ） | E2E | AC1: 3 件のスレッドが、指定の時間差でつながって投稿される。<br>AC2: 2 件目が失敗すると 3 件目は投稿されない。 |
| AT-PST-13 | PST-13 詳細設定（予約日時・予約方式） | E2E | AC1: X の予約を選ぶと投票などが選べない。<br>AC2: 過去の日時は確認前に止められる。 |
| AT-PST-14 | PST-14 入力内容の確認 | 結合 | AC1: 確認画面の本文と実際の投稿の本文が一致する。<br>AC2: 失敗時、結果欄に理由が出る。 |
| AT-PST-15 | PST-15 最後の投稿の記録 | E2E | AC1: 投稿後に、時刻と本文の先頭が表示される。 |
| AT-PST-17 | PST-17 ポスト作成の「投稿テンプレ」呼出 | E2E | AC1: 選んだテンプレの本文（画像付きなら画像も）が入る。 |
| AT-SCH-01 | SCH-01 X の予約（X 純正予約） | E2E | AC1: 登録後、X の予約一覧（SCH-05）に同じ本文・時刻で出る。<br>AC2: アプリを終了していても、予約時刻に投稿される。 |
| AT-SCH-02 | SCH-02 このアプリの予約（ローカル予約） | E2E | AC1: 予約時刻から 1 分以内に投稿が始まる（アプリ起動中・PC 起動中）。<br>AC2: アプリ停止中に時刻を過ぎ、6 時間以内に起動すると、起動後に投稿される。 |
| AT-SCH-03 | SCH-03 予約一覧 UI | E2E | AC1: 失敗した予約に、理由と対処のリンクが出る。 |
| AT-SCH-04 | SCH-04 X の予約の履歴・更新・まとめて取消 | E2E | AC1: X のアプリで消した予約が、照合後に `missing` になる。<br>AC2: 3 件選んで取消すと、X 側からも消える。<br>AC3: 「この一覧から消す」は X 側を変えない。 |
| AT-SCH-05 | SCH-05 X にある予約を直接確認 | E2E | AC1: X の公式アプリで作った予約も一覧に出る。<br>AC2: 「すべて取消」は 2 回目の確認で `DELETE` と入れないと実行されない。 |
| AT-SCH-06 | SCH-06 このアプリの予約の履歴と取消 | E2E | AC1: スレッドの親を取り消すと、続きも取り消される。<br>AC2: 実行中の予約は取消できず、理由が出る。 |
| AT-SCH-07 | SCH-07 予約のスリープ抑止 | Win | AC1: 予約がある間は `powercfg /requests` に本アプリが出る。<br>AC2: 予約が無くなると出なくなる。 |
| AT-SCH-08 | SCH-08 定時ランダム投稿（ルール） | E2E | AC1: 毎日 08:30 ±10 分のルールで、3 日間、毎日その範囲内に 1 件投稿される。<br>AC2: 複製したルールは停止状態で作られる。<br>AC3: ルールを停止・削除すると、未来の予定（X の予約を含む）が取り消される。 |
| AT-SCH-09 | SCH-09 定時ランダム投稿: 投稿内容ソース | E2E | AC1: テンプレのグループ 2 つを指定すると、両方から選ばれる。<br>AC2: 指定アカウントのソースは、注意に同意するまで選べない。 |
| AT-SCH-10 | SCH-10 定時ランダム投稿: 時刻指定 | 結合 | AC1: 曜日別で土曜だけ 2 回の設定が、プレビューどおりに作られる。<br>AC2: 毎時 2 枠・最低 20 分で、同じ時間内の 2 件が 20 分以上離れる。 |
| AT-SCH-11 | SCH-11 定時ランダム投稿: 同じ文は N 時間空ける | 結合 | AC1: テンプレ 2 件・N=24・1 日 3 回のとき、3 回目は飛ばされ通知が出る。 |
| AT-SCH-12 | SCH-12 定時ランダム投稿: 予約方式と投稿先 | E2E | AC1: X の予約・3 日先の設定で、3 日分の予約が X 側に入る。<br>AC2: ルールを削除すると、X 側の未来の予約も消える。 |
| AT-SCH-13 | SCH-13 投稿テンプレ管理 | 結合 | AC1: グループを消すとき「未分類へ」を選ぶと、テンプレが未分類に残る。<br>AC2: 画像付きテンプレの画像は、元ファイルを消しても使える（アプリ内コピー）。 |
| AT-SCH-14 | SCH-14 テンプレ一括登録 | 結合 | AC1: 空行区切りの 30 件が 30 件登録され、既存と同じ文は飛ばされる。<br>AC2: `{A／B}{C／D}` の展開で 4 件になる。 |
| AT-SCH-15 | SCH-15 テンプレ書き出し・読み込み | 結合 | AC1: 書き出した ZIP を別環境で読み込むと、画像付きで同じテンプレができる。<br>AC2: 読み込みで既存のテンプレは消えない。 |
| AT-SCH-16 | SCH-16 テンプレ一括選択操作 | 結合 | AC1: 20 件を選んで別グループへ移動できる。<br>AC2: 予約で使用中のテンプレを削除しても、確定済みの予約本文は変わらない（予約は確定時に本文を持つ）。 |
| AT-SCH-17 | SCH-17 画像ライブラリ | 結合 | AC1: フォルダ取り込みで 100 枚が取り込まれ、同じ画像は 1 つにまとまる。<br>AC2: 予約で使用中の画像を消そうとすると警告が出る。 |
| AT-SCH-20 | SCH-20 予約の失敗リトライ / 遅延ルール | E2E | AC1: 予約時刻の 5 時間後に起動すると投稿される。<br>AC2: 7 時間後に起動すると `expired` になり通知が出る。 |
| AT-ACT-05 | ACT-05 ジョブの共通パラメータ | 結合 | AC1: 並列 1・待ち 5〜10 秒にすると、そのとおりに動く（ログの時刻で確認）。<br>AC2: 終了後にブラウザが自動で閉じる（借用したブラウザは閉じない）。 |
| AT-ACT-06 | ACT-06 進み具合パネル | 結合 | AC1: 進み具合が 1 秒以内に更新される。<br>AC2: [中止] で未着手のジョブが `canceled` になり、実行中は今の 1 件を終えて止まる。 |
| AT-SEC-10 | SEC-10 同じアカウントで複数ジョブを同時に動かさない・待ち時間の既定を推奨 | 結合 | AC1: 同じアカウントのジョブを 2 つ入れると、2 つ目は 1 つ目の終了後に始まる。<br>AC2: 既定より短い待ちを入れると注意が出る。 |

### P3（28 件）

| テスト | 機能 | 層 | 確かめること |
|---|---|---|---|
| AT-UI-14 | UI-14 X の表示言語を日本語に | E2E | AC1: 英語表示のアカウントが、実行後に日本語表示になる。 |
| AT-SRC-01 | SRC-01 ポスト収集 | E2E | AC1: キーワード・3 ページで、最大約 60 件が一覧に出る。<br>AC2: 存在しない @ は「見つからない」と表示され、他の @ は集まる。<br>AC3: ホームとリストで集められる。 |
| AT-SRC-02 | SRC-02 絞り込み | 結合 | AC1: インプ ≥ 1000 にすると、1000 未満が消える。<br>AC2: リプ除外で返信が消える。 |
| AT-SRC-03 | SRC-03 並び順 | 結合 | AC1: 伸び順で、1 時間あたりインプが大きい順に並ぶ。 |
| AT-SRC-04 | SRC-04 自動検索と新着通知 | E2E | AC1: 30 分おきに自動で実行される（ジョブの履歴で確認）。<br>AC2: 新着があったときだけ通知が出る。<br>AC3: ホーム条件では自動の選択肢が無効。 |
| AT-SRC-07 | SRC-07 一覧からの個別操作 | E2E | AC1: 選んだアカウントで、その 1 件にいいねされる。<br>AC2: 複数選択時に、反応・リプのメニューが出ない。<br>AC3: 一覧から消した投稿は、次の検索でも表示されない。 |
| AT-SRC-08 | SRC-08 検索条件のまとめて操作 | 結合 | AC1: 3 条件の読み取りアカウントを一度に変えられる。<br>AC2: 「全部止める」で自動の検索が止まり、再開で戻る。 |
| AT-ACT-04 | ACT-04 鍵の付け外し | E2E | AC1: 鍵をかけると、X 情報更新で `x_accounts.is_protected=1` になる。<br>AC2: パスワードを求められたら止まり、利用者に知らせる。 |
| AT-ACT-09 | ACT-09 X 情報更新 | E2E | AC1: X 側で名前を変えた後、更新すると一覧の名前が変わる。<br>AC2: 凍結されたアカウントは「凍結」になる。 |
| AT-MON-01 | MON-01 シャドウバン判定（4 種） | E2E | AC1: 問題の無いアカウントで 4 項目が「問題なし」、総合が「問題なし」になる。<br>AC2: 投稿が 0 件のアカウントは、サーチバンが「判定不能」になる。<br>AC3: 結果に検査用アカウントと時刻（JST）が出る。 |
| AT-MON-02 | MON-02 判定の実行方式 | E2E | AC1: 判定中にブラウザのウィンドウが出ない。<br>AC2: 対象と同じアカウントを検査用にできない。 |
| AT-MON-03 | MON-03 判定の入口 | E2E | AC1: 一覧の行のボタンから、そのアカウントの判定が始まる。 |
| AT-MON-04 | MON-04 未登録アカウントの判定 | 結合 | AC1: 未登録の @ を入れると判定され、履歴に残る（`profile_id` は空）。 |
| AT-MON-05 | MON-05 判定の根拠・スコア・改善ヒント・対象ポスト | E2E | AC1: 通信内訳に、どの検索で何件見つかったかが出る。<br>AC2: 対象ポストのリンクから X の投稿が開く。 |
| AT-MON-06 | MON-06 判定の自動実行 | E2E | AC1: 1 日ごとにすると、毎日 1 回全アカウントが判定される。<br>AC2: 「問題なし」→「制限の疑い」で通知が出る。 |
| AT-MON-07 | MON-07 シャドウバン一覧 | E2E | AC1: 判定していないアカウントだけを、まとめて判定できる。 |
| AT-MON-08 | MON-08 話題落ちチェック | E2E | AC1: 話題に載っている投稿で「話題に掲載（N 位）」が出る。<br>AC2: 語が空のとき、ハッシュタグが語に使われる。<br>AC3: 消えた投稿は「判定不能」になる。 |
| AT-MON-09 | MON-09 インプ達成通知 | E2E | AC1: 目標に届いた後、10 分以内に通知が出る。<br>AC2: 登録時にすでに届いていれば、すぐ達成になる。 |
| AT-MON-10 | MON-10 アカウント状態の自動検知 | E2E | AC1: ログアウトしたアカウントが、次の操作か定期確認で「要再ログイン」になる。<br>AC2: 状態が変わると通知が 1 回だけ出る（同じ状態が続いても繰り返さない）。 |
| AT-MON-11 | MON-11 プロキシ死活監視 | E2E | AC1: 止めたプロキシが、間隔内に「死」になり通知が出る。<br>AC2: 戻すと回復通知が出る。 |
| AT-ANA-01 | ANA-01 投稿成果の記録 | E2E | AC1: 投稿から 72 時間後までに 6 回の記録がある。<br>AC2: アプリが止まっていて節目を逃した分は、猶予内なら起動後に記録、過ぎたら飛ばす。 |
| AT-ANA-02 | ANA-02 伸び（直近 48 時間） | 結合 | AC1: 48 時間より前の投稿は出ない。<br>AC2: 伸び速度の順に並べ替えられる。 |
| AT-ANA-03 | ANA-03 反応の推移 | 結合 | AC1: 期間を変えるとグラフが変わる。 |
| AT-ANA-04 | ANA-04 時間帯別 | 結合 | AC1: 時刻は JST で集計される。 |
| AT-ANA-05 | ANA-05 フォロワー推移 | 結合 | AC1: 1 日 1 点以上の推移が表示される。 |
| AT-ANA-06 | ANA-06 複数アカウント横断表示 | 結合 | AC1: グループを選ぶと、そのグループの合計とアカウント別が出る。 |
| AT-ANA-07 | ANA-07 今すぐ取得 | E2E | AC1: 取得後、X のアプリから出した投稿も一覧に出る。 |
| AT-ADM-06 | ADM-06 Discord 通知 | E2E | AC1: テスト送信が Discord に届く。<br>AC2: プロキシが落ちると Discord に届く。<br>AC3: Webhook URL がログや設定の書き出しに平文で出ない。 |

### P4（25 件）

| テスト | 機能 | 層 | 確かめること |
|---|---|---|---|
| AT-PLT-01 | PLT-01 Windows 個人用ビルド | Win | AC1: Python が入っていない Windows 11 で、フォルダをコピーして起動できる。<br>AC2: 管理者権限なしで起動・ブラウザ取得ができる。<br>AC3: 「ログイン時に起動」を ON にすると、再ログイン後にトレイに出る。 |
| AT-UI-04 | UI-04 コマンドパレット | UI | AC1: Ctrl+K で開き、`alp` で @alpha が出て Enter で開く。<br>AC2: ↑↓ で選べて Esc で閉じる。 |
| AT-UI-05 | UI-05 コンパニオンバー（X ページ内の操作バーの代わり） | E2E | AC1: ブラウザを動かすとバーがついてくる（1 秒以内）。<br>AC2: X の投稿ページで [⤓ 保存] を押すと、その投稿のメディアが保存される。<br>AC3: ページの DOM にアプリ由来の要素が増えない（開発者ツールで確認）。 |
| AT-UI-06 | UI-06 投稿元（via）表示 | E2E | AC1: 見えている投稿の via が一覧に出る。<br>AC2: 15 分に 180 件を超えると「あと N 分」と出て止まる。 |
| AT-UI-07 | UI-07 画像・動画の保存 | E2E | AC1: 画像 4 枚の投稿で、4 ファイルが原寸で保存される。<br>AC2: もう一度保存すると、すべて「飛ばした」になる。<br>AC3: 動画は複数画質のうち最高の mp4 が保存される。 |
| AT-UI-08 | UI-08 保存先設定 | UI | AC1: フォルダ分け ON で `…\XAM\<handle>\` に保存される。 |
| AT-UI-09 | UI-09 外観（ライト / ダーク） | UI | AC1: 切り替えがすぐ反映され、再起動後も保たれる。 |
| AT-UI-10 | UI-10 UI スタイル切替 | UI | AC1: 切り替えると、全画面の色と角の丸みが変わる。 |
| AT-UI-13 | UI-13 設定内検索 | UI | AC1: 「同時」で「同時に開けるブラウザ数」が見つかる。<br>AC2: 該当なしなら「見つかりません」。 |
| AT-PST-16 | PST-16 AI カード（作成・言い換え） | 結合（AI 実API） | AC1: 本文ありで 3 件の言い換えが出て、選ぶと本文が置き換わる。<br>AC2: 接続が無いと設定へ案内される。 |
| AT-ANA-10 | ANA-10 AI 分析要約 | 結合（AI 実API） | AC1: 要約が 1 分以内に出る。<br>AC2: 送った内容（`ai_generations.request_json`）に秘密が含まれない。 |
| AT-AI-01 | AI-01 AI の接続（Claude / OpenAI） | 結合（AI 実API） | AC1: 正しいキーでテストが成功し、違うキーで失敗する。<br>AC2: キーは画面・ログ・書き出しに平文で出ない（下 4 文字だけ表示）。 |
| AT-AI-02 | AI-02 AI モデル選択 | 結合（AI 実API） | AC1: 接続後、モデルの一覧が出て選べる。<br>AC2: 1 時間以内の再表示は API を呼ばない。 |
| AT-AI-03 | AI-03 投稿文のまとめ生成 | 結合（AI 実API） | AC1: 10 件指示で 10 件出る。<br>AC2: 6 件選んで登録すると、指定グループに 6 件増える。 |
| AT-AI-04 | AI-04 共通の指示 | 結合（AI 実API） | AC1: NG 語を指示すると、生成結果にその語が含まれにくくなる（目視で 10 件確認）。 |
| AT-AI-05 | AI-05 返信案・DM 文面・bio・リライト | 結合（AI 実API） | AC1: 投稿 URL から返信案が 3 件出る。<br>AC2: DM 文面のタブに送信ボタンが無い。 |
| AT-AI-06 | AI-06 AI の利用料は自分の負担 | 結合（AI 実API） | AC1: 上限を超えると生成ボタンが止まり、理由が出る。 |
| AT-PRX-08 | PRX-08 拡張機能の取り込み（Firefox アドオン） | ブラウザ | AC1: .xpi を取り込み、次の起動でアドオンが動いている（`about:addons` で確認）。<br>AC2: 「全プロファイル」を ON にすると、新しいプロファイルでも読み込まれる。 |
| AT-ADM-01 | ADM-01 管理画面（一覧形式） | UI | AC1: すべてのページにナビから 1 クリックで行ける。 |
| AT-ADM-03 | ADM-03 ログページ | 結合 | AC1: レベル ERROR で絞ると ERROR だけになる。<br>AC2: 書き出した ZIP にトークン・Cookie・メールアドレスが平文で含まれない。 |
| AT-ADM-07 | ADM-07 ローカル API の設定 | 結合 | AC1: OFF にすると 39200 に接続できない。<br>AC2: トークンを作り直すと古いトークンは 401 になる。<br>AC3: 待ち受けアドレスを `0.0.0.0` にできない。 |
| AT-ADM-08 | ADM-08 設定ページ一覧 | UI | AC1: 変更は保存ボタン無しで反映され、再起動後も保たれる。 |
| AT-API-01 | API-01 ローカル REST API | 結合 | AC1: 05 の全エンドポイントが OpenAPI（`/docs`）に出る。<br>AC2: トークン無しは 401。 |
| AT-API-02 | API-02 MCP サーバー | 結合 | AC1: MCP クライアントから `xam_list_accounts` が使える。<br>AC2: `xam_schedule_create` で作った予約が S-11 に出る。 |
| AT-SEC-05 | SEC-05 診断ログの伏せ字化 | 結合 | AC1: テスト用のログ（全種類の秘密を含む）を書き出すと、全部が伏せ字になる。<br>AC2: 普通の文章（日本語の本文、URL のパス）は消えない。 |

合計: 受入テスト 138 件、確認項目（AC）270 個。



---

<!-- 08-traceability.md -->

# 08 トレーサビリティ（機能 → 設計 → WBS → テスト）

作成日: 2026-11-29（JST）／ 生成: `datasrc/trace.py`（手で書き換えない）

## 1. 結果

- 全 241 機能のうち **対象 138 件**（P0 3／P1 47／P2 35／P3 28／P4 25）、対象外 103 件（P5 73／P6 19／P7 11）。
- 対象の全件に、設計の節（03）・P0〜P4 の WBS 末端・受入テスト（07 付録 A）がある。**未対応 0**（スクリプトで確認）。
- 受入テストの確認項目（AC）は合計 270 個。
- WBS の「フェーズ」は工数の計画上の割り当てで、設計の章（03-P0〜P4）と一致しない行がある（例: 共通部品の WBS が先のフェーズに入っている）。下の表の WBS 列は、その機能に対応する P0〜P4 の末端すべて。

## 2. 対象の機能（138 件）

### P0（3 件）

| 機能ID | 機能 | 設計 | WBS（P0〜P4 の末端） | 受入テスト |
|---|---|---|---|---|
| PRF-34 | プロファイルデータ保存先の指定 | 03-features-P0.md § PRF-34 | 2.5.1（P0） | AT-PRF-34（AC 3） |
| SEC-01 | Xパスワード・閲覧内容・DMをサーバーに送らない設計 | 03-features-P0.md § SEC-01 | 2.5.2（P0）, 20.1（P4） | AT-SEC-01（AC 3） |
| SEC-09 | AIキー・ログイン情報のOS安全保管 | 03-features-P0.md § SEC-09 | 2.5.2（P0）, 20.1（P4） | AT-SEC-09（AC 4） |

### P1（47 件）

| 機能ID | 機能 | 設計 | WBS（P0〜P4 の末端） | 受入テスト |
|---|---|---|---|---|
| PLT-11 | アプリ内ブラウザ表示方式切替 | 03-features-P1.md § PLT-11 | 2.7.4（P1）, 3.1.2（P1） | AT-PLT-11（AC 3） |
| PLT-12 | トレイ常駐・OSログイン時自動起動 | 03-features-P1.md § PLT-12 | 3.1.2（P1） | AT-PLT-12（AC 3） |
| PRF-01 | アカウント別独立ブラウザ環境 | 03-features-P1.md § PRF-01 | 3.1.1（P1） | AT-PRF-01（AC 2） |
| PRF-02 | Chrome埋め込みブラウザ | 03-features-P1.md § PRF-02 | 3.1.2（P1） | AT-PRF-02（AC 2） |
| PRF-03 | タブ操作 | 03-features-P1.md § PRF-03 | 3.1.3（P1） | AT-PRF-03（AC 2） |
| PRF-04 | アカウントを別ウィンドウで開く | 03-features-P1.md § PRF-04 | 3.1.2（P1） | AT-PRF-04（AC 2） |
| PRF-05 | 新規プロファイル作成 | 03-features-P1.md § PRF-05 | 3.2.1（P1） | AT-PRF-05（AC 3） |
| PRF-06 | 一括インポート（JSON/CSV） | 03-features-P1.md § PRF-06 | 3.2.2（P1） | AT-PRF-06（AC 3） |
| PRF-07 | 一括インポート時のグループ/プロキシ自動割当 | 03-features-P1.md § PRF-07 | 3.2.3（P1） | AT-PRF-07（AC 2） |
| PRF-08 | プロファイル編集 | 03-features-P1.md § PRF-08 | 3.2.1（P1） | AT-PRF-08（AC 2） |
| PRF-10 | フォルダー›グループ›アカウント階層 | 03-features-P1.md § PRF-10 | 3.3.1（P1） | AT-PRF-10（AC 2） |
| PRF-11 | アカウント並べ替え・並び順固定 | 03-features-P1.md § PRF-11 | 3.3.1（P1） | AT-PRF-11（AC 2） |
| PRF-12 | サイドバー一覧の検索 | 03-features-P1.md § PRF-12 | 3.3.2（P1） | AT-PRF-12（AC 2） |
| PRF-13 | サイドバーのメニュー | 03-features-P1.md § PRF-13 | 3.3.2（P1） | AT-PRF-13（AC 2） |
| PRF-14 | アカウント詳細 | 03-features-P1.md § PRF-14 | 3.3.3（P1） | AT-PRF-14（AC 2） |
| PRF-15 | アカウント状態アイコン | 03-features-P1.md § PRF-15 | 2.4.7（P1）, 2.4.8（P1）, 3.3.3（P1）, 9.4（P3） | AT-PRF-15（AC 2） |
| PRF-16 | auth_tokenログイン／自動ログイン | 03-features-P1.md § PRF-16 | 2.4.2（P1）, 3.3.4（P1） | AT-PRF-16（AC 3） |
| PRF-17 | X情報の取得（フォロワー数等） | 03-features-P1.md § PRF-17 | 3.3.3（P1） | AT-PRF-17（AC 2） |
| PRF-18 | プロファイル一覧（管理画面） | 03-features-P1.md § PRF-18 | 3.3.5（P1） | AT-PRF-18（AC 2） |
| PRF-19 | プロファイル一括操作 | 03-features-P1.md § PRF-19 | 3.3.5（P1） | AT-PRF-19（AC 2） |
| PRF-20 | フォロワー数の一括取得 | 03-features-P1.md § PRF-20 | 2.4.4（P1）, 3.3.6（P1） | AT-PRF-20（AC 3） |
| PRF-21 | プロキシ一括変更 | 03-features-P1.md § PRF-21 | 3.3.5（P1） | AT-PRF-21（AC 2） |
| PRF-22 | Cookie一括書き出し | 03-features-P1.md § PRF-22 | 3.3.5（P1） | AT-PRF-22（AC 2） |
| PRF-23 | プロファイル並べ替え（管理画面） | 03-features-P1.md § PRF-23 | 3.3.1（P1） | AT-PRF-23（AC 2） |
| PRF-24 | ゴミ箱（復元7日） | 03-features-P1.md § PRF-24 | 3.2.5（P1） | AT-PRF-24（AC 3） |
| PRF-26 | セッション切れ表示 | 03-features-P1.md § PRF-26 | 2.4.2（P1）, 2.4.7（P1）, 3.3.3（P1）, 9.4（P3） | AT-PRF-26（AC 2） |
| PRF-27 | Cookie/セッションの保存・復元 | 03-features-P1.md § PRF-27 | 2.4.2（P1）, 3.1.1（P1） | AT-PRF-27（AC 2） |
| PRF-28 | 起動時に前回のアカウントを開く | 03-features-P1.md § PRF-28 | 3.1.4（P1） | AT-PRF-28（AC 2） |
| PRF-29 | 同時起動数の上限 | 03-features-P1.md § PRF-29 | 2.4.1（P1）, 3.1.4（P1） | AT-PRF-29（AC 2） |
| PRF-30 | 軽量化（バックグラウンドタブ停止、音声） | 03-features-P1.md § PRF-30 | 3.1.4（P1） | AT-PRF-30（AC 2） |
| PRF-31 | Chromeの UI を出さない／リンクを別タブで開く | 03-features-P1.md § PRF-31 | 3.1.2（P1） | AT-PRF-31（AC 2） |
| PRF-32 | 広告ブロック | 03-features-P1.md § PRF-32 | 3.1.1（P1） | AT-PRF-32（AC 2） |
| PRF-33 | 新規プロファイルの既定値 | 03-features-P1.md § PRF-33 | 3.2.1（P1） | AT-PRF-33（AC 2） |
| PRF-35 | ダイアログ前面表示 | 03-features-P1.md § PRF-35 | 3.1.4（P1） | AT-PRF-35（AC 1） |
| UI-01 | メイン画面レイアウト | 03-features-P1.md § UI-01 | 4.1.1（P1） | AT-UI-01（AC 2） |
| UI-02 | 上部バー | 03-features-P1.md § UI-02 | 4.1.1（P1） | AT-UI-02（AC 1） |
| UI-03 | ツールメニュー | 03-features-P1.md § UI-03 | 4.1.1（P1） | AT-UI-03（AC 1） |
| UI-11 | トースト通知・左下ログ表示 | 03-features-P1.md § UI-11 | 2.6.1（P1） | AT-UI-11（AC 2） |
| UI-12 | OS通知 | 03-features-P1.md § UI-12 | 2.6.1（P1） | AT-UI-12（AC 2） |
| PRX-01 | プロキシ設定（プロファイル毎） | 03-features-P1.md § PRX-01 | 12.1（P1） | AT-PRX-01（AC 2） |
| PRX-02 | プロキシ一覧・疎通確認 | 03-features-P1.md § PRX-02 | 12.1（P1） | AT-PRX-02（AC 2） |
| PRX-03 | 空きプロキシ一括割当 | 03-features-P1.md § PRX-03 | 12.2（P1） | AT-PRX-03（AC 1） |
| PRX-04 | プロキシから地域・タイムゾーン自動設定 | 03-features-P1.md § PRX-04 | 12.1（P1）, 12.2（P1） | AT-PRX-04（AC 1） |
| PRX-05 | プロキシ無しでは起動させない | 03-features-P1.md § PRX-05 | 12.2（P1） | AT-PRX-05（AC 1） |
| PRX-06 | ローカルアドレスは直結 | 03-features-P1.md § PRX-06 | 12.2（P1） | AT-PRX-06（AC 1） |
| PRX-07 | プロキシ接続設定の画面（出口IP表示） | 03-features-P1.md § PRX-07 | 12.1（P1） | AT-PRX-07（AC 1） |
| PRX-10 | Cookie/ブラウザ指紋の分離 | 03-features-P1.md § PRX-10 | 3.1.1（P1） | AT-PRX-10（AC 1） |

### P2（35 件）

| 機能ID | 機能 | 設計 | WBS（P0〜P4 の末端） | 受入テスト |
|---|---|---|---|---|
| PST-02 | 投稿済みの印と「未投稿のみ」 | 03-features-P2.md § PST-02 | 5.1.1（P2） | AT-PST-02（AC 2） |
| PST-03 | 通信方式（ブラウザ方式/API方式） | 03-features-P2.md § PST-03 | 1.4.1（P0）, 2.4.3（P1）, 2.4.4（P1）, 5.2（P2） | AT-PST-03（AC 2） |
| PST-04 | 投稿種類（ポスト/リプ/コミュニティ） | 03-features-P2.md § PST-04 | 5.3（P2） | AT-PST-04（AC 2） |
| PST-05 | 実行間隔と並列数 | 03-features-P2.md § PST-05 | 2.4.9（P2）, 5.2（P2） | AT-PST-05（AC 2） |
| PST-06 | スピン記法 | 03-features-P2.md § PST-06 | 5.4（P2） | AT-PST-06（AC 2） |
| PST-07 | 画像・動画添付 | 03-features-P2.md § PST-07 | 5.5（P2） | AT-PST-07（AC 3） |
| PST-08 | 投票 | 03-features-P2.md § PST-08 | 5.5（P2） | AT-PST-08（AC 2） |
| PST-09 | 投稿ごとにテンプレから | 03-features-P2.md § PST-09 | 5.6（P2） | AT-PST-09（AC 2） |
| PST-10 | 画像ライブラリからランダム添付 | 03-features-P2.md § PST-10 | 5.6（P2） | AT-PST-10（AC 2） |
| PST-11 | スレッド（続けて自分でリプ） | 03-features-P2.md § PST-11 | 5.7（P2） | AT-PST-11（AC 2） |
| PST-13 | 詳細設定（予約日時・予約方式） | 03-features-P2.md § PST-13 | 5.2（P2） | AT-PST-13（AC 2） |
| PST-14 | 入力内容の確認 | 03-features-P2.md § PST-14 | 5.9（P2） | AT-PST-14（AC 2） |
| PST-15 | 最後の投稿の記録 | 03-features-P2.md § PST-15 | 5.1.1（P2） | AT-PST-15（AC 1） |
| PST-17 | ポスト作成の「投稿テンプレ」呼出 | 03-features-P2.md § PST-17 | 5.6（P2） | AT-PST-17（AC 1） |
| SCH-01 | X純正予約 | 03-features-P2.md § SCH-01 | 6.1（P2） | AT-SCH-01（AC 2） |
| SCH-02 | XDeck予約 | 03-features-P2.md § SCH-02 | 6.2（P2） | AT-SCH-02（AC 2） |
| SCH-03 | 予約一覧UI（アイコン・名前・ID付き） | 03-features-P2.md § SCH-03 | 6.3（P2） | AT-SCH-03（AC 1） |
| SCH-04 | X純正予約の履歴・更新・まとめて取消 | 03-features-P2.md § SCH-04 | 6.1（P2） | AT-SCH-04（AC 3） |
| SCH-05 | Xにある予約を直接確認 | 03-features-P2.md § SCH-05 | 6.1（P2） | AT-SCH-05（AC 2） |
| SCH-06 | XDeck予約の履歴と取消 | 03-features-P2.md § SCH-06 | 6.2（P2） | AT-SCH-06（AC 2） |
| SCH-07 | 予約のスリープ抑止 | 03-features-P2.md § SCH-07 | 6.2（P2） | AT-SCH-07（AC 2） |
| SCH-08 | 定時ランダム投稿（ルール） | 03-features-P2.md § SCH-08 | 6.4（P2） | AT-SCH-08（AC 3） |
| SCH-09 | 定時ランダム投稿: 投稿内容ソース | 03-features-P2.md § SCH-09 | 6.4（P2） | AT-SCH-09（AC 2） |
| SCH-10 | 定時ランダム投稿: 時刻指定 | 03-features-P2.md § SCH-10 | 6.4（P2） | AT-SCH-10（AC 2） |
| SCH-11 | 定時ランダム投稿: 同じ文はN時間空ける | 03-features-P2.md § SCH-11 | 6.4（P2） | AT-SCH-11（AC 1） |
| SCH-12 | 定時ランダム投稿: 予約方式と投稿先 | 03-features-P2.md § SCH-12 | 6.4（P2） | AT-SCH-12（AC 2） |
| SCH-13 | 投稿テンプレ管理 | 03-features-P2.md § SCH-13 | 6.5（P2） | AT-SCH-13（AC 2） |
| SCH-14 | テンプレ一括登録 | 03-features-P2.md § SCH-14 | 6.5（P2） | AT-SCH-14（AC 2） |
| SCH-15 | テンプレ書き出し・読み込み | 03-features-P2.md § SCH-15 | 6.5（P2） | AT-SCH-15（AC 2） |
| SCH-16 | テンプレ一括選択操作 | 03-features-P2.md § SCH-16 | 6.5（P2） | AT-SCH-16（AC 2） |
| SCH-17 | 画像ライブラリ | 03-features-P2.md § SCH-17 | 6.5（P2） | AT-SCH-17（AC 2） |
| SCH-20 | 予約の失敗リトライ/遅延ルール | 03-features-P2.md § SCH-20 | 2.4.6（P2）, 6.2（P2） | AT-SCH-20（AC 2） |
| ACT-05 | 一括系の共通パラメータ | 03-features-P2.md § ACT-05 | 2.4.1（P1）, 2.4.6（P2）, 2.4.9（P2） | AT-ACT-05（AC 2） |
| ACT-06 | 進み具合パネル | 03-features-P2.md § ACT-06 | 2.4.9（P2） | AT-ACT-06（AC 2） |
| SEC-10 | 同アカウントで複数ジョブを同時実行しない・待ち時間は既定のまま推奨 | 03-features-P2.md § SEC-10 | 1.3.1（P0）, 2.4.6（P2）, 20.3（P2） | AT-SEC-10（AC 2） |

### P3（28 件）

| 機能ID | 機能 | 設計 | WBS（P0〜P4 の末端） | 受入テスト |
|---|---|---|---|---|
| UI-14 | Xの表示言語を日本語に | 03-features-P3.md § UI-14 | 2.4.3（P1）, 4.2.1（P4）, 8.5（P3） | AT-UI-14（AC 1） |
| SRC-01 | ポスト収集 | 03-features-P3.md § SRC-01 | 7.1（P3） | AT-SRC-01（AC 3） |
| SRC-02 | 絞り込み | 03-features-P3.md § SRC-02 | 7.2（P3） | AT-SRC-02（AC 2） |
| SRC-03 | 並び順 | 03-features-P3.md § SRC-03 | 7.2（P3） | AT-SRC-03（AC 1） |
| SRC-04 | 自動検索と新着通知 | 03-features-P3.md § SRC-04 | 7.3（P3） | AT-SRC-04（AC 3） |
| SRC-07 | 一覧からの個別操作 | 03-features-P3.md § SRC-07 | 7.5（P3） | AT-SRC-07（AC 3） |
| SRC-08 | 検索条件のまとめて操作 | 03-features-P3.md § SRC-08 | 7.5（P3） | AT-SRC-08（AC 2） |
| ACT-04 | 鍵の付け外し | 03-features-P3.md § ACT-04 | 2.4.3（P1）, 8.5（P3） | AT-ACT-04（AC 2） |
| ACT-09 | X情報更新 | 03-features-P3.md § ACT-09 | 2.4.8（P1）, 8.5（P3） | AT-ACT-09（AC 2） |
| MON-01 | シャドウバン判定（4種） | 03-features-P3.md § MON-01 | 9.1（P3） | AT-MON-01（AC 3） |
| MON-02 | 判定の実行方式 | 03-features-P3.md § MON-02 | 1.4.1（P0）, 2.4.4（P1）, 9.1（P3） | AT-MON-02（AC 2） |
| MON-03 | 判定の入口 | 03-features-P3.md § MON-03 | 9.1（P3） | AT-MON-03（AC 1） |
| MON-04 | 未登録アカウントの判定 | 03-features-P3.md § MON-04 | 9.1（P3） | AT-MON-04（AC 1） |
| MON-05 | 判定の根拠・スコア・改善ヒント・対象ポスト | 03-features-P3.md § MON-05 | 9.1（P3） | AT-MON-05（AC 2） |
| MON-06 | 判定の自動実行 | 03-features-P3.md § MON-06 | 9.1（P3） | AT-MON-06（AC 2） |
| MON-07 | シャドウバン一覧 | 03-features-P3.md § MON-07 | 9.1（P3） | AT-MON-07（AC 1） |
| MON-08 | 話題落ちチェック | 03-features-P3.md § MON-08 | 9.2（P3） | AT-MON-08（AC 3） |
| MON-09 | インプ達成通知 | 03-features-P3.md § MON-09 | 9.3（P3） | AT-MON-09（AC 2） |
| MON-10 | アカウント状態の自動検知 | 03-features-P3.md § MON-10 | 2.4.7（P1）, 2.4.8（P1）, 9.4（P3） | AT-MON-10（AC 2） |
| MON-11 | プロキシ死活監視 | 03-features-P3.md § MON-11 | 9.5（P3） | AT-MON-11（AC 2） |
| ANA-01 | 投稿成果の記録 | 03-features-P3.md § ANA-01 | 10.1（P3） | AT-ANA-01（AC 2） |
| ANA-02 | 伸び（直近48時間） | 03-features-P3.md § ANA-02 | 10.2（P3） | AT-ANA-02（AC 2） |
| ANA-03 | 反応の推移 | 03-features-P3.md § ANA-03 | 10.2（P3） | AT-ANA-03（AC 1） |
| ANA-04 | 時間帯別 | 03-features-P3.md § ANA-04 | 10.2（P3） | AT-ANA-04（AC 1） |
| ANA-05 | フォロワー推移 | 03-features-P3.md § ANA-05 | 10.1（P3） | AT-ANA-05（AC 1） |
| ANA-06 | 複数アカウント横断表示 | 03-features-P3.md § ANA-06 | 10.2（P3） | AT-ANA-06（AC 1） |
| ANA-07 | 今すぐ取得 | 03-features-P3.md § ANA-07 | 10.1（P3） | AT-ANA-07（AC 1） |
| ADM-06 | Discord通知 | 03-features-P3.md § ADM-06 | 2.6.2（P3） | AT-ADM-06（AC 3） |

### P4（25 件）

| 機能ID | 機能 | 設計 | WBS（P0〜P4 の末端） | 受入テスト |
|---|---|---|---|---|
| PLT-01 | Windows版デスクトップアプリ | 03-features-P4.md § PLT-01 | 17.1（P4） | AT-PLT-01（AC 3） |
| UI-04 | コマンドパレット | 03-features-P4.md § UI-04 | 4.1.2（P4） | AT-UI-04（AC 2） |
| UI-05 | Xページ内の操作バー | 03-features-P4.md § UI-05 | 4.2.1（P4） | AT-UI-05（AC 3） |
| UI-06 | 投稿元(via)表示 | 03-features-P4.md § UI-06 | 4.2.2（P4） | AT-UI-06（AC 2） |
| UI-07 | 画像・動画の保存（⤓） | 03-features-P4.md § UI-07 | 4.2.3（P4） | AT-UI-07（AC 3） |
| UI-08 | 保存先設定 | 03-features-P4.md § UI-08 | 4.2.3（P4） | AT-UI-08（AC 1） |
| UI-09 | 外観（ライト/ダーク） | 03-features-P4.md § UI-09 | 4.3（P4） | AT-UI-09（AC 1） |
| UI-10 | UIスタイル切替 | 03-features-P4.md § UI-10 | 4.3（P4） | AT-UI-10（AC 1） |
| UI-13 | 設定内検索 | 03-features-P4.md § UI-13 | 4.3（P4） | AT-UI-13（AC 2） |
| PST-16 | AIカード（作成・言い換え） | 03-features-P4.md § PST-16 | 5.10（P4） | AT-PST-16（AC 2） |
| ANA-10 | AI分析要約 | 03-features-P4.md § ANA-10 | 10.4（P4） | AT-ANA-10（AC 2） |
| AI-01 | AI認証（Claude/OpenAI） | 03-features-P4.md § AI-01 | 11.1（P4） | AT-AI-01（AC 2） |
| AI-02 | AIモデル選択 | 03-features-P4.md § AI-02 | 11.1（P4） | AT-AI-02（AC 2） |
| AI-03 | 投稿文のまとめ生成 | 03-features-P4.md § AI-03 | 11.2（P4） | AT-AI-03（AC 2） |
| AI-04 | 共通の指示 | 03-features-P4.md § AI-04 | 11.2（P4） | AT-AI-04（AC 1） |
| AI-05 | 返信案・DM文面・bio生成・バズ投稿リライト | 03-features-P4.md § AI-05 | 11.3（P4） | AT-AI-05（AC 2） |
| AI-06 | AI利用料はユーザー負担 | 03-features-P4.md § AI-06 | 11.1（P4） | AT-AI-06（AC 1） |
| PRX-08 | Chrome拡張の取り込み | 03-features-P4.md § PRX-08 | 12.3（P4） | AT-PRX-08（AC 2） |
| ADM-01 | 管理画面（一覧形式） | 03-features-P4.md § ADM-01 | 14.1（P4） | AT-ADM-01（AC 1） |
| ADM-03 | ログページ | 03-features-P4.md § ADM-03 | 14.2（P4） | AT-ADM-03（AC 2） |
| ADM-07 | ローカルAPIの設定 | 03-features-P4.md § ADM-07 | 15.1（P4） | AT-ADM-07（AC 3） |
| ADM-08 | 設定ページ一覧 | 03-features-P4.md § ADM-08 | 14.1（P4）, 14.3（P4） | AT-ADM-08（AC 1） |
| API-01 | ローカルREST API | 03-features-P4.md § API-01 | 15.1（P4） | AT-API-01（AC 2） |
| API-02 | MCPサーバー（mcp/xdeck-local） | 03-features-P4.md § API-02 | 15.2（P4） | AT-API-02（AC 2） |
| SEC-05 | 診断ログの伏せ字化（端末側） | 03-features-P4.md § SEC-05 | 14.2（P4） | AT-SEC-05（AC 2） |

## 3. 対象外の機能（103 件）

作らない。設計にも入れない（P6 は 00 の 1.3 に注記だけ）。理由は `datasrc/scope.py`。

### P5 製品化（個人利用では不要）（73 件）

| 機能ID | 機能 | 理由 |
|---|---|---|
| PLT-08 | 自動更新（署名検証付き） | 製品化（自動更新・配信API）。個人版は手動更新 |
| PLT-09 | 強制更新（最低バージョン） | 製品化（自動更新・配信API）。個人版は手動更新 |
| PLT-10 | 配布・バージョン配信API | 製品化（自動更新・配信API）。個人版は手動更新 |
| PLT-13 | 公式サイト（LP） | 製品化（公式サイト・法務ページ） |
| PLT-14 | 公式サイト 操作ガイドページ | 製品化（公式サイト・法務ページ） |
| PLT-15 | 公式サイト サポートページ | 製品化（公式サイト・法務ページ） |
| PLT-16 | 法務ページ群 | 製品化（公式サイト・法務ページ） |
| AUTH-01 | Webでアカウント作成 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-02 | アプリ内でライセンスコードからアカウント作成 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-03 | メールアドレス確認 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-04 | ログイン | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-05 | パスワード再設定 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-06 | 2段階認証（TOTP＋メールコード） | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-07 | リカバリーコード | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-08 | 信頼した端末で2FA 30日スキップ | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-09 | 2FAリセット | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-10 | Webログインで2FA必須 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-11 | ライセンス状態の定期確認 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-12 | オフライン猶予72時間 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-13 | 端末（席）管理 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-14 | 端末ロック（HWID） | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-15 | ロール（オーナー/管理者/メンバー/閲覧） | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-16 | メンバー招待・無効化・ロール変更 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-17 | オーナー権限の譲渡 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-18 | アカウント削除（セルフ） | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-19 | ブルートフォース/過負荷のレート制限 | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-20 | 監査ログ（サーバー側） | 製品化（アカウント・ライセンス・認証サーバー） |
| AUTH-21 | ログイン通知メール | 製品化（アカウント・ライセンス・認証サーバー） |
| PRF-09 | 端末制限 | 複数端末向け（端末制限） |
| PRF-25 | プラン上限チェック | 課金プランの上限 |
| UI-15 | 右下サポートチャット | サポートチャット |
| SCH-21 | 予約の控え(Web確認) | サーバー保持（予約の控えWeb確認） |
| ANA-08 | 分析の設定 | 統計のサーバー送信・保持 |
| ANA-09 | 統計のサーバー保存 | 統計のサーバー送信・保持 |
| AI-07 | AIページは全員が閲覧可 | ロール前提（個人利用では不要） |
| PRX-09 | 強制インストール拡張 | チーム向け（強制インストール拡張） |
| SYN-01 | チーム同期（暗号化・リアルタイム） | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-02 | 同期対象 | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-03 | 競合解決 | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-04 | 同期オプション | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-05 | アカウント指定同期 | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-06 | 暗号化バンドルの書き出し/読み込み | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-07 | 復元ポイント | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-08 | この端末の状態でサーバーを上書き | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-09 | 同期受信の停止/再受信 | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-10 | プロファイル数上限と同期 | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-11 | 同期のサーバーリセット | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-12 | 起動時の差分再取得 | チーム同期。個人のバックアップ/復元は06で別設計 |
| SYN-13 | 同期のiPhone対応 | チーム同期。個人のバックアップ/復元は06で別設計 |
| ADM-02 | ユーザーページ | ユーザーページ（アカウント前提） |
| ADM-04 | 診断ログ送信 | 診断ログ送信・自動報告（運営向け） |
| ADM-05 | 不具合の自動報告 | 診断ログ送信・自動報告（運営向け） |
| ADM-09 | ご要望・不具合報告フォーム | 要望フォーム・運営管理サイト |
| ADM-10 | 運営用管理サイト | 要望フォーム・運営管理サイト |
| BIL-01 | プラン定義（7段階） | 課金・プラン・マイページ |
| BIL-02 | カスタムプラン | 課金・プラン・マイページ |
| BIL-03 | プラン表示のサーバー定義 | 課金・プラン・マイページ |
| BIL-04 | カード決済（Square） | 課金・プラン・マイページ |
| BIL-05 | 銀行振込（自動更新なし） | 課金・プラン・マイページ |
| BIL-06 | 自動更新の停止（解約） | 課金・プラン・マイページ |
| BIL-07 | プラン変更 | 課金・プラン・マイページ |
| BIL-08 | ライセンスコード発行・メール送付 | 課金・プラン・マイページ |
| BIL-09 | 決済失敗時の猶予と停止 | 課金・プラン・マイページ |
| BIL-10 | 返金ポリシー運用 | 課金・プラン・マイページ |
| BIL-11 | マイページ（Webダッシュボード） | 課金・プラン・マイページ |
| SEC-02 | 同期データのE2E暗号化（AES-256-GCM） | サーバー・同期・公開サイト前提 |
| SEC-03 | パスワードのハッシュ保存・通信暗号化 | サーバー・同期・公開サイト前提 |
| SEC-04 | データ保持期間 | サーバー・同期・公開サイト前提 |
| SEC-06 | Cloudflare経由配信 | サーバー・同期・公開サイト前提 |
| SEC-07 | サイトのCookie方針 | サーバー・同期・公開サイト前提 |
| SEC-08 | 開示・訂正・削除請求 | サーバー・同期・公開サイト前提 |
| SEC-11 | 利用規約の禁止事項 | 配布物の利用規約・免責表示（個人利用では不要。ToS注意表示は SEC-10 で扱う） |
| SEC-12 | X Corp.非関係の表示・免責 | 配布物の利用規約・免責表示（個人利用では不要。ToS注意表示は SEC-10 で扱う） |

### P6 ToS 高リスク（作らない。Koki の決定）（19 件）

| 機能ID | 機能 | 理由 |
|---|---|---|
| PST-01 | 複数アカウントへの一括投稿 | ToS高リスク（複数アカウント同内容投稿） |
| PST-12 | 被アクション（投稿後に他垢で反応） | ToS高リスク（被アクション） |
| SCH-18 | 自動リプ返信 | ToS高リスク（自動リプ・ポスト自動操作） |
| SCH-19 | ポスト自動操作（見張り→反応） | ToS高リスク（自動リプ・ポスト自動操作） |
| SRC-05 | 自動リプ（検索連動） | ToS高リスク（検索連動の自動リプ・自動反応） |
| SRC-06 | 自動反応（検索連動） | ToS高リスク（検索連動の自動リプ・自動反応） |
| ENG-01 | ポスト操作（URL指定の一括反応） | ToS高リスク（URL一括反応・役割別・投稿して反応） |
| ENG-02 | 役割別 | ToS高リスク（URL一括反応・役割別・投稿して反応） |
| ENG-03 | 投稿して他アカウントで反応 | ToS高リスク（URL一括反応・役割別・投稿して反応） |
| ENG-04 | リンクコピー操作 | ToS高リスク（URL一括反応・役割別・投稿して反応） |
| ENG-05 | 冪等処理 | ToS高リスク（URL一括反応・役割別・投稿して反応） |
| ENG-06 | この投稿にいいねした人にDM（操作バー） | ToS高リスク（いいねした人へのDM） |
| ACT-01 | フォロー一括削除 | ToS高リスク（一括フォロー/解除・一括削除系） |
| ACT-02 | ポスト一括削除 | ToS高リスク（一括フォロー/解除・一括削除系） |
| ACT-03 | フォロー/フォロー解除/いいね解除等の一括種別 | ToS高リスク（一括フォロー/解除・一括削除系） |
| ACT-07 | ウェルカムメッセージ（DM） | ToS高リスク（ウェルカムDM・XChat送信） |
| ACT-08 | XChat対応 | ToS高リスク（ウェルカムDM・XChat送信） |
| ACT-10 | パスワード一括変更（資格情報） | ToS高リスク（パスワード一括変更） |
| ACT-11 | 一括操作の失敗理由ログ | 一括操作の失敗理由ログ（一括操作と一体）。汎用のジョブ失敗ログは04で設計 |

### P7 別ライン（Mac/iOS・法人向け課金など）（11 件）

| 機能ID | 機能 | 理由 |
|---|---|---|
| PLT-02 | Mac版デスクトップアプリ | 別ライン（Mac/iOS） |
| PLT-03 | iPhone/iPad版アプリ | 別ライン（Mac/iOS） |
| PLT-04 | iOS版の機能範囲（ストア説明） | 別ライン（Mac/iOS） |
| PLT-05 | iOS版 生体認証アプリロック | 別ライン（Mac/iOS） |
| PLT-06 | iOS版 アプリ内課金（1人用プラン） | 別ライン（Mac/iOS） |
| PLT-07 | iOS版 端末台数ルール | 別ライン（Mac/iOS） |
| BIL-12 | アフィリエイト参加 | アフィリエイト |
| BIL-13 | アフィリエイト報酬ルール | アフィリエイト |
| BIL-14 | アフィリエイト出金 | アフィリエイト |
| BIL-15 | アフィリエイト不正検知 | アフィリエイト |
| BIL-16 | 紹介先の匿名表示 | アフィリエイト |

## 4. WBS の個人版スコープ

| フェーズ | 末端数 | 人日（概算） | 個人版 |
|---|---|---|---|
| P0 | 28 | 67 | 作る |
| P1 | 26 | 98 | 作る |
| P2 | 19 | 76 | 作る |
| P3 | 13 | 45 | 作る |
| P4 | 18 | 58 | 作る |
| P5 | 42 | 171 | 作らない |
| P6 | 11 | 52 | 作らない |
| P7 | 6 | 66 | 作らない |
| 合計（P0〜P4） | 104 | 344 | |

ターン4での WBS の変更: 17.1 を「Windows個人用ビルド」（P4、3 人日）、20.1 を「個人用の安全確認」（P4、2 人日）に読み替え、2.5.2 に SEC-01（外部送信の許可リスト）を追加。wbs.xlsx の「WBS」シートに「個人版スコープ」列、「設計トレーサビリティ」シートを追加。

