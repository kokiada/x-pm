# ギャップ分析（241機能 × ベースOSS）

作成日: 2026-11-29（JST）／ 対象ベース: FoxProfile v2.5.0（commit c0c4806d、MIT）、Camoufox（MPL-2.0、リポジトリ d041c43e／PyPI camoufox 0.5.9）／ 入力: [features.md](features.md)

判定: **C**=ベースで足りる ／ **P**=一部ある（部品・下地） ／ **M**=無い。根拠は `oss/` 配下の相対パス（`foxprofile/…`、`camoufox/…`）。実機で動かして確かめたのは「Linuxで既存テスト459件成功・24件スキップ」だけで、それ以外はコードとREADMEを読んだ判定。「実機未確認」と書いたものは推測を含む。

汎用のブラウザ操作部品（`foxprofile/src/services/browser/control.py` の navigate/click/type/screenshot/evaluate/tabs）は、X操作系のすべての機能の土台になるが、機能そのものではないので **M** のままにした（メモ欄に「土台」と記載）。

## 1. 結果

| 判定 | 件数 | 割合 |
|---|---|---|
| C ベースで足りる | 11 | 4.6% |
| P 一部ある | 28 | 11.6% |
| M 無い | 202 | 83.8% |
| 合計 | 241 | 100% |

### 領域別

| 領域 | 機能数 | C | P | M |
|---|---|---|---|---|
| PLT 配布形態・プラットフォーム・更新 | 16 | 0 | 2 | 14 |
| AUTH アカウント・認証・端末・ロール | 21 | 0 | 0 | 21 |
| PRF プロファイル（ブラウザ環境）管理 | 35 | 6 | 13 | 16 |
| UI メイン画面・操作バー・UI | 15 | 0 | 3 | 12 |
| PST ポスト作成（即時投稿） | 17 | 0 | 0 | 17 |
| SCH 予約投稿・自動化 | 21 | 0 | 0 | 21 |
| SRC ポスト検索 | 8 | 0 | 0 | 8 |
| ENG ポスト操作・一括操作 | 6 | 0 | 0 | 6 |
| ACT アカウント操作（一括）・DM | 11 | 0 | 0 | 11 |
| MON 判定・監視 | 11 | 0 | 1 | 10 |
| ANA 分析 | 10 | 0 | 0 | 10 |
| AI AI連携 | 7 | 0 | 0 | 7 |
| PRX プロキシ・拡張機能 | 10 | 4 | 2 | 4 |
| SYN チーム同期・復元 | 13 | 0 | 1 | 12 |
| ADM 管理画面・設定・ログ・サポート | 10 | 0 | 3 | 7 |
| API 外部連携 | 2 | 0 | 2 | 0 |
| BIL 課金・プラン・アフィリエイト・マイページ | 16 | 0 | 0 | 16 |
| SEC セキュリティ・プライバシー・非機能 | 12 | 1 | 1 | 10 |

## 2. 読み取りの要点

- ベースが強いのは **プロファイル管理の核**（アカウント別の指紋・Cookie・プロキシ分離、出口IPからのTZ/ロケール自動、REST/MCP、ZIP入出力）。PRF・PRX の一部と API の下地だけ。
- X固有の機能（投稿・予約・検索・反応・監視・分析・AI）、アカウント/ライセンス/課金/同期/サーバー、配布・更新、UIの作り込みは **ほぼ全部新規**。
- ベースの弱点: 設定・データモデルが薄い（プロファイルは6項目）、Cookie平文、スケジューラ・DB無し、UIは Flet でブラウザ埋め込み不可、Firefox系エンジン。

## 3. 機能別の判定（全241件）

| 機能ID | 機能 | 判定 | 根拠（oss/ 配下） | メモ |
|---|---|---|---|---|
| PLT-01 | Windows版デスクトップアプリ | P | foxprofile/src/main.py; run_foxprofile.bat; .github/workflows/ci.yml(windows行列) | Windowsで動くが配布は python -m src.main / .bat。インストーラ・署名なし |
| PLT-02 | Mac版デスクトップアプリ | P | .github/workflows/ci.yml(macos行列) | CIは通るが配布物なし。Windows優先なので後回し |
| PLT-03 | iPhone/iPad版アプリ | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-04 | iOS版の機能範囲（ストア説明） | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-05 | iOS版 生体認証アプリロック | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-06 | iOS版 アプリ内課金（1人用プラン） | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-07 | iOS版 端末台数ルール | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-08 | 自動更新（署名検証付き） | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-09 | 強制更新（最低バージョン） | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-10 | 配布・バージョン配信API | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-11 | アプリ内ブラウザ表示方式切替 | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-12 | トレイ常駐・OSログイン時自動起動 | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-13 | 公式サイト（LP） | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-14 | 公式サイト 操作ガイドページ | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-15 | 公式サイト サポートページ | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| PLT-16 | 法務ページ群 | M | — | ベースに無し(公式サイト/配布/更新は新規) |
| AUTH-01 | Webでアカウント作成 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-02 | アプリ内でライセンスコードからアカウント作成 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-03 | メールアドレス確認 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-04 | ログイン | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-05 | パスワード再設定 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-06 | 2段階認証（TOTP＋メールコード） | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-07 | リカバリーコード | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-08 | 信頼した端末で2FA 30日スキップ | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-09 | 2FAリセット | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-10 | Webログインで2FA必須 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-11 | ライセンス状態の定期確認 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-12 | オフライン猶予72時間 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-13 | 端末（席）管理 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-14 | 端末ロック（HWID） | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-15 | ロール（オーナー/管理者/メンバー/閲覧） | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-16 | メンバー招待・無効化・ロール変更 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-17 | オーナー権限の譲渡 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-18 | アカウント削除（セルフ） | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-19 | ブルートフォース/過負荷のレート制限 | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-20 | 監査ログ（サーバー側） | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| AUTH-21 | ログイン通知メール | M | — | ベースはローカル単独でアカウント概念なし。API は単一トークンのみ(foxprofile/src/api/app.py) |
| PRF-01 | アカウント別独立ブラウザ環境 | C | foxprofile/src/services/browser/launcher.py; runner.py; fingerprint.py; foxprofile/src/models/profile.py | プロファイルごとに別プロセス・別データ dir・固定フィンガープリント・プロキシ |
| PRF-02 | Chrome埋め込みブラウザ | P | foxprofile/src/services/browser/runner.py; foxprofile/chrome_engine/engine.py | Firefox(Camoufox)かChromeの別ウィンドウ。アプリ内埋め込みではない。Firefox系である点が差 |
| PRF-03 | タブ操作 | P | foxprofile/src/services/browser/session.py; control.py(tab_new/select/close) | ブラウザ標準のタブ+タブ復元あり。アプリ側のタブ操作UIなし |
| PRF-04 | アカウントを別ウィンドウで開く | C | foxprofile/src/services/browser/launcher.py | 各プロファイルが独立ウィンドウで開く(これが標準動作) |
| PRF-05 | 新規プロファイル作成 | C | foxprofile/src/services/profile/manager.py; ui/dialogs/profile.py; api/routes/profiles.py | 名前・プロキシ・OS・TZ・ロケール・エンジン |
| PRF-06 | 一括インポート（JSON/CSV） | P | foxprofile/src/services/profile/transfer.py; utils/proxy_parser.py | プロファイル単位のZIP取込と host:port:user:pass の解析のみ。JSON/CSV一括作成なし |
| PRF-07 | 一括インポート時のグループ/プロキシ自動割当 | M | — | 未実装 |
| PRF-08 | プロファイル編集 | P | foxprofile/src/models/profile.py; ui/dialogs/profile.py | 編集可能は6項目。グループ/メモ/auth_token等なし |
| PRF-09 | 端末制限 | M | — | 未実装 |
| PRF-10 | フォルダー›グループ›アカウント階層 | M | — | 未実装 |
| PRF-11 | アカウント並べ替え・並び順固定 | M | — | 未実装 |
| PRF-12 | サイドバー一覧の検索 | C | foxprofile/src/ui/components/sidebar.py | 検索・絞り込みあり |
| PRF-13 | サイドバーのメニュー | P | foxprofile/src/ui/components/profile_card.py | 起動/停止/編集/削除などのカードメニュー |
| PRF-14 | アカウント詳細 | P | foxprofile/src/ui/components/profile_card.py | プロキシ(マスク)・OS・状態は出る。X情報なし |
| PRF-15 | アカウント状態アイコン | P | foxprofile/src/ui/state.py; ui/components/launch_button.py | 起動中/読込中のみ。ログイン/凍結/ロック状態なし |
| PRF-16 | auth_tokenログイン／自動ログイン | P | foxprofile/src/services/browser/cookies.py; cookie_tool.py | Cookie取込でauth_token/ct0を入れれば再現できる。自動ログイン機能は無い |
| PRF-17 | X情報の取得（フォロワー数等） | M | — | 未実装 |
| PRF-18 | プロファイル一覧（管理画面） | P | foxprofile/src/ui/components/content_area.py; src/web/index.html | 一覧UIと別にWebパネルあり。管理画面相当の列・フィルタは不足 |
| PRF-19 | プロファイル一括操作 | P | foxprofile/src/ui/actions/bulk.py; ui/components/bulk_bar.py | 一括 起動/停止/削除のみ |
| PRF-20 | フォロワー数の一括取得 | M | — | 未実装 |
| PRF-21 | プロキシ一括変更 | M | — | 未実装 |
| PRF-22 | Cookie一括書き出し | P | foxprofile/src/ui/dialogs/cookies.py; services/browser/cookies.py | プロファイル単位でJSON/Netscape書き出し。複数一括なし |
| PRF-23 | プロファイル並べ替え（管理画面） | M | — | 未実装 |
| PRF-24 | ゴミ箱（復元7日） | M | — | 未実装 |
| PRF-25 | プラン上限チェック | M | — | 未実装 |
| PRF-26 | セッション切れ表示 | M | — | 未実装 |
| PRF-27 | Cookie/セッションの保存・復元 | C | foxprofile/src/services/browser/cookies.py; services/profile/transfer.py | 永続コンテキスト+Cookie入出力+ZIP |
| PRF-28 | 起動時に前回のアカウントを開く | M | — | 未実装 |
| PRF-29 | 同時起動数の上限 | M | — | 未実装 |
| PRF-30 | 軽量化（バックグラウンドタブ停止、音声） | M | — | 未実装 |
| PRF-31 | Chromeの UI を出さない／リンクを別タブで開く | M | — | 未実装 |
| PRF-32 | 広告ブロック | C | camoufox/README.md(Addons: uBlock Origin 同梱が既定) | FoxProfileは exclude_addons を渡さないので既定で有効(推測: 実機未確認) |
| PRF-33 | 新規プロファイルの既定値 | P | foxprofile/src/core/config.py; ui/dialogs/profile.py | OS既定=windows 等。設定画面なし |
| PRF-34 | プロファイルデータ保存先の指定 | P | foxprofile/src/core/config.py(FOXPROFILE_DATA_DIR) | 環境変数のみ。UIなし |
| PRF-35 | ダイアログ前面表示 | M | — | 未実装 |
| UI-01 | メイン画面レイアウト | P | foxprofile/src/ui/app.py; ui/components/sidebar.py; content_area.py | サイドバー+一覧。X表示ペインなし |
| UI-02 | 上部バー | M | — | Flet UI に無し。新規実装 |
| UI-03 | ツールメニュー | M | — | Flet UI に無し。新規実装 |
| UI-04 | コマンドパレット | M | — | Flet UI に無し。新規実装 |
| UI-05 | Xページ内の操作バー | M | — | Flet UI に無し。新規実装 |
| UI-06 | 投稿元(via)表示 | M | — | Flet UI に無し。新規実装 |
| UI-07 | 画像・動画の保存（⤓） | M | — | Flet UI に無し。新規実装 |
| UI-08 | 保存先設定 | M | — | Flet UI に無し。新規実装 |
| UI-09 | 外観（ライト/ダーク） | M | — | Flet UI に無し。新規実装 |
| UI-10 | UIスタイル切替 | M | — | Flet UI に無し。新規実装 |
| UI-11 | トースト通知・左下ログ表示 | P | foxprofile/src/ui/dialogs/log.py; core/logging.py | ログダイアログあり。トーストは簡易 |
| UI-12 | OS通知 | M | — | Flet UI に無し。新規実装 |
| UI-13 | 設定内検索 | M | — | Flet UI に無し。新規実装 |
| UI-14 | Xの表示言語を日本語に | P | foxprofile/src/models/profile.py(locale) | プロファイルのロケールを ja-JP にすればXも日本語。設定ONOFFはない |
| UI-15 | 右下サポートチャット | M | — | Flet UI に無し。新規実装 |
| PST-01 | 複数アカウントへの一括投稿 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-02 | 投稿済みの印と「未投稿のみ」 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-03 | 通信方式（ブラウザ方式/API方式） | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-04 | 投稿種類（ポスト/リプ/コミュニティ） | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-05 | 実行間隔と並列数 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-06 | スピン記法 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-07 | 画像・動画添付 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-08 | 投票 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-09 | 投稿ごとにテンプレから | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-10 | 画像ライブラリからランダム添付 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-11 | スレッド（続けて自分でリプ） | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-12 | 被アクション（投稿後に他垢で反応） | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-13 | 詳細設定（予約日時・予約方式） | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-14 | 入力内容の確認 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-15 | 最後の投稿の記録 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-16 | AIカード（作成・言い換え） | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| PST-17 | ポスト作成の「投稿テンプレ」呼出 | M | — | X操作は未実装。foxprofile/src/services/browser/control.py の Playwright 操作が土台(汎用部品) |
| SCH-01 | X純正予約 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-02 | XDeck予約 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-03 | 予約一覧UI（アイコン・名前・ID付き） | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-04 | X純正予約の履歴・更新・まとめて取消 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-05 | Xにある予約を直接確認 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-06 | XDeck予約の履歴と取消 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-07 | 予約のスリープ抑止 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-08 | 定時ランダム投稿（ルール） | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-09 | 定時ランダム投稿: 投稿内容ソース | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-10 | 定時ランダム投稿: 時刻指定 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-11 | 定時ランダム投稿: 同じ文はN時間空ける | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-12 | 定時ランダム投稿: 予約方式と投稿先 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-13 | 投稿テンプレ管理 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-14 | テンプレ一括登録 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-15 | テンプレ書き出し・読み込み | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-16 | テンプレ一括選択操作 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-17 | 画像ライブラリ | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-18 | 自動リプ返信 | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-19 | ポスト自動操作（見張り→反応） | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-20 | 予約の失敗リトライ/遅延ルール | M | — | スケジューラ/DB 無し。新規実装 |
| SCH-21 | 予約の控え(Web確認) | M | — | スケジューラ/DB 無し。新規実装 |
| SRC-01 | ポスト収集 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| SRC-02 | 絞り込み | M | — | X操作は未実装。control.py が土台(汎用部品) |
| SRC-03 | 並び順 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| SRC-04 | 自動検索と新着通知 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| SRC-05 | 自動リプ（検索連動） | M | — | X操作は未実装。control.py が土台(汎用部品) |
| SRC-06 | 自動反応（検索連動） | M | — | X操作は未実装。control.py が土台(汎用部品) |
| SRC-07 | 一覧からの個別操作 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| SRC-08 | 検索条件のまとめて操作 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ENG-01 | ポスト操作（URL指定の一括反応） | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ENG-02 | 役割別 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ENG-03 | 投稿して他アカウントで反応 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ENG-04 | リンクコピー操作 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ENG-05 | 冪等処理 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ENG-06 | この投稿にいいねした人にDM（操作バー） | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-01 | フォロー一括削除 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-02 | ポスト一括削除 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-03 | フォロー/フォロー解除/いいね解除等の一括種別 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-04 | 鍵の付け外し | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-05 | 一括系の共通パラメータ | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-06 | 進み具合パネル | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-07 | ウェルカムメッセージ（DM） | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-08 | XChat対応 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-09 | X情報更新 | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-10 | パスワード一括変更（資格情報） | M | — | X操作は未実装。control.py が土台(汎用部品) |
| ACT-11 | 一括操作の失敗理由ログ | M | — | X操作は未実装。control.py が土台(汎用部品) |
| MON-01 | シャドウバン判定（4種） | M | — | 監視は未実装 |
| MON-02 | 判定の実行方式 | M | — | 監視は未実装 |
| MON-03 | 判定の入口 | M | — | 監視は未実装 |
| MON-04 | 未登録アカウントの判定 | M | — | 監視は未実装 |
| MON-05 | 判定の根拠・スコア・改善ヒント・対象ポスト | M | — | 監視は未実装 |
| MON-06 | 判定の自動実行 | M | — | 監視は未実装 |
| MON-07 | シャドウバン一覧 | M | — | 監視は未実装 |
| MON-08 | 話題落ちチェック | M | — | 監視は未実装 |
| MON-09 | インプ達成通知 | M | — | 監視は未実装 |
| MON-10 | アカウント状態の自動検知 | M | — | 監視は未実装 |
| MON-11 | プロキシ死活監視 | P | foxprofile/src/utils/proxy_checker.py; api/routes/proxy.py | 単発の疎通確認のみ。定期監視・通知なし |
| ANA-01 | 投稿成果の記録 | M | — | 分析・統計保存は未実装 |
| ANA-02 | 伸び（直近48時間） | M | — | 分析・統計保存は未実装 |
| ANA-03 | 反応の推移 | M | — | 分析・統計保存は未実装 |
| ANA-04 | 時間帯別 | M | — | 分析・統計保存は未実装 |
| ANA-05 | フォロワー推移 | M | — | 分析・統計保存は未実装 |
| ANA-06 | 複数アカウント横断表示 | M | — | 分析・統計保存は未実装 |
| ANA-07 | 今すぐ取得 | M | — | 分析・統計保存は未実装 |
| ANA-08 | 分析の設定 | M | — | 分析・統計保存は未実装 |
| ANA-09 | 統計のサーバー保存 | M | — | 分析・統計保存は未実装 |
| ANA-10 | AI分析要約 | M | — | 分析・統計保存は未実装 |
| AI-01 | AI認証（Claude/OpenAI） | M | — | AI連携は未実装 |
| AI-02 | AIモデル選択 | M | — | AI連携は未実装 |
| AI-03 | 投稿文のまとめ生成 | M | — | AI連携は未実装 |
| AI-04 | 共通の指示 | M | — | AI連携は未実装 |
| AI-05 | 返信案・DM文面・bio生成・バズ投稿リライト | M | — | AI連携は未実装 |
| AI-06 | AI利用料はユーザー負担 | M | — | AI連携は未実装 |
| AI-07 | AIページは全員が閲覧可 | M | — | AI連携は未実装 |
| PRX-01 | プロキシ設定（プロファイル毎） | C | foxprofile/src/models/profile.py; utils/proxy_parser.py; foxprofile/chrome_engine/proxy_bridge.py | HTTP/HTTPS/SOCKS4/5・認証付き。Chromeは loopback ブリッジ |
| PRX-02 | プロキシ一覧・疎通確認 | P | foxprofile/src/utils/proxy_checker.py; services/proxy/service.py | 疎通確認あり。プロキシ一覧(台帳)なし |
| PRX-03 | 空きプロキシ一括割当 | M | — | 未実装 |
| PRX-04 | プロキシから地域・タイムゾーン自動設定 | C | foxprofile/src/services/proxy/geo_check.py; foxprofile/chrome_engine/geo.py; camoufox geoip | 出口IPからTZ/ロケール自動(固定上書きも可) |
| PRX-05 | プロキシ無しでは起動させない | M | — | 未実装 |
| PRX-06 | ローカルアドレスは直結 | M | — | 未実装 |
| PRX-07 | プロキシ接続設定の画面（出口IP表示） | C | foxprofile/src/services/proxy/geo_check.py; mcp_server/server.py(check_profile_ip) | Cloudflare/ipinfo/ip-api で出口IP確認 |
| PRX-08 | Chrome拡張の取り込み | P | camoufox/README.md(Addons: addons=[...]) | Camoufoxは展開済みFirefoxアドオンのみ。Chrome拡張は不可。ChromeエンジンはFoxProfile側で --disable-extensions(chrome_engine/engine.py:42)。FoxProfileは未公開 |
| PRX-09 | 強制インストール拡張 | M | — | 未実装 |
| PRX-10 | Cookie/ブラウザ指紋の分離 | C | foxprofile/src/services/browser/runner.py; fingerprint.py | Cookie/指紋/プロキシをプロファイルごとに分離 |
| SYN-01 | チーム同期（暗号化・リアルタイム） | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-02 | 同期対象 | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-03 | 競合解決 | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-04 | 同期オプション | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-05 | アカウント指定同期 | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-06 | 暗号化バンドルの書き出し/読み込み | P | foxprofile/src/services/profile/transfer.py | ZIP書き出し/読み込みあり。暗号化なし(Cookie平文) |
| SYN-07 | 復元ポイント | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-08 | この端末の状態でサーバーを上書き | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-09 | 同期受信の停止/再受信 | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-10 | プロファイル数上限と同期 | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-11 | 同期のサーバーリセット | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-12 | 起動時の差分再取得 | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| SYN-13 | 同期のiPhone対応 | M | — | サーバー/同期は未実装(ベースは完全ローカル) |
| ADM-01 | 管理画面（一覧形式） | P | foxprofile/src/ui/components/content_area.py | プロファイル一覧のみ |
| ADM-02 | ユーザーページ | M | — | 未実装 |
| ADM-03 | ログページ | P | foxprofile/src/ui/dialogs/log.py; core/logging.py | ログ表示とlogs/出力。診断/フィルタなし |
| ADM-04 | 診断ログ送信 | M | — | 未実装 |
| ADM-05 | 不具合の自動報告 | M | — | 未実装 |
| ADM-06 | Discord通知 | M | — | 未実装 |
| ADM-07 | ローカルAPIの設定 | P | foxprofile/src/core/config.py(API_HOST/PORT/TOKEN); services/mcp_setup.py; ui/dialogs/mcp_guide.py | 環境変数中心。画面での設定なし |
| ADM-08 | 設定ページ一覧 | M | — | 未実装 |
| ADM-09 | ご要望・不具合報告フォーム | M | — | 未実装 |
| ADM-10 | 運営用管理サイト | M | — | 未実装 |
| API-01 | ローカルREST API | P | foxprofile/src/api/app.py; api/routes/{profiles,browser,page,proxy}.py | プロファイル/ブラウザ/ページ操作のREST。X操作・投稿系は無し |
| API-02 | MCPサーバー（mcp/xdeck-local） | P | foxprofile/src/mcp_server/server.py; services/mcp_setup.py | プロファイル+ブラウザ操作の約25ツール。xdeck固有ツール群は無し |
| BIL-01 | プラン定義（7段階） | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-02 | カスタムプラン | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-03 | プラン表示のサーバー定義 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-04 | カード決済（Square） | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-05 | 銀行振込（自動更新なし） | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-06 | 自動更新の停止（解約） | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-07 | プラン変更 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-08 | ライセンスコード発行・メール送付 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-09 | 決済失敗時の猶予と停止 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-10 | 返金ポリシー運用 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-11 | マイページ（Webダッシュボード） | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-12 | アフィリエイト参加 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-13 | アフィリエイト報酬ルール | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-14 | アフィリエイト出金 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-15 | アフィリエイト不正検知 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| BIL-16 | 紹介先の匿名表示 | M | — | 課金は対象外(ベースは無償OSS)。新規 |
| SEC-01 | Xパスワード・閲覧内容・DMをサーバーに送らない設計 | C | (構造)ベースはサーバー無し | ローカル完結。ただし追加するサーバー側でも維持が必要 |
| SEC-02 | 同期データのE2E暗号化（AES-256-GCM） | M | — | 未実装 |
| SEC-03 | パスワードのハッシュ保存・通信暗号化 | M | — | 未実装 |
| SEC-04 | データ保持期間 | M | — | 未実装 |
| SEC-05 | 診断ログの伏せ字化（端末側） | P | foxprofile/src/utils/proxy_parser.py(mask_proxy); services/proxy/geo_check.py:176 | プロキシ資格情報の伏せ字のみ |
| SEC-06 | Cloudflare経由配信 | M | — | 未実装 |
| SEC-07 | サイトのCookie方針 | M | — | 未実装 |
| SEC-08 | 開示・訂正・削除請求 | M | — | 未実装 |
| SEC-09 | AIキー・ログイン情報のOS安全保管 | M | — | 未実装 |
| SEC-10 | 同アカウントで複数ジョブを同時実行しない・待ち時間は既定のまま推奨 | M | — | 未実装 |
| SEC-11 | 利用規約の禁止事項 | M | — | 未実装 |
| SEC-12 | X Corp.非関係の表示・免責 | M | — | 未実装 |

## 4. 判定の根拠にしたベースの実体（要約）

- FoxProfile: Python≥3.10、Flet≥1.1.2、FastAPI+uvicorn（/api/v1、既定127.0.0.1:8000、Bearer）、MCP（/mcp とstdio）、aiohttp。プロファイル=1サブプロセス（runner.py / chrome_engine.runner）＋ループバックの制御サーバ（トークン認証）。データは profiles.json と camoufox_data/<名前>/（fingerprint.json、tabs.json、geo_locale.json）。
- Camoufox: パッチ済みFirefox。Playwright(Juggler)で操作。指紋はC++側で返す。`addons=`（展開済みFirefoxアドオン）、uBlock Origin同梱が既定、`geoip=True`、`NewContext()` で1ブラウザ内に複数ID、SOCKS5認証付き対応。Windows版は配布されるが、ビルドはLinuxからのクロスコンパイル。
- テスト: Linux上で `pytest` 459成功／24スキップ（実ブラウザ依存はスキップ）。Windows実機は未実施（1.5.4）。

