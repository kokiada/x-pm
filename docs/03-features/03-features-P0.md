# 03-P0 土台（フォーク・データ層・鍵・日本語化・エンジン実測）

作成日: 2026-11-29（JST）／ 対象機能: PRF-34, SEC-01, SEC-09 ／ WBS: 1.5.x, 2.1.x, 2.5.1, 2.5.2, 2.7.x

各機能の書式: 目的 / 画面 / 流れ / 入力・検証 / データ / API / エラー / 受入基準（AC）。受入基準は [07-test-plan.md](07-test-plan.md) のテストケース `AT-<機能ID>` で確かめる。

## 1. P0 でやること（機能ID に紐づかない土台）

| # | 作業 | 完了の形 | WBS |
|---|---|---|---|
| 1 | FoxProfile をフォークし、`xpm/` を作る。LICENSE（MIT 表示）を残し NOTICE.md を作る | `python -m xpm` で空のシェル画面が出る | 1.5.1, 2.1.1 |
| 2 | ベース改変 B-01〜B-05（00 の 5.3） | ベースの既存テスト 459 件が通る＋改変分のテスト | 2.7.6 |
| 3 | `XpmContainer` と DB（01）・マイグレーション 0001/0002 | 既存の `profiles.json` を取り込んで同じ一覧が出る | 2.5.1, 2.7.5 |
| 4 | 鍵管理（DPAPI＋AES-GCM） | SEC-09 の AC | 2.5.2 |
| 5 | 日本語化（`strings.py` に `ja`、`xpm/ui/strings_ja.py`） | 全画面が日本語 | 2.7.3 |
| 6 | UI とコアの分離の第一段（サービス層を API と UI で共用） | UI からの操作と API からの操作で同じ結果 | 2.7.2 |
| 7 | Windows 実機でベースの起動を再現（venv、`python -m camoufox fetch`、`run.bat`） | 手順書と既知の不具合一覧 | 1.5.4, 2.7.1 |
| 8 | **エンジン実測と判断ゲート**（07 の 6 節） | 実測レポート、Koki の判断の記録 | 1.5.6 |
| 9 | Camoufox バイナリの扱い（`camoufox fetch` を初回起動時に案内、版を固定） | 06 の 6 節の固定表 | 1.5.3, 1.5.5 |

### 1.1 起動シーケンス（`python -m xpm`）

```mermaid
sequenceDiagram
  participant M as xpm.__main__
  participant MX as 単一インスタンス
  participant CFG as 設定
  participant DB as Database
  participant KS as KeyStore
  participant API as APIServer（ベース）
  participant JOB as Scheduler
  participant UI as Flet App
  participant TR as Tray
  M->>MX: CreateMutex（既にあれば既存を前面化して終了）
  M->>CFG: XPM_HOME を決め、chdir、FOXPROFILE_* を設定
  M->>DB: open → migrate（前に自動バックアップ）
  M->>KS: keystore.bin を開く（無ければ作る）
  M->>M: Cookie の平文残りを暗号化（01 の 4.4）
  M->>API: create_app(XpmContainer) ＋ 追加ルーター → 別スレッドで起動
  M->>JOB: スケジューラ起動（取りこぼし判定、04 の 6 節）
  M->>TR: トレイアイコン
  M->>UI: Flet 起動（前回開いていたプロファイルを開き直す: PRF-28）
```

## 2. 機能

### PRF-34 プロファイルデータ保存先の指定

- **目的**: プロファイル（ブラウザデータ）と DB をどのフォルダに置くか選べるようにする。容量の大きいドライブに移したい場合のため。
- **画面**: 設定 › 保存場所。現在の場所（`XPM_HOME`）、使用量（DB・プロファイル・メディア・ダウンロードの内訳）、「変更…」ボタン、「フォルダを開く」ボタン。
- **流れ**:
  1. 「変更…」→ フォルダ選択 → 空き容量と書き込み可否を確認。
  2. 確認ダイアログ「全プロファイルを停止し、データを移動してアプリを再起動します」。
  3. 起動中のブラウザとジョブを止める → DB を閉じる → ファイルを新しい場所へコピー → 検証（ファイル数・サイズ・DB の `PRAGMA integrity_check`）→ 旧場所は「`<旧>.moved-<日時>`」に名前を変えて残す。
  4. `HKCU\Software\x-pm\Home`（レジストリ）に新しい場所を書き、アプリを再起動。
- **入力・検証**: 絶対パス。ネットワークドライブ・クラウド同期フォルダ（OneDrive 等の配下）は警告（推測: SQLite の WAL が壊れやすい）。空き容量が必要量の 1.2 倍未満なら不可。パスに 200 文字超は不可（Firefox のプロファイルのパス長対策、推測）。
- **データ**: レジストリ `HKCU\Software\x-pm\Home`、環境変数 `XPM_HOME`（起動時に設定）、`FOXPROFILE_DATA_DIR`。DB 内は相対パスで持つので書き換え不要。
- **API**: `GET /api/v1/system/info`（`home`、使用量）、`POST /api/v1/system/relocate` `{ "target_dir": str }` → `202 {job_id}`。
- **エラー**: `409 BUSY`（停止できないジョブがある）、`400 INVALID_PATH`、`507 INSUFFICIENT_SPACE`、コピー失敗時は旧場所のまま起動し通知。
- **受入基準**:
  - AC1: 別ドライブを指定して移動すると、再起動後に全プロファイルが同じログイン状態で開ける。
  - AC2: 移動中に失敗させても（コピー先を途中で読み取り専用にする）、旧場所のまま起動しデータが失われない。
  - AC3: OneDrive 配下を指定すると警告が出る。

### SEC-01 X のパスワード・閲覧内容・DM を外に出さない設計

- **目的**: X の資格情報や閲覧内容を、本アプリの外（作者のサーバー等）に送らない。個人版ではサーバー自体が無い。
- **画面**: 設定 › バージョン情報に「外部への送信」欄。送信先の一覧（X〔プロキシ経由〕、IP 確認サービス、Discord〔設定した場合〕、Camoufox の取得元）と、それぞれ何を送るかの説明。
- **流れ**: 送信するコードを 4 か所に限定し、送信のたびに `app_events`（category=`egress`）に宛先ホストと目的を記録する（本文は記録しない）。
  - `xpm/egress.py` に許可リスト（X 側の `x.com`、`twimg.com`、`t.co` など。推測: P0 で観測して確定）を置き、Discord は設定で ON のときだけ許可。
  - ブラウザ内の通信（X のページが行う通信）はこの管理の対象外（ブラウザが直接行う）。
- **入力・検証**: なし。
- **データ**: `app_events`、`settings.ai.*`、`settings.notify.discord_kinds`。
- **API**: `GET /api/v1/system/egress` → `[{host, purpose, enabled}]`。
- **エラー**: 許可リスト外への送信をコードが試みたら例外 `EgressDenied`（テストで検出）。
- **受入基準**:
  - AC1: Discord を OFF にした状態で 1 日動かし、メインプロセスの外向き通信先が X 系・IP 確認・Camoufox 取得元だけである（Windows の `netstat`／Sysmon 等で確認）。
  - AC2: Discord を ON にしたときだけ webhook に届く（ADM-06 のテスト送信）。
  - AC3: ログ・診断出力に auth_token、ct0、パスワード、TOTP が出ない（SEC-05 と共通の検査）。

### SEC-09 ログイン情報の OS 安全保管

- **目的**: auth_token、X のパスワード、TOTP シークレット、プロキシの認証情報などを、Windows の DPAPI で守った鍵で暗号化して保存する。
- **画面**: 設定 › アカウントの安全。
  - 「鍵の状態」（作成日、版、DPAPI で開けるか）
  - 「鍵を入れ替える」ボタン（全秘密を再暗号化）
  - 「保存したパスワードと 2FA で自動再ログインする」スイッチ（既定 ON、Q-05。資格情報そのものは、入力したものを暗号化して保存する）
  - 「停止中の Cookie を暗号化する」スイッチ（既定 ON）
- **流れ**: 01 の 4 節。保存は `SecretRepository.put()` だけを通す。読み出しは必要なときだけ（runner に渡す直前など）で、メモリ上の平文は使い終わったら参照を捨てる（Python では完全な消去は保証できない。推測）。
- **入力・検証**: 保存する値は 1〜8 KiB。auth_token は 40 桁の 16 進（推測: 観測して確定。違っても保存は許可し警告のみ）。
- **データ**: `keystore.bin`、`secrets`、Cookie の `cookies.sqlite.xpm`。
- **API**: 秘密そのものを返す API は作らない。`GET /api/v1/system/keystore` → `{created_at, key_version, ok}`、`POST /api/v1/system/keystore/rotate` → `202 {job_id}`。
- **エラー**: DPAPI で開けない（別ユーザー・別 PC）→ 起動時に「秘密を読めません。バックアップから復元するか、再入力してください」を出し、秘密を使う機能だけ止める。
- **受入基準**:
  - AC1: DB ファイルを直接開いても auth_token・X のパスワード・TOTP・プロキシのパスワードが平文で見つからない（`strings` で検索）。
  - AC2: 別の Windows ユーザーで `keystore.bin` と DB を開いても復号できない。
  - AC3: 鍵の入れ替え後も、全プロファイルが起動・ログイン状態のまま使える。
  - AC4: プロファイル停止後 10 秒以内に、`cookies.sqlite` の平文が消えて `.xpm` だけになる（設定 ON のとき）。
  - AC5: パスワードと TOTP を保存したアカウントで Cookie を消すと、自動再ログインでログイン状態に戻る（CAPTCHA が無いとき）。
