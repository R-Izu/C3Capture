# PR本文と次期Issueのレビュー

所有者の承認を得て、実装9件とREADME更新の計10件のPRを作成済みです。各PRはmain向けで未マージです。次期Issue案5件は未起票・未実装です。

記述形式と作成前後の確認は [PR作成・レビュー手順](writing-guide.md) に従います。

## 作成済みPRと推奨マージ順

| 順 | PR | 対応Issue | 内容 |
| --- | --- | --- | --- |
| 1 | [PR #10](https://github.com/R-Izu/ClaudeCompare/pull/10) | #1 | DB Treeから役割名に依存せず点群を検出する |
| 2 | [PR #11](https://github.com/R-Izu/ClaudeCompare/pull/11) | #4 | 階層ツリーでグループと点群を選択できるようにする |
| 3 | [PR #12](https://github.com/R-Izu/ClaudeCompare/pull/12) | #2 | 共通画角を共有する階層と範囲を設定できるようにする |
| 4 | [PR #13](https://github.com/R-Izu/ClaudeCompare/pull/13) | #3 | ディレクトリ階層を保って点群をインポートする |
| 5 | [PR #14](https://github.com/R-Izu/ClaudeCompare/pull/14) | #5 | シーン階層へ動画を保存し付属ファイルを選択制にする |
| 6 | [PR #15](https://github.com/R-Izu/ClaudeCompare/pull/15) | #6 | プレビューへカメラ方向に追従するXYZ軸を表示する |
| 7 | [PR #16](https://github.com/R-Izu/ClaudeCompare/pull/16) | #9 | プレビューと撮影中の選択枠を隠して元の状態へ戻す |
| 8 | [PR #17](https://github.com/R-Izu/ClaudeCompare/pull/17) | #8 | 保存先ダイアログに前回のフォルダを引き継ぐ |
| 9 | [PR #18](https://github.com/R-Izu/ClaudeCompare/pull/18) | #7 | 画角・表示・ループを折りたたみ可能な詳細設定へ移す |
| 10 | [PR #19](https://github.com/R-Izu/ClaudeCompare/pull/19) | 文書更新 | 階層インポートと撮影設定の利用手順を更新する |

検出の基礎 → 階層選択 → 共通画角 → 入力 → 出力 → プレビュー・保存先 → 画面整理 → 文書の順です。各PRは独立してmainから作成しています。先行PRのマージ後は、次のブランチへmainを取り込み、競合解消・テスト・公開差分レビュー後に進めます。特に#11〜#14と#18は設定画面の変更が重なります。#19の文書は機能の統合状況に合わせて注記を更新します。

作成時点では全10件に対しGitHubがMERGEABLE/CLEANを報告しています。CIチェックの報告はなく、CI成功を主張しません。個別ブランチのローカルテストは再実行済みです。マージ後にはこの状態を再確認してください。

## 実装済みPR本文

各IssueのHeadはmainから作成した個別ブランチです。Baseはmain。下記の順に統合する想定です。同じ画面を変更するPRには競合があり、先行PRを統合した後にmainへ追従して再レビュー・再テストします。

| 順 | 対象 | 本文 |
| --- | --- | --- |
| 1 | #1 DB Treeから役割名に依存せず点群を検出する | [PRドラフト](issue-01.md) |
| 2 | #4 階層ツリーでグループと点群を選択できるようにする | [PRドラフト](issue-04.md) |
| 3 | #2 共通画角を共有する階層と範囲を設定できるようにする | [PRドラフト](issue-02.md) |
| 4 | #3 ディレクトリ階層を保って点群をインポートする | [PRドラフト](issue-03.md) |
| 5 | #5 シーン階層へ動画を保存し付属ファイルを選択制にする | [PRドラフト](issue-05.md) |
| 6 | #6 プレビューへカメラ方向に追従するXYZ軸を表示する | [PRドラフト](issue-06.md) |
| 7 | #9 プレビューと撮影中の選択枠を隠して元の状態へ戻す | [PRドラフト](issue-09.md) |
| 8 | #8 保存先ダイアログに前回のフォルダを引き継ぐ | [PRドラフト](issue-08.md) |
| 9 | #7 画角・表示・ループを折りたたみ可能な詳細設定へ移す | [PRドラフト](issue-07.md) |
| 10 | README・設定仕様 | [PRドラフト](documentation.md) |

各ファイルの「PR本文」部分を提出用に使用します。作成前の確認や承認状態は本文の外に残します。承認は対象を明示して行い、承認前にGitHubのDraft PRも作成しません。

## 次期Issue案

今回の5点は未実装です。各ファイルにはIssue案・完了条件・将来のPR本文の骨子を記載しています。既存PRの機能として扱いません。

- [Windowsを正式な実行対象として整理し、WSLへの誤依存と誤実行を防ぐ](../next-issues/01-platform-support.md)
- [共通モジュール・テスト・起動スクリプト・ローカル設定を分離する](../next-issues/02-project-layout.md)
- [CLI-Anythingが実行時に不要であることを整理する](../next-issues/03-cli-anything.md)
- [コーディングエージェント向けAGENTS.mdを追加する](../next-issues/04-agent-instructions.md)
- [新規環境で再現できるセットアップとトラブルシュートを整備する](../next-issues/05-setup-documentation.md)

推奨順: 対応環境の明文化 → ディレクトリ整理 → CLI-Anythingの依存整理 → AGENTS.md → 初回セットアップ文書の実証。CLI-Anythingの調査自体は先に進められます。

## 現状の結論

- 正式な実行確認はWindowsのCloudCompareとWindows Python。WSLは保存先として利用しているだけで、必須依存ではありません。非対応環境の診断は改善対象です。
- CLI-Anythingは現在の追跡実行コード・requirementsから参照されておらず、撮影に不要です。ローカルの別チェックアウトは無断削除しません。
- AGENTS.mdと新規環境セットアップ検証は次期Issueの範囲です。今回のドラフト作成では実装していません。
- データ、ログ、私用設定、個人パス、認証情報をPR本文へ添付しません。
