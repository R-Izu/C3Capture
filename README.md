# ClaudeCompare

CloudCompareで点群を選択し、共通の回転経路でプレビューして、点群ごとのMP4を作るPythonツールです。静止画の保存も選択できます。

- 任意名・任意個数の点群と、ネストしたDB Treeのグループに対応
- 既存シーンへの接続、またはディレクトリ階層を保ったファイル読み込み
- 階層ツリーからグループ・個々の点群・全体を選択
- 点群単位、小グループ、指定した祖先階層、選択した全点群で画角を共有
- 回転軸・角度・秒数・解像度・fpsを指定し、XYZ軸付きプレビューで確認
- シーン階層下に点群ごとのMP4を保存。既定では動画だけを残す

> この説明はIssue #1〜#9を組み合わせた実装を対象とします。各機能は個別ブランチへpush済みで、mainへの統合前です。対応ブランチは末尾の表を参照してください。単独のブランチには他のIssueの機能は含まれません。

## 動作環境

Windows・CloudCompare 2.13.2で検証しています。次を用意してください。

1. CloudCompare本体とPythonRuntimeプラグイン
2. FFmpegとffprobe。同じフォルダに置き、PATHに追加
3. Windows側の起動用Pythonと依存ライブラリ

```powershell
python -m pip install -r requirements.txt
```

起動用PythonとCloudCompare付属Pythonは別環境です。`pycc`はCloudCompare内で使うため、起動用Pythonへインストールする必要はありません。Animationプラグインは不要です。Linux/macOSでの起動は未検証です。

## ディレクトリ構造を保ってインポートする

WindowsのPowerShellで、リポジトリのフォルダから実行します。

```powershell
python automation/launch.py --input-dir "D:\point-clouds"
```

`--input-dir`には、残したい階層の一つ上のフォルダを指定します。指定フォルダ自体の名前は階層に追加しません。例えば次の構成なら、`D:\point-clouds`を指定します。

```text
D:\point-clouds\
├─ category_A\
│  ├─ sample_01\
│  │  ├─ input.ply
│  │  ├─ pred.ply
│  │  └─ gt.ply
│  └─ sample_02\
│     └─ scan.ply
└─ category_B\
   └─ sample_03\
      └─ reference.pcd
```

新しいCloudCompareを起動し、`category_A → sample_01 → input.ply`のようにDB Treeへ配置して設定画面を開きます。同じディレクトリ内のファイルが同じ撮影グループになります。input/pred/GTという名前や3点セットは必須ではありません。

CloudCompareの実行ファイルも指定する場合は、次を使います。

```powershell
python automation/launch.py --input-dir "D:\point-clouds" --exe "D:\Applications\CloudCompare\CloudCompare.exe"
```

空白を含むパスは引用符で囲んでください。入力先はWindows側からアクセスできるドライブパスやUNCパスを指定します。WSLのデータも、Windowsからアクセスできる共有パスで指定します。

対応拡張子は `.ply` / `.pcd` / `.las` / `.laz` / `.xyz` / `.asc` / `.txt` / `.e57` / `.bin` です。実際に読める形式はCloudCompareのフィルターにも依存します。空のフォルダや対応外ファイルは取り込みません。BIN等のファイル内部の階層はファイルローダーに従います。

起動時の引数は以下のとおりです。回転や動画の秒数は起動後の設定画面で指定します。

| 引数 | 用途 |
| --- | --- |
| `--input-dir PATH` | ディレクトリを再帰的に読み込み、階層を保持 |
| `--exe PATH` | CloudCompare実行ファイルの場所。未指定なら環境変数`CLOUDCOMPARE_EXE`、PATH、標準インストール先の順で検出 |
| `--no-viewer` | 設定画面を自動表示せずCloudCompareを起動。`--input-dir`とは併用不可 |
| `--script PATH` | CLI用の処理スクリプトを実行。GUI撮影用ではなく、`--input-dir`とも併用不可 |
| `--help` | 引数の説明を表示 |

ランチャーは撮影プラグインの検索先を利用者のCloudCompare設定へ追加し、既存の検索先を保持します。初回は `automation/job.json`、ディレクトリ起動では `automation/job_directory.json` をローカルに作成します。

## 既に開いているシーンを使う

点群をインポートして手動でグループ化済みの場合は、そのCloudCompareの **Python Plugin → File Runner** から、リポジトリ内の `automation/attach_scene.py` を実行します。引数は不要です。

現在のDB Treeを読み込み、設定画面を開きます。既存の点群の配置は変更しません。DB Treeを変更したら、設定画面の取り込みボタンで更新してください。

コード更新後に同じセッションで使い続ける場合は、撮影設定画面を閉じて `attach_scene.py` を再実行します。プレビュー開始時には処理モジュールも再読み込みします。

## 選択・プレビュー・撮影

1. ツリーで対象を選択します。親グループで一括選択、点群ごとの選択、全選択・全解除ができます。選択数と作成予定の動画本数を表示します。
2. 回転区間の軸・角度・秒数を指定します。例えば360度を3秒から12秒に変えると、4倍ゆっくり回ります。任意軸は `1,1,1` のように指定します。
3. 解像度・fps・保存先を指定し、プレビューを確認します。
4. 必要に応じて静止画保存を選び、「設定を保存して動画を撮影」を実行します。

画角・表示・ループは、既定で閉じた「詳細設定」にあります。画角の共有範囲もここで変更します。前回選んだ保存先はアプリ設定に記憶します。

プレビュー左下のXYZ軸はカメラの向きに連動し、動画には追加しません。プレビュー・撮影中は選択BoundingBoxを隠し、終了後に選択・表示・カメラを復元します。

プレビューは最大640×360程度で描画しますが、点群は間引きません。点数やCPU・GPU負荷、毎フレームの画像保存・読み込みによってカクつくことがあります。撮影は各フレームを順番に生成するため、プレビューのフレーム飛びをそのまま動画に記録する方式ではありません。

## 出力

上記のディレクトリ例で保存先を `D:\renders` にすると、既定では次の構成になります。

```text
D:\renders\
└─ category_A\
   ├─ sample_01\
   │  ├─ input.mp4
   │  ├─ pred.mp4
   │  └─ gt.mp4
   └─ sample_02\
      └─ scan.mp4
```

選択した各点群について1本ずつ作成します。実行日時のフォルダは挟みません。静止画を選ぶと回転区間境界のPNG、診断保存を選ぶとJSON・ログも残します。既存動画は上書きしないため、再撮影では別の保存先を選んでください。

詳細は [操作・設定仕様](automation/README.md) を参照してください。

## 検証とローカルファイル

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s automation -p "test_*.py"
python automation/verify_video_pipeline.py
```

ユニットテストにはCloudCompare本体は不要です。最後のコマンドはFFmpegでH.264動画の生成・全デコード・上書き保護を検証します。点群描画・設定画面はCloudCompare内での確認も必要です。デモデータを作る場合は `python automation/prepare_demo.py` を実行します。

実点群、生成動画、ローカル設定JSON、実行ログはGit管理から除外します。ローカル設定には絶対パス等が含まれるため、公開しないでください。CloudCompare、PythonRuntime、FFmpeg、実点群は同梱しません。リポジトリの配布ライセンスは未設定です。

## 機能と対応ブランチ

統合順は **#1 → #4 → #2 → #3 → #5 → #6 → #9 → #8 → #7** です。各ブランチはmainから独立して作成しており、組み合わせる際に設定画面の競合解消が必要です。ローカルの `integration/issue-1-through-9` は全機能の確認用です。

| Issue | 内容 | ブランチ |
| --- | --- | --- |
| #1 | 任意名・任意個数の点群検出 | `issue/1-generic-scene-groups` |
| #4 | 階層表示・選択・動画本数 | `issue/4-hierarchy-selection` |
| #2 | 共通画角の適用範囲 | `issue/2-framing-scope` |
| #3 | ディレクトリ階層の読み込み | `issue/3-directory-entrypoint` |
| #5 | 出力階層・任意の付属ファイル | `issue/5-output-layout` |
| #6 | プレビューのXYZ軸 | `issue/6-preview-axes` |
| #9 | 選択枠の非表示と復元 | `issue/9-hide-selection-boxes` |
| #8 | 保存先の記憶 | `issue/8-remember-output-folder` |
| #7 | 詳細設定の折りたたみ | `issue/7-simplify-settings` |
