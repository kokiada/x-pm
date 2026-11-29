# 06 非機能（安全・ログ・性能・ビルド・バックアップ・上流追従・ライセンス）

作成日: 2026-11-29（JST）／ 関係: SEC-01, SEC-05, SEC-09, SEC-10, PLT-01, PRF-34

## 1. 安全（個人用の脅威モデル）

### 1.1 守るもの

| もの | どこにある | 守り方 |
|---|---|---|
| X のセッション（Cookie、auth_token） | プロファイルのフォルダ（`cookies.sqlite`）、`secrets` | 停止中は暗号化（01 の 4.4）、DB 内は AES-256-GCM（01 の 4 節） |
| プロキシの認証情報 | `secrets` | 同上。ブラウザへは起動時に子プロセスの引数でなく環境変数・一時ファイル経由で渡す（推測: ベースは `proxy_str` を引数で渡す。B-02 の「参照文字列 `xpmproxy:<id>` → runner 側で復号」に置き換え、プロセス一覧に平文を出さない） |
| Discord Webhook、API トークン、X のパスワード・TOTP | `secrets` | 同上。画面は下 4 文字だけ（パスワードは出さない） |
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
| 外への勝手な送信 | 送信先の許可リスト（SEC-01）: x.com・twimg.com・t.co など X 側、プロキシ確認先、Camoufox の取得元（GitHub）、Discord（設定したときだけ）。テレメトリは無い。AI 事業者への送信は無い（Q-04） |

### 1.3 X に対する安全（アカウントを守る）

- CAPTCHA・ロック・本人確認は**検知して止める**。自動で解かない、外部の解決サービスを使わない（02 の 7 節）。
- ペースの既定は保守的（02 の 6 節）。既定より攻めた値には注意を出す（SEC-10）。
- 同じ本文を別アカウントで 24 時間以内に使えない（同文ガード）。P6（一括・自動の交流）は作らない。

## 2. ログ

- 形式: JSON Lines、1 日 1 ファイル、`%LOCALAPPDATA%\x-pm\logs\x-pm-YYYY-MM-DD.jsonl`。項目 `ts`（UTC）、`level`、`kind`（app / job / xdriver / api / runner / ui）、`msg`、`job_id?`、`profile_id?`、`code?`、`extra{}`。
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
- **中身**: `x-pm\x-pm.exe`、Python 本体とライブラリ、`src\`（ベース）、`xpm\`、`registry\`（セレクタ台帳）、`NOTICE.md`、`LICENSES\`。
- **ブラウザ本体**: 同梱しない。初回起動で `camoufox fetch` 相当を実行して `%LOCALAPPDATA%` の Camoufox の置き場に取得（camoufox 0.5.9 の `browser-pin.json` が固定する版: `v158.0.1-beta.41`、取得元 GitHub の `daijro/camoufox`）。Playwright の Firefox は不要（Camoufox が自前の Firefox を使う）。
- **データ**: `%LOCALAPPDATA%\x-pm`（`XPM_HOME` で変更可、PRF-34）。プログラムのフォルダには書かない。
- **作り方**（開発者の PC で）: `python -m venv .venv` → `pip install -r requirements.txt` → `pyinstaller xpm.spec` → `dist\x-pm\` をコピー。`dist` は消えてもよい出力（作り直せる）。
- **更新**: `git pull` → 作り直す → 古いフォルダと入れ替え。DB の形は起動時にマイグレーション（01 の 6 節）。更新の前に自動でバックアップ（5 節）。
- **Windows Defender**: 署名なしの exe は SmartScreen の警告が出る（推測）。個人用なので「詳細情報 → 実行」で進む手順を README に書く。

## 5. バックアップと復元

- **対象**: `xpm.sqlite3`（SQLite の `VACUUM INTO` で一貫したコピー）、`keystore.bin` の中身（DEK）、プロファイルのフォルダ（停止中のもの。起動中は飛ばして一覧に出す）、`media\`、`extensions\`、`registry\` の上書き分、設定。ログは含めない。
- **形式**: `x-pm-backup-YYYYMMDD-HHMM.xpmbak` = ZIP を AES-256-GCM で暗号化。鍵はパスフレーズから scrypt（N=2^17, r=8, p=1）で作る。DEK は DPAPI ではなくこのパスフレーズで包み直して入れる（別の PC・別のユーザーでも戻せるように）。
- **自動**: `backup.auto_days`（既定 0 = しない）、`backup.keep`（既定 7 世代）。自動のときはパスフレーズを「バックアップ用」として `secrets` に保存する（DPAPI で守られる。別 PC で戻すにはパスフレーズを覚えておく必要があると画面で説明）。
- **復元**: UI だけ（API は 403）。アプリの自動処理を全部止める → 今の状態を退避（`XPM_HOME\pre-restore-…`）→ 展開 → DEK を DPAPI で包み直す → マイグレーション → 再起動。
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

- **自分のコード（`xpm/`）**: 個人用で配布しないので、ライセンスの表示義務は実質ない。将来人に渡すときに困らないよう、ファイルの先頭に著作権表示だけ書く（推測: 渡すことになったら MIT を想定）。
- **FoxProfile（MIT）**: `LICENSE` と著作権表示を残す。改変（B-01〜B-06）は自由。
- **Camoufox ブラウザ（MPL-2.0）**: ファイル単位のコピーレフト。**本体を改変しない**（D-14）ので、公開の義務は生じない。配布しない個人利用では、改変しても公開義務は無い（推測: MPL-2.0 の義務は「配布」に伴う。念のため改変しない方針を続ける）。
- **camoufox ランチャー（MIT）、Playwright・Flet・aiohttp（Apache-2.0）ほか**: 表示を `NOTICE.md` と `LICENSES\` にまとめる。
- **pystray（LGPLv3）**: 動的に import して使う。配布しないので義務は生じないが、将来配布するなら差し替え可能な形（one-folder のまま）にしておく。
- **uBlock Origin（GPLv3）**: Camoufox が既定で入れるアドオン。本アプリは既定で外す（`exclude_addons`、02 の 10 節）。利用者が ON にした場合も、本アプリは再配布しない（Camoufox の取得物を使うだけ）。
- **XDeck**: 名前・ロゴ・画面の文言・画像は使わない。XDeck のアプリを入手・解析しない（XDeck の規約 6 条）。機能は公開ページの説明から自分で設計したもの（features.md の出典列）。
- **X**: 公式 API を使わず、ブラウザの自動操作で使う。X の利用規約上の自動化の扱いは利用者の判断と責任（00 の 1 節。P6 を作らないのはこのリスクを下げるため）。
