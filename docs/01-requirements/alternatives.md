# x-deck に近い海外ツール調査（無料枠・OSS）

調査日: 2026-11-29（Asia/Tokyo）  
目的: x-deck.io と同系統（複数Xアカウントを、アカウント別に Cookie / 指紋 / プロキシを分けて運用し、投稿・予約・反応・DM・判定・分析・AI・チーム同期までやる）の海外アプリを、とくに無料で使えるものから洗う。  
方針: 公式サイト・公式ドキュメント・GitHub API の一次情報だけを根拠にする。取れなかったことは「未確認」と書いた。数字は調査時点のもの。

x-deck の機能領域の略称は `features.md` に合わせる。

- PRF: プロファイル分離（Cookie / 指紋 / プロキシ）
- PST / SCH: 投稿・予約
- ENG / ACT: いいね・リプ・フォロー・一括DM など
- MON: シャドウバン判定など
- ANA: 分析
- AI: 投稿文作成
- TEAM: チーム同期

---

## 先に結論

**x-deck と機能がほぼ同じ無料アプリは、見つからなかった。**  
とくに自動リプ・自動いいね・一括DM・一括フォロー・シャドウバン判定・同一文面の複数アカ同時投稿は、公式API系の健全なスケジューラにはほぼ無い。X の開発者向け制限でも、一括フォロー、同意のない自動リプ/DM、複数アカウントへの同一・実質同一投稿は禁止、と明記されている（[Restricted uses of the X API](https://docs.x.com/developer-terms/restricted-use-cases)）。アンチ検出ブラウザを使っても、この禁止が消えるわけではない。

### 無料で x-deck に一番近づける組み合わせ

1. **アカウント分離（x-deck の中核）**: [Donut Browser](https://donutbrowser.com/) の無料プラン。Windows 対応、アカウント不要、**ローカルプロファイル数は無制限**。公式料金ページに「指紋保護の品質は有料と同じ」と書いてある。プロファイルごとにプロキシ（HTTP / SOCKS5）か WireGuard を付けられる。  
   商用アンチ検出のUIがよければ、無料枠の多さでは [BitBrowser](https://www.bitbrowser.net/price)（恒久 10 プロファイル）が次点。ただし Donut の無制限には及ばない。
2. **予約投稿・簡単な分析・AI文案（公式API経由）**: [Buffer 無料プラン](https://buffer.com/pricing)。チャネル最大 3（X を複数つなげる、と公式ヘルプに書いてある）。チャネルあたり予約枠 10（投稿が流れれば枠は戻る）。ユーザー 1 人。Web アプリなので Windows で使える。  
   文章作成の体験を重視するなら [Typefully 無料](https://typefully.com/pricing)（Social Set 1つ、月 10 投稿）を 1 アカ用に足す。
3. **プロキシは別途必要**（例外は後述の Incogniton 内蔵プロキシ、Multilogin の一度きり 200MB）。同じ自宅IPのまま複数プロファイルを開くと、分離の意味が薄れる。

この組み合わせでも、x-deck の自動反応・一括DM・シャドウバン判定・「被アクション」・ブラウザ埋め込みの一括操作は再現できない。そこを公式APIの無料ツールで埋める手段は、今回見つからなかった。

### 自作するなら、土台にしやすい OSS

- **プロファイル管理（GUIで一番近い）**: [FoxProfile](https://github.com/chienbm98/foxprofile)（MIT、Windows / macOS / Linux、210 stars、最終 push 2026-11-26 07:45 JST）。Camoufox（Firefox）と Chrome をエンジンに、プロファイルごとに指紋・Cookie・プロキシを持つ。README でも GoLogin / MoreLogin のセルフホスト代替、と書いている。まだ新しい（作成 2026-10）。
- **完成度の高い無料アンチ検出GUI**: [Donut Browser](https://github.com/donutbrowser/donutbrowser)（アプリは AGPL-3.0、4415 stars、最終 push 2026-11-23 06:14 JST）。ただし **Wayfern エンジン自体はプロプライエタリ**。改変して閉じた製品にするなら AGPL か、有料の商用ライセンスを検討する必要がある。
- **エンジン単体**: [Camoufox](https://github.com/daijro/camoufox)（MPL-2.0、13892 stars、最終 push 2026-11-29 07:24 JST）。FoxProfile のデフォルトエンジン。自分でマネージャを書くときの核になる。
- **予約投稿レイヤー**: [Postiz](https://github.com/gitroomhq/postiz-app)（AGPL-3.0、42598 stars、最終 push 2026-11-27 20:01 JST）。セルフホストはライセンス料なし。ただし **X への投稿は公式API**（[接続手順](https://docs.postiz.com/self-host/providers/x-twitter)）で、[従量課金](https://docs.x.com/x-api/getting-started/pricing)（投稿作成は調査時点で 1 回 $0.015 など）が別途かかる。クラウド版に無料プランは無い（7日トライアルのみ）。

[x-manager](https://github.com/tylerbuilds/x-manager) は stars 20、最終 push 2026-08-05 03:17 JST、動作確認は Ubuntu / macOS / WSL2 で、Windows ネイティブではない。土台には向かない。

---

## 共通の注意（X の規約）

公式ヘルプ（help.x.com の Automation Rules など）は、この環境からは 403 で本文を取れなかった。取れた一次情報は次。

- [Restricted uses of the X API](https://docs.x.com/developer-terms/restricted-use-cases)（2026-11-29 取得）:
  - スパム行為の禁止
  - 自動返信・メッセージは、相手の明示同意が必要
  - 一括・攻撃的・スパム的な操作（一括フォローを含む）は禁止
  - **複数アカウントに同一、または実質同一の内容を投稿してはいけない**
- Buffer 公式ヘルプも「X のガイドラインにより、一度に予約できる X アカウントは 1 つ」「重複投稿は X が認めていない」と書いている（[Using X/Twitter with Buffer](https://support.buffer.com/en-us/articles/using-xtwitter-with-buffer-nA84XnWtuU)）。
- 公式APIを使わないブラウザ操作クライアントは、X の規約・開発者規約に触れるリスクがある。凍結の可能性は、x-deck 本体と同じ系統。

以下の「カバー範囲」は、ツールが技術的に寄せられる領域であって、X が許可している、という意味ではない。

---

## 1. アンチ検出ブラウザ（無料枠あり）

いずれも「X専用」ではなく、多アカ用の分離ブラウザ。x-deck の PRF（分離）に相当する。PST/SCH/ENG/ACT/MON は、基本は中のブラウザで X を手で操作する形。自動化APIや同期は無料枠から外れていることが多い。

Windows は、特記がなければ公式ダウンロードまたは要件ページで確認した。

### 比較（無料枠）

| ツール | 公式URL | 無料の中身（公式） | Windows | x-deck領域 | 主な制限・注意 |
|---|---|---|---|---|---|
| **Donut Browser** | [donutbrowser.com](https://donutbrowser.com/) / [料金](https://donutbrowser.com/pricing) | **無制限のローカルプロファイル**。指紋品質は有料と同じ、と明記。HTTP/SOCKS5 プロキシ、WireGuard、プロファイル管理API、Cookie/拡張管理。アカウント不要 | 公式に macOS / Windows / Linux | PRF（分離・プロキシ）。TEAM・他OS指紋・ブラウザ操作APIは有料 | アプリは AGPL-3.0、エンジン Wayfern は非公開。チーム同期・他システム指紋・Synchronizer は Pro 以上 |
| **BitBrowser** | [料金](https://www.bitbrowser.net/price) / [ドキュメント](https://doc.bitbrowser.net/help1/quick-start/subscribe-change-plan-and-renew) | **恒久 10 プロファイル**（公式「permanently free」）。作成上限は料金ページに 20/日 の記載あり | 公式トップに Windows、および「10 Profiles Free」 | PRF。RPA・同期・Local API は製品機能として案内（無料で全部使えるかは料金ページの文言がやや粗い。ドキュメントは「購読後に全機能」とも書く） | 1日あたり起動回数の数字は、公式ページからは確認できず（第三者記事の 50 回/日は未採用）。チームやエクスポートは有料側の記述あり |
| **Multilogin** | [料金](https://multilogin.com/pricing/) / [無料プラン説明](https://multilogin.com/help/multilogin-free-plan/) | **クラウドプロファイル最大 5**（ブラウザ5、またはクラウドPhone 1 + ブラウザ4）。Android クラウドPhone 最大1。プロキシ通信量 200MB とモバイル 30分は**一度きり**。期限なし、カード不要 | 公式DLページが動的で、今回本文から Windows 明記を確認できず（要、導入時に公式DLで確認） | PRF（クラウド保存）。API・チーム席は無料に含まれない、とFAQ | **7日連続でどのプロファイルも起動しないと、全プロファイル削除（復元不可）**。無料では追加通信量を買えない。有料から無料へのダウングレード不可 |
| **GoLogin** | [料金](https://gologin.com/pricing/) / [ヘルプ](https://support.gologin.com/en/articles/14617029-pricing) | Forever Free: **同時 3 プロファイル**、**月 25 件まで新規作成**（毎月1日 00:00 UTC にリセット、削除しても枠は戻らない）。$0、カード不要。登録後に7日トライアルあり | 公式DLに Windows あり（インストーラ署名の記載あり） | PRF | 無料では共有、Cookie書き出し、一括操作、同期実行、チーム、クラウド起動、API、指紋の更新などが不可（ヘルプの Free Plan Limitations） |
| **Dolphin {anty}** | [料金](https://dolphin-anty.com/tarifs/) / [プラン説明](https://docs.dolphin-anty.com/en/personal-cabinet/plans-in-dolphin-anty) | **同時 3 プロファイル**、**月 20 件まで作成**（カレンダー月でリセット、削除しても作成枠は戻らない）。プロキシ最大50、拡張最大10。$0 | 公式要件: Windows 10 以降（[要件](https://docs.dolphin-anty.com/en/getting-started/dolphin-anty-system-requirements-for-pc)） | PRF（ローカル同期のみ） | 無料はクラウド同期・API・シナリオ・Synchronizer なし。無料は PC 1台につき無料アカウント1つ。2026-10-22 から無料枠が 5→3 に縮小（[公式ブログ](https://dolphin-anty.com/blog/en/free-plan-updates/)） |
| **AdsPower** | [料金](https://www.adspower.com/pricing) / [登録・無料](https://help.adspower.com/docs/registration) | **恒久 2 プロファイル**、メンバー 0、スーパー管理者 1。7日の高機能トライアルあり（カード不要） | Windows 10 以降（[要件](https://help.adspower.com/docs/system_requirements)、[DL](https://www.adspower.com/download) に 64/32bit） | PRF。料金表上、Synchronizer と RPA は無料欄にもチェックあり。Local API は無料では不可 | クラウド同期・一括管理・プロファイル共有は有料。無料の AI Agent クレジットは 0 |
| **Incogniton** | [料金](https://incogniton.com/pricing/) / [アカウント作成](https://docs.incogniton.com/getting-started/create-an-account) | 最初の **2か月は 10 プロファイル、その後は恒久 3**。カード不要。**全プランに無料の内蔵プロキシ** | Windows 10/11 64-bit（[DL](https://incogniton.com/download/)） | PRF（プロキシ込み） | 無料に Synchronizer、Cookie Collector、Cookie書き出し、REST API / Selenium、チーム、プロファイル譲渡、削除復元は含まれない（料金FAQ） |
| **MoreLogin** | [料金](https://www.morelogin.com/pricing) | **恒久 2 プロファイル、ユーザー 2**。カード不要。DLページに「2プロファイル恒久 + Cloud Phone 100分」の案内あり | Windows / macOS / Linux（[DL](https://www.morelogin.com/download)） | PRF、TEAM（2ユーザー）、公式に Local API・Selenium/Puppeteer・Synchronizer を無料の内訳に含めている | プロファイル数は 2 と少ない。Cloud Phone は従量（公式: $0.006/分、上限 $1.5/日 または月 $23–25） |
| **Undetectable** | [料金](https://undetectable.io/pricing/) / [プラン概要](https://docs.undetectable.io/pay-and-subscriptions/plans-overview/) | **クラウドプロファイル 5**（追加は +$10 / 10本、最大45まで、と料金表）。設定（configuration）10。拡張は無料でも可。ユーザー 1 | 64-bit Windows 10 以降、macOS 13 以降（[DL](https://undetectable.io/download/)） | PRF（クラウド5） | 無料にローカルプロファイル、Local API、プロキシ入出力、Cookie入出力、一括作成、Cookies bot は含まれない。有料から無料にするとローカルは停止、クラウドは6か月凍結、とFAQ |
| **Kameleo** | [料金](https://kameleo.io/pricing) | €0。**同時起動 2**、**月 300 分**（ブラウザ使用時間）、ローカルプロファイルは無制限、クラウド 100、チーム席 3、API 60 req/分、モバイルエミュレーション同時 2 | Windows 10+、Windows Server 2016+、macOS 12+、Docker（[DL](https://kameleo.io/downloads)） | PRF、TEAM（3席）、API | **月 300 分は約5時間。毎日複数アカを開く運用には足りない**。時間制限は無料のみ（有料は時間無制限、とFAQ） |
| **Hidemium** | [料金](https://hidemium.io/pricing/) | **恒久 5 プロファイル**。別途「初回起動で 1000 プロファイルの 3日トライアル」あり。チーム 0、端末 1 | 公式に Windows / macOS / Linux（ページの SoftwareApplication と本文） | PRF | Puppeteer・同期・API は有料。FAQ に「正確な価格はアプリ内」ともある |
| **Linken Sphere** | [料金](https://ls.app/pricing) | 期限なし無料: シート 1、チーム 0、**セッション 5** | Windows と macOS のみ。Linux / モバイルは公式FAQで非対応（[ls.app](https://ls.app/)） | PRF | クラウド同期・ウォームアップ・同時作業は Pure（有料）から。Local API は Pro から |
| **Ghost Browser** | [DL](https://ghostbrowser.com/download/) / [Free vs Premium](https://support.ghostbrowser.com/article/325-free-vs-premium-versions-of-ghost-browser) | **Identity 3 + Default**、Workspace 3。カード・アカウント不要 | Windows 10 以降（公式DL） | 軽い Cookie 分離のみ | **指紋偽装のアンチ検出ではない**。同一端末指紋・IP は共有されやすい |
| Firefox Multi-Account Containers | [GitHub](https://github.com/mozilla/multi-account-containers) / [AMO](https://addons.mozilla.org/firefox/addon/multi-account-containers/) | 完全無料。Cookie をコンテナ単位で分離 | Firefox が動けば Windows 可 | 軽い Cookie 分離のみ | 指紋・プロキシ分離は本体に無い。アンチ検出代替にはならない |

**無料枠に含まれない、または今回無料を確認できなかったもの**

- [Octo Browser](https://blog.octobrowser.net/octo-browser-vs-dolphin-anty-comparison): 恒久無料プランは公式比較でも出てこない（有料＋短いトライアル、という第三者整理）。今回、無料枠の公式根拠は取れていないので表に入れない。

**補足（BitBrowser の起動回数）**: 第三者記事に「無料は1日50起動」とあるが、公式の料金・購読ドキュメントからは確認できなかった。採用しない。確認できた公式は「10プロファイル恒久無料」と、料金ページ付近の「1日あたり作成 20」。

---

## 2. X 向けの予約・マルチアカウントツール

これらはだいたい公式X API連携のWebアプリ。PRF（指紋・プロキシ分離）は持たない。Windows はブラウザで使える。

| ツール | 公式URL | 無料の中身 | X対応 | カバー | 注意 |
|---|---|---|---|---|---|
| **Buffer** | [料金](https://buffer.com/pricing) / [Xヘルプ](https://support.buffer.com/en-us/articles/using-xtwitter-with-buffer-nA84XnWtuU) | 期限なし。チャネル最大 3、予約はチャネルあたり同時 10（流れれば枠復活）、アイデア 100、ユーザー 1、AI Assistant・Insights・API（キー5、チャネルあたり月1000リクエストなど）あり | 公式に X 対応。複数Xを接続可、とヘルプに明記 | PST/SCH、ANA（基本）、AI（Assistant） | **一度に予約できる X は 1 アカウント**（Xガイドライン、とBufferが説明）。同一内容の重複投稿は不可、とも明記。投票は未対応。未認証アカは 24h で投稿 50 / リプ 200 などの制限をヘルプが案内 |
| **Typefully** | [料金](https://typefully.com/pricing) / [Social Sets](https://support.typefully.com/en/articles/8717684-social-sets-and-accounts) | Social Set 1、ユーザー 1、**月 10 投稿**、メディアは制限あり | 料金表に 𝕏/Twitter あり | PST/SCH（軽い）、AI はプラン表で差あり | 複数ブランドのXを分けるなら Set が複数必要で、無料は 1 Set。1 Set に X を何本入れられるかの上限は、公式記事に明記なし。Creator / Business の金額はページが動的で、今回は確定数字を取れず |
| **Postiz（クラウド）** | [料金ドキュメント](https://docs.postiz.com/cloud/plans) | **クラウドに無料プランは無い**。代わりに 7日トライアル。有料は $29〜（チャネル 5〜） | セルフホスト文書で X 対応 | PST/SCH、AI（有料クラウド） | セルフホストは下記 OSS 節。クラウドを使うなら有料 |
| **Mixpost** | [セルフホスト](https://mixpost.app/self-hosted) | **Lite は無料OSS**（X / Facebook Pages / Mastodon）。Cloud は $29〜、7日トライアル | Lite 公式に「Publish on X profiles」 | PST/SCH、ANA（基本） | 他SNS・AI・API・承認フローは Pro（公式: 通常 $299 買い切り、調査時点は $224 表示）。Lite の GitHub 最終 push は 2026-03-16 19:06 JST で、以降の更新はこの調査では見えない |
| **Publer** | [無料の内訳](https://publer.com/help/en/article/what-is-included-in-publer-free-dliovh/)（更新 2026-08-12） | 他SNS 3本、予約同時 10/アカ、期限なし | **無料では X を追加できない**（「To add Twitter account you have to upgrade」） | （無料ではX非対応） | X を使うなら有料。無料候補からは外す |
| **Hypefury** | [料金](https://hypefury.com/features-pricing/) / [llms.txt](https://hypefury.com/llms.txt)（2026-11 更新） | 恒久無料は無し。Creator 相当の 7日トライアル（カード不要） | **投稿先に X は含まれない**（IG / Facebook Pages / Threads / LinkedIn / TikTok / Bluesky）。X は Pro の Sonar（キーワード監視）のみ | X投稿には使えない | かつての X 特化ツールだが、公式が投稿対応を終了している |
| **X Pro（旧 TweetDeck）** | 公式ヘルプは 403 で本文取得できず | 無料では使えない、という整理が報道・アーカイブ側にある | ネイティブのマルチカラム | UI / 複数アカ閲覧・予約（機能の詳細は公式本文未取得） | **help.x.com を今回読めなかった**。Premium+ 限定、日本Webで月額 ¥6,080 といった数字は第三者記事のみ。公式価格は未確認。導入前に [X Premium](https://help.x.com/en/using-x/x-premium) を自分のブラウザで見てほしい |

Hootsuite / Later / SocialBee / Circleboom / Tweet Hunter などは、今回「無料で複数Xを実用できる」公式根拠まで追い切っていない。Buffer / Typefully / セルフホストのほうが、無料または自前運用の根拠が明確だった。

---

## 3. オープンソース・セルフホスト

GitHub の stars / license / 最終 push は **2026-11-29 に GitHub API で取得**。時刻は JST に直している（元は UTC）。

| リポジトリ | URL | stars | ライセンス | 最終 push（JST） | Windows | 向いている用途 | 注意 |
|---|---|---|---|---|---|---|---|
| **Donut Browser** | https://github.com/donutbrowser/donutbrowser | 4415 | アプリ AGPL-3.0（エンジンは非公開） | 2026-11-23 06:14 | 公式対応 | 今すぐ使う無料アンチ検出GUI。PRF | エンジンをフォークして独自ブラウザを配る用途には向かない。改変を閉じるなら AGPL か有料の商用ライセンス |
| **FoxProfile** | https://github.com/chienbm98/foxprofile | 210 | MIT | 2026-11-26 07:45 | 公式（CI で Win/mac/Linux、`run_foxprofile.bat`） | **自作のプロファイル基盤として一番近い** | 2026-10 開始でまだ新しい。作者1人。Responsible use で各SNS規約は利用者責任、と明記 |
| **ShardBrowser** | https://github.com/ProxyShard/ShardBrowser | 1836 | MIT（README 表記。API上も MIT） | 2026-11-23 20:20 | 公式（Windows x64、`.msi` / portable `.exe`。Authenticode 未署名で SmartScreen が出る、とREADME） | エンジンレベル偽装 + ローカルAPI + 同期ウィンドウ | スクレイピング寄りの説明もある。チームサーバもある |
| **Camoufox** | https://github.com/daijro/camoufox | 13892 | MPL-2.0 | 2026-11-29 07:24 | 公式に Windows バイナリあり（クロスコンパイル。WSL は不可、とREADME） | 自作マネージャのエンジン | GUIのアカウント管理アプリではない。ライブラリ / ブラウザ本体 |
| **Fury Antidetect** | https://github.com/furyteamtop/fury-antidetect-browser | 209 | AGPL-3.0 | 2026-11-29 04:46 | README: 2026-08-16 時点で Windows 動作。ただし **開発中、Windows は未署名（SmartScreen）**。Linux は対象外 | エンジンレベル + チームサーバを自前で持ちたい場合 | まだ early。製品の土台にするには早い |
| **Clearcote Browser** | https://github.com/clearcotelabs/clearcote-browser | 281 | BSD-3-Clause | 2026-11-27 00:16 | Windows x64 / Linux x64 / macOS arm64（README） | Playwright 等から盗まれにくい Chromium を起動する用途 | マルチアカ用のデスクトップマネージャというより、自動化・スクレイピング寄り |
| **Postiz** | https://github.com/gitroomhq/postiz-app | 42598 | AGPL-3.0 | 2026-11-27 20:01 | Docker があれば Windows でもホスト可（公式インストールは Docker 等） | 予約投稿・カレンダー・複数チャネル（PST/SCH） | **X は公式開発者アプリが必要**。[手順](https://docs.postiz.com/self-host/providers/x-twitter)。投稿は X API 従量課金。クラウド無料プランなし |
| **Mixpost Lite** | https://github.com/inovector/mixpost | 3970 | MIT | 2026-03-16 19:06 | 同上（PHP / Docker） | 軽い X 予約（Lite は X / FB Pages / Mastodon のみ） | **約8か月更新が見えない**。本格運用や他SNSは Pro 買い切り |
| **x-manager** | https://github.com/tylerbuilds/x-manager | 20 | MIT | 2026-08-05 03:17 | 公式は Ubuntu 22.04/24.04、macOS、**WSL2**。ネイティブWindowsアプリではない | 参考実装程度 | stars が少なく、最終更新もやや古い。主土台には非推奨 |
| **Firefox Multi-Account Containers** | https://github.com/mozilla/multi-account-containers | 3176 | MPL-2.0 | 2026-11-17 00:39 | Firefox 経由で可 | Cookie 分離の補助 | 指紋・プロキシ管理はしない |

[Kameleo の GitHub](https://github.com/kameleo-io/kameleo)（223 stars、license フィールドなし、最終 push 2026-11-27 19:13 JST）は製品のSDK/ドキュメント寄りで、ブラウザ本体のOSSではない。

---

## 4. おすすめの出し方

### 今すぐ無料で近づける

**Donut Browser（無料・プロファイル無制限）+ 必要ならプロファイルごとにプロキシ + Buffer 無料（X 最大3、予約10枠）**

理由:

- x-deck の価値の中心は「垢ごとにブラウザ環境を分ける」こと。無料でここが無制限なのは、公式に確認できた範囲では Donut が突出している。
- BitBrowser の 10 本、Multilogin の 5 本（7日放置で削除）、GoLogin / Dolphin の 3 本、AdsPower の 2 本より、垢を増やす余地がある。
- 予約と分析の最低限は Buffer が公式APIで受けてくれる。ただし Buffer 側で同じ文面を複数Xに同時予約はできない（公式ヘルプ）。

向いていないこと:

- 自動リプ・自動いいね・一括DM・シャドウバン判定・同一文面の量産投稿。これを無料の公式ツールで合法的に再現する手段は見つからなかった。
- Donut 無料はチーム共有や「他OSの指紋」が Pro 側。Windows 上で macOS 指紋を使う、といった高度な偽装は有料の可能性（公式: “Fingerprints for other systems” は Pro）。

商用アンチ検出の操作感が欲しく、プロファイルが 10 本以内で足りるなら **BitBrowser 無料**。2か月だけ 10 本欲しいなら **Incogniton**（その後 3 本、ただし無料内蔵プロキシあり）。API付きで 2 本だけ試すなら **MoreLogin**（無料に Local API と Synchronizer の記載あり）。

**Kameleo 無料は「プロファイル保存は多いが、月 300 分」なので、日常運用の本命にはしにくい。**

### それでも自作するとき

1. **分離レイヤー**: まず [FoxProfile](https://github.com/chienbm98/foxprofile)（MIT、Windows、GUI、REST API）を動かして、足りないところ（一括投稿UI、予約、判定）だけ足す。エンジン品質を自分で握りたいなら [Camoufox](https://github.com/daijro/camoufox)（MPL-2.0）か [ShardBrowser](https://github.com/ProxyShard/ShardBrowser)（MIT）。
2. **予約レイヤーを自前で持たないなら** [Postiz](https://github.com/gitroomhq/postiz-app) をセルフホスト。AGPL なので、改変してサービス公開するならソース公開義務がある。X API の従量課金は別予算。
3. Donut を「製品の中に組み込んでクローズドに再配布」は、エンジン非公開 + AGPL の両方で難しい。使う側の無料ツール、と割り切る方が安全。

ブラウザ操作で X の画面を叩く方式は、x-deck と同じく、画面変更のメンテコストとアカウント凍結リスクが残る。公式API方式（Postiz / Buffer）は機能が狭い代わりに、その点はマシ。

---

## 5. 主な出典（すべて 2026-11-29 アクセス）

- AdsPower: https://www.adspower.com/pricing / https://help.adspower.com/docs/registration / https://help.adspower.com/docs/system_requirements / https://www.adspower.com/download
- Dolphin {anty}: https://dolphin-anty.com/tarifs/ / https://docs.dolphin-anty.com/en/personal-cabinet/plans-in-dolphin-anty / https://docs.dolphin-anty.com/en/getting-started/dolphin-anty-system-requirements-for-pc / https://dolphin-anty.com/blog/en/free-plan-updates/
- GoLogin: https://gologin.com/pricing/ / https://support.gologin.com/en/articles/14617029-pricing / https://gologin.com/download/ / https://gologin.com/faq/
- Multilogin: https://multilogin.com/pricing/ / https://multilogin.com/help/multilogin-free-plan/
- MoreLogin: https://www.morelogin.com/pricing / https://www.morelogin.com/download
- Incogniton: https://incogniton.com/pricing/ / https://incogniton.com/download/ / https://docs.incogniton.com/getting-started/create-an-account
- Undetectable: https://undetectable.io/pricing/ / https://docs.undetectable.io/pay-and-subscriptions/plans-overview/ / https://undetectable.io/download/
- Kameleo: https://kameleo.io/pricing / https://kameleo.io/downloads
- BitBrowser: https://www.bitbrowser.net/price / https://www.bitbrowser.net/ / https://doc.bitbrowser.net/help1/quick-start/subscribe-change-plan-and-renew
- Hidemium: https://hidemium.io/pricing/
- Linken Sphere: https://ls.app/pricing / https://ls.app/
- Donut: https://donutbrowser.com/ / https://donutbrowser.com/pricing
- Ghost Browser: https://ghostbrowser.com/download/ / https://support.ghostbrowser.com/article/325-free-vs-premium-versions-of-ghost-browser
- Buffer: https://buffer.com/pricing / https://support.buffer.com/en-us/articles/using-xtwitter-with-buffer-nA84XnWtuU
- Typefully: https://typefully.com/pricing / https://support.typefully.com/en/articles/8717684-social-sets-and-accounts
- Postiz: https://docs.postiz.com/cloud/plans / https://docs.postiz.com/self-host/providers/x-twitter
- Mixpost: https://mixpost.app/self-hosted / https://mixpost.app/releases/lite
- Publer: https://publer.com/help/en/article/what-is-included-in-publer-free-dliovh/
- Hypefury: https://hypefury.com/features-pricing/ / https://hypefury.com/llms.txt
- X API 制限と料金: https://docs.x.com/developer-terms/restricted-use-cases / https://docs.x.com/x-api/getting-started/pricing（ソース控えは `/workspace/x-deck-clone/sources/x-api-pricing.txt`）
- GitHub API: 上表の各リポジトリ

---

## 6. 確認できなかったこと

- help.x.com（Automation Rules、X Premium / X Pro の公式料金・条件）は 403。X Pro の日本料金や Premium+ 必須かどうかは、公式本文としては未確認。
- Typefully の Creator / Business の正確な金額（ページが動的）。
- Multilogin 公式ダウンロードページ本文からの Windows 明記（ページが動的）。
- BitBrowser 無料プランの「1日あたり起動回数」。
- Undetectable 無料の「月あたり作成上限」（第三者数字は公式ドキュメントに無く、未採用）。
- ログイン後にしか見えない各社の管理画面。契約してはいない。
- 指紋の実際の耐性（テストはしていない）。公式の文言だけを書いた。
