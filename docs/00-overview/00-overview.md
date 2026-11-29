# 00 概要設計（個人版 X アカウント管理アプリ）

作成日: 2026-11-29（JST）／ 版: 1.0（設計のみ・製品コードなし）  
対象: FoxProfile v2.5.0（commit c0c4806d、MIT）のフォーク ＋ Camoufox（PyPI camoufox 0.5.9）  
関連: [../gap-analysis.md](../gap-analysis.md)、[../architecture.md](../architecture.md)、[../wbs.md](../wbs.md)

アプリ名は **x-pm**（Koki 決定、2026-11-29）。名称・ロゴ・文言・画面デザインは XDeck のものを使わない。

識別子の表記は次のとおり。**表示名と、ハイフンが使えるパスは `x-pm`。Python のパッケージ名などハイフンが使えない識別子だけ `xpm`。**

| 用途 | 形 | 例 |
|---|---|---|
| 表示名（画面のタイトル、文書での呼称） | `x-pm` | ウィンドウタイトル |
| データフォルダ・exe・レジストリ・ミューテックス | `x-pm` | `%LOCALAPPDATA%\x-pm`、`x-pm.exe`、`HKCU\Software\x-pm`、`Global\x-pm-<SID>` |
| Python パッケージ・モジュール・クラス | `xpm` | `python -m xpm`、`xpm/`、`XpmContainer` |
| 環境変数・MCP ツール・内部プレフィックス | `xpm` | `XPM_HOME`、`XPM_HOOKS`、`xpm_list_accounts`、`xpmproxy:<id>` |
| バックアップ拡張子・鍵ファイルの識別子 | `xpm` | `.xpmbak`、keystore のマジック `XPMK` |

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
5. **アプリ名は x-pm。** 識別子の表記は本文冒頭（ハイフンが使えない場所だけ `xpm`）。
6. **SCH-09（指定アカウントのメディア付き投稿）は作る。既定 ON。** 初回だけ著作権・X 規約の注意を出し、同意を取る（Q-02）。
7. **AI 機能は作らない。** AI-01〜07、PST-16、ANA-10 は対象外（Q-04）。
8. **X のパスワードと 2FA（TOTP）シークレットは保存する**（AES-256-GCM、DPAPI で包んだ鍵。01 の 4 節と同じ仕組み）。セッション切れ時は、保存した資格情報で自動再ログインする。CAPTCHA・本人確認が出たら止めて人に渡す（Q-05）。
9. **P0 の実測と E2E は、Koki が用意するテスト用アカウント 2〜3 個とプロキシを使う**（Q-06）。
10. **P0 判断ゲートの目安**は、7 日間で再ログイン ≤1、CAPTCHA ≤1、投稿成功率 ≥95%（Q-07）。ペースの既定（同じアカウントの投稿は 60〜180 秒、1 日 30 件まで等）はそのまま採用（Q-08）。既定エンジンは Camoufox のまま、Chrome への切替は事前に相談（Q-03、D-05）。

### 1.2 対象の機能（130 件）

| フェーズ | 件数 | 機能ID |
|---|---|---|
| P0 土台 | 3 | PRF-34, SEC-01, SEC-09 |
| P1 アカウント管理 | 47 | PLT-11, PLT-12, PRF-01〜08, PRF-10〜24, PRF-26〜33, PRF-35, UI-01〜03, UI-11, UI-12, PRX-01〜07, PRX-10 |
| P2 投稿・予約 | 35 | PST-02〜11, PST-13〜15, PST-17, SCH-01〜17, SCH-20, ACT-05, ACT-06, SEC-10 |
| P3 検索・監視・分析 | 28 | SRC-01〜04, SRC-07, SRC-08, MON-01〜11, ANA-01〜07, ACT-04, ACT-09, UI-14, ADM-06 |
| P4 API・設定・仕上げ | 17 | PLT-01, UI-04〜10, UI-13, PRX-08, ADM-01, ADM-03, ADM-07, ADM-08, API-01, API-02, SEC-05 |

個人版での読み替え（元の機能から意図的に変えた点）:

- **PLT-01**: インストーラと署名は作らない。個人用のワンフォルダ版（PyInstaller、推測）とソース実行（`run.bat`）で済ませる。
- **PRF-02 / PLT-11**: Camoufox（Firefox）のウィンドウは**アプリ内に埋め込まない**。「別ウィンドウ」と「ドック（アプリの右に並べて追従）」の 2 方式にする。埋め込みは P1 のゲート（WBS 2.7.4）で検証し、だめなら作らない。
- **UI-05（X ページ内の操作バー）**: X のページに DOM を差し込むと Camoufox の隠蔽方針とぶつかる。そのため、アプリ側に「**コンパニオンバー**」を置く（表示中のタブの URL に合わせて操作を出す）。中身は P6 の項目を除いたもの。
- **SCH-01 / SCH-02 / PST-09 / PST-10**: 予約やテンプレ投稿は **1 つの投稿 = 1 アカウント**を単位にする。複数アカウントへ同じ本文を配る機能（PST-01）は作らない。同じテンプレ文を別アカウントで短時間に使わないガード（4.5 節）を入れる。
- **ACT-05 / ACT-06**: 一括操作（P6）の共通パラメータと進み具合パネルは、本アプリでは**ジョブ全般**（フォロワー一括取得、予約実行、検索、判定など）の共通パラメータと進捗パネルとして作る。
- **SEC-01**: サーバーが無いので「X のパスワード・閲覧内容・DM を外に出さない」がそのまま成り立つ。外に出る例外は、利用者が設定した Discord 通知と、IP 確認・Camoufox の取得だけ。

### 1.3 対象外（111 件）

一覧と理由は [08-traceability.md](08-traceability.md) の「対象外」。内訳は P5 製品化 72 件、P6 ToS 高リスク 19 件、P7 別ライン 11 件（Mac・iOS・アフィリエイト）、除外（AI を作らない）9 件。

> **P6 についての注記**: P6 の機能は設計に含めない。X の自動化ルールに触れうるため（[../wbs.md](../wbs.md) 第4節）。X 操作層（02）は「1 アカウント・ユーザーが起動した操作・保守的なペース」を前提に作るので、将来 P6 を足す場合は 02 の 6 節（ペース）と 1.3.1 の規約確認をやり直す必要がある。

## 2. コンテキスト図

```mermaid
flowchart LR
  K([Koki / PC の利用者])
  subgraph PC["Windows 10/11 の PC"]
    APP["x-pm<br/>（Flet UI + コア + スケジューラ + REST/MCP）"]
    BR["プロファイル別ブラウザ<br/>Camoufox（既定）/ Chrome（任意）"]
    DB[("SQLite + 暗号化鍵<br/>（DPAPI）")]
    FS[("プロファイルデータ<br/>camoufox_data/&lt;名前&gt;/")]
  end
  X["x.com（Web）"]
  PX["プロキシ事業者"]
  DS["Discord webhook"]
  IP["IP 確認サービス<br/>（Cloudflare / ipinfo / ip-api）"]
  MC["MCP クライアント<br/>（任意）"]

  K -->|操作| APP
  APP <-->|制御（ループバック HTTP）| BR
  APP <--> DB
  BR <--> FS
  BR -->|HTTPS| PX -->|HTTPS| X
  APP -->|出口 IP 確認| IP
  APP -->|通知（任意）| DS
  MC -->|127.0.0.1 のみ| APP
```

外に出るのは、X への通信（プロキシ経由）、IP 確認、Discord（設定したときだけ）だけ。本アプリ独自のサーバーは無い。

## 3. コンポーネント図

```mermaid
flowchart TB
  subgraph Main["メインプロセス（python -m xpm）"]
    UI["Flet UI<br/>src/ui（ベース）＋ xpm/ui（追加画面）"]
    API["FastAPI /api/v1<br/>src/api（ベース）＋ xpm/api（追加ルーター）"]
    MCP["MCP /mcp<br/>src/mcp_server（ベース）＋ xpm/mcp（追加ツール）"]
    SVC["サービス層<br/>src/services（ベース）＋ xpm/services"]
    REPO["リポジトリ（SQLite）<br/>xpm/db"]
    SCH["スケジューラ／ジョブキュー<br/>xpm/jobs"]
    ORC["X 操作オーケストレータ<br/>xpm/xdriver/client.py"]
    NTF["通知<br/>xpm/notify（トースト・OS・Discord）"]
    TRAY["トレイ・自動起動・スリープ抑止<br/>xpm/platform/windows"]
    KS["鍵管理（DPAPI＋AES-GCM）<br/>xpm/security"]
    BL["BrowserLauncher（ベース）<br/>src/services/browser/launcher.py"]
  end
  subgraph Runner["ブラウザ子プロセス（プロファイルごと）"]
    RUN["runner.py（ベース）＋ 起動フック<br/>xpm/runner_hooks.py"]
    PC["PageController（ベース）<br/>control.py"]
    XA["X アクション層<br/>xpm/xdriver/actions/*"]
    ENG["エンジンアダプタ<br/>xpm/xdriver/engine.py"]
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
- メインプロセスのサービス層は、ベースの `Container`（`src/core/container.py`）を継承した `XpmContainer` で組み立てる。ベースの UI・API・MCP は `IProfileManager` などのプロトコル（`src/interfaces/protocols.py`）越しに動くので、DB 版の実装に差し替えても動く。

## 4. プロセスモデル

### 4.1 プロセスとスレッド

```
python -m xpm  （1 つのメインプロセス）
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

- ベースの `src/main.py` は「API をスレッドで起動 → Flet UI を実行 → UI 終了で API 停止」。本アプリでは `xpm/__main__.py` で同じ順に組み立て、UI を閉じたらプロセスを終わらせず**トレイに残す**（PLT-12）。終了はトレイメニューの「終了」だけ。
- 二重起動は名前付きミューテックス（`Global\x-pm-<ユーザーSID>`、推測: ctypes で CreateMutexW）で防ぐ。2 つ目は既存ウィンドウを前に出して終わる。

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

ベースのファイルはできるだけ触らない。追加コードは `xpm/` に置く。

```
x-pm/                        ← FoxProfile のフォーク（リポジトリ名は x-pm）
├─ LICENSE                      ← FoxProfile の MIT（著作権表示を残す）
├─ NOTICE.md                    ← 新設: 第三者ライセンス一覧（Camoufox MPL-2.0 ほか）
├─ README.md                    ← 自製品用に書き換え
├─ requirements.txt             ← ベース＋追加（cryptography, pywin32 or ctypes, pystray, pillow, httpx …）
├─ run.bat                      ← 新設: venv で python -m xpm
├─ src/                         ← ベース（FoxProfile）。改変は 5.3 の一覧だけ
│  ├─ api/ core/ interfaces/ mcp_server/ models/ services/ ui/ utils/ web/
│  └─ main.py                   ← 使わない（xpm/__main__.py が代わり）
├─ chrome_engine/               ← ベース（任意のエンジン）
├─ xpm/                         ← 追加コード
│  ├─ __main__.py               ← 起動（単一インスタンス、Container、API、UI、トレイ、スケジューラ）
│  ├─ container.py              ← XpmContainer(Container)
│  ├─ config.py                 ← XPM_* の設定と既定値
│  ├─ db/                       ← SQLite 接続、リポジトリ、migrations/0001_init.sql …
│  ├─ security/                 ← keystore.py（DPAPI）、crypto.py（AES-GCM）、redact.py
│  ├─ services/                 ← profiles.py（IProfileManager の DB 実装）、groups.py、proxies.py、
│  │                               posts.py、schedules.py、templates.py、media.py、searches.py、
│  │                               monitor.py、analytics.py、settings.py、backup.py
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
| サービスの差し替え | `src/core/container.py` の `Container`（`profile_manager` などのプロパティ） | `XpmContainer` で `profile_manager` を DB 版に差し替え、`x_client`、`scheduler` などを追加 |
| プロトコル | `src/interfaces/protocols.py`（`IProfileManager`、`IBrowserLauncher`、`IProxyService`） | DB 版の `ProfileManager` はこのプロトコルを満たす |
| REST | `src/api/app.py` の `create_app(container)`（`/api/v1` に router を include、Bearer、`LocalOnlyGuard`） | `xpm/api/app.py` で `create_app()` の結果に追加ルーターを include |
| MCP | `src/mcp_server/server.py`（FastMCP、REST を呼ぶ薄い層） | 同じ方式で `xpm/mcp/tools.py` を登録 |
| ページ操作 | `src/services/browser/control.py` の `PageController.ACTIONS` と `dispatch()` | `x.*` アクションを登録できるようにする（B-01） |
| 起動設定 | `src/services/browser/runner.py` の `run_browser()` の `launch_config` | 起動直前にフックを呼ぶ（B-03） |
| 文字列 | `src/core/strings.py` の `STRINGS`（en / vi） | `ja` を追加。既定言語は `FOXPROFILE_LANG=ja` |
| イベント | `src/core/events.py` の `EventBus`（引数なし通知） | そのまま使い、詳細は `xpm` 側の型付きイベントバスで流す |

### 5.2 データの置き場（既定）

```
%LOCALAPPDATA%\x-pm\                ← XPM_HOME（PRF-34 で変更可）
├─ xpm.sqlite3                      ← アプリの DB（01）
├─ keystore.bin                     ← DPAPI で包んだデータ鍵（01 の 4 節）
├─ profiles.json                    ← ベース互換のミラー（DB が正）
├─ camoufox_data\<プロファイル名>\  ← ベースと同じ（FOXPROFILE_DATA_DIR）
├─ media\                           ← 画像ライブラリ（SCH-17）、sha256 名
├─ downloads\                       ← X 画像・動画の保存既定（UI-08 で変更可）
├─ registry\                        ← セレクタ台帳の上書き分（02 の 5 節）
├─ backups\                         ← バックアップ（06）
└─ logs\                            ← app.log（ローテーション）、jobs\
```

ベースは作業ディレクトリ基準の相対パス（`profiles.json`、`camoufox_data`）。本アプリは起動時に `os.chdir(XPM_HOME)` してから環境変数 `FOXPROFILE_DATA_DIR` などを設定する。runner は `os.getcwd()` 基準でデータを探すので、これで揃う（`runner.py` の `profile_dir = os.path.join(os.getcwd(), DATA_DIR, profile_name)`）。

### 5.3 ベース改変の一覧（最小にする）

| ID | ファイル | 改変 | 理由 |
|---|---|---|---|
| B-01 | `src/services/browser/control.py` | `PageController` にアクション登録の口（`register_actions(prefix, obj)`）を足し、`dispatch()` が登録済みの `x.*` も呼べるようにする | X アクションを子プロセス内で動かす |
| B-02 | `src/services/browser/process.py` | `spawn_browser(profile, env_overrides=None)` | 裏起動だけヘッドレスにする |
| B-03 | `src/services/browser/runner.py` | `launch_config` を作った直後に `xpm.runner_hooks.extend(profile_dir, launch_config)` を呼ぶ（環境変数 `XPM_HOOKS=1` のときだけ） | アドオン、prefs、uBO の除外、画像ブロック、制御アクション登録 |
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
  L->>R: spawn（XPM_HOOKS=1, HEADLESS=true）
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
| D-21 | 2026-11-29 | アプリ名は x-pm。ハイフンが使えない識別子（Python パッケージ等）は `xpm` | Koki | Q-01 解決。[pt317u] |
| D-22 | 2026-11-29 | SCH-09 は作る。既定 ON。初回のみ著作権・X 規約の注意と同意 | Koki | Q-02 |
| D-23 | 2026-11-29 | 既定エンジンは Camoufox。Chrome への切替は事前に Koki へ相談（変更なし） | Koki | Q-03、D-05 |
| D-24 | 2026-11-29 | AI 機能は作らない（AI-01〜07、PST-16、ANA-10 は対象外） | Koki | Q-04 |
| D-25 | 2026-11-29 | X のパスワードと TOTP シークレットを保存し、セッション切れ時は自動再ログインする。CAPTCHA・本人確認は止めて人に渡す | Koki | Q-05 |
| D-26 | 2026-11-29 | P0 実測と E2E 用に、Koki がテスト用 X アカウント 2〜3 個とプロキシを用意できる | Koki | Q-06 |
| D-27 | 2026-11-29 | P0 ゲートの目安: 7 日間で再ログイン ≤1、CAPTCHA ≤1、投稿成功率 ≥95% | Koki | Q-07 |
| D-28 | 2026-11-29 | ペースの既定（同じアカウントの投稿 60〜180 秒、1 日 30 件まで等）を採用 | Koki | Q-08、02 の 6 節 |

## 8. 確認事項（Q-01〜Q-08 は 2026-11-29 に解決）

| # | 内容 | 既定の扱い |
|---|---|---|
| Q-01 | アプリ名 | **解決済み（2026-11-29）**: x-pm。ハイフンが使えない識別子は `xpm`（本書冒頭の表記） |
| Q-02 | SCH-09（指定アカウントのメディア付き投稿を自分の投稿として出す）を作るか | **解決済み（2026-11-29）**: 作る。既定 ON。初回のみ著作権・X 規約の注意を表示し、同意を取る |
| Q-03 | Camoufox で X が不安定だったときに Chrome エンジンへ切り替えるか（P0 ゲート） | **解決済み（2026-11-29）**: 既定は Camoufox のまま。切り替える前に Koki に相談する（D-05、07 の 6 節のゲート） |
| Q-04 | AI の既定事業者と月の上限 | **解決済み（2026-11-29）**: AI 機能は作らない（AI-01〜07、PST-16、ANA-10 は対象外） |
| Q-05 | 自動ログイン用に X のパスワード・2FA キーを保存するか | **解決済み（2026-11-29）**: 保存する（AES-256-GCM、DPAPI で包んだ鍵）。セッション切れ時は保存した資格情報で自動再ログインする。CAPTCHA・本人確認は止めて人に渡す |
| Q-06 | P0 の実測と E2E に使うテスト用 X アカウント（2〜3 個）とプロキシを用意できるか | **解決済み（2026-11-29）**: Koki がテスト用アカウント 2〜3 個とプロキシを用意できる。P0 実測と E2E で使う |
| Q-07 | P0 ゲートの目安 | **解決済み（2026-11-29）**: 7 日間で再ログイン ≤1、CAPTCHA ≤1、投稿成功率 ≥95% |
| Q-08 | ペースの既定 | **解決済み（2026-11-29）**: 提案どおり採用（同じアカウントの投稿は 60〜180 秒、1 日 30 件まで等、02 の 6 節） |
