# x-pm 進捗

## P0 土台

- [x] 1.5.1 フォーク取り込み（c093dcb）: FoxProfile v2.5.0 (c0c4806d) をリポジトリへ取り込み。LICENSE（MIT）保持、NOTICE.md 追加、上流 docs は docs-upstream/ へ分離。push 権限も確認済み。
- [x] 1.5.4 ベースライン（Linux）: 既存テスト 459 passed / 24 skipped を再現（2026-11-29、Python 3.12、pytest 既定 testpaths）。設計書の数値と一致。Windows 実機での再現は未実施（PC 側）。
- [x] 1.5.3 上流追従台帳のたたき台（ガッツ、docs/05-planning/upstream-tracking-ledger.md、15cb425。camoucore／バイナリ版の確認は継続）
- [x] 2.7.6 / B-01〜B-05 ベース改変（ゆい、500 passed / 24 skipped）
- [x] xpm/ 骨組み＋空シェル（`python -m xpm` で起動確認、470 passed / 24 skipped、ruff 通過）
- [x] 2.1.2 CI 拡張：lint（ruff check / format）の対象に xpm/ を追加。pytest は pyproject の testpaths で xpm/tests を収集
- [ ] 2.5.1 SQLite データモデル＋移行（ボブ、計画作成から）
- [ ] 2.5.2 鍵管理 DPAPI＋AES-GCM
- [x] 2.7.3 日本語化（503 passed / 25 skipped、ruff 通過）：監査の結果、src/ui の表示文字列は get_string 経由がほぼ完了済みで、残りは2件のみ。言語切替に日本語の選択肢を追加（sidebar、ja/vi/en の3択）、デバイス表示の "CPU" ハードコードを `device_cores` キー経由に置き換え（en "{count} cores" / ja "{count}コア" / vi "{count} CPU"）。ja 辞書は 189/189 キーで完全。`xpm/ui/strings_ja.py` は B-04 で既に存在するため新規作成なし。監査を回帰テスト化（tests/test_strings.py：ハードコード表示文字列の AST 監査、言語切替に日本語があること、device_cores の各言語表示）。
- [ ] 2.7.2 UI とコアの分離
- [ ] 1.5.6 エンジン実測と判断ゲート（テスト用アカウント＋プロキシが必要。PC 側）
