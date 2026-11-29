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
# xpm/jobs/core.py（形だけ）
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
| `x_login_assist` | 保存したパスワード・TOTP で自動再ログイン（1 回） | 要 | 表示（CAPTCHA に備えられるよう。成功して無人なら閉じる） | 20 | 1 | なし | PRF-16、Q-05 |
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

- `paused`: アカウントが `needs_login` になったら、資格情報があり自動再ログインが ON なら先に `x_login_assist` を 1 回試みる。成功すれば `pending` のまま続行。失敗、または `locked`/`captcha`/`suspended`/`restricted` なら、そのアカウントの `pending` を全部 `paused` にする（CAPTCHA やロックは自動で解かない。人が解決したら戻る）。`paused` の間も `not_after` は進み、過ぎたら `expired`。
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
# xpm/jobs/locks.py（形だけ）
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
