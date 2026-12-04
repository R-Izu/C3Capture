# ClaudeCompare

CloudCompareで複数の点群を共通の画角・回転経路で撮影し、静止画とループ可能なMP4を作るPythonツールです。

- 読み込み済みのDB Treeから、大グループ → 小グループ → input / pred / GT の組を検出
- 小グループ内の全点群が回転中も収まる共通画角を自動計算
- 設定画面で回転軸・角度・秒数・解像度・fpsを指定し、プレビューしてから撮影
- ローカルで動画を生成・検証し、指定先へ保存（共有フォルダにも対応）

## 動作環境

動作確認済みの環境はWindows、CloudCompare 2.13.2です。

利用者側で次を用意してください。

1. CloudCompare本体とPythonプラグイン（PythonRuntime）
2. FFmpegとffprobe。両方を同じフォルダに置き、PATHに追加
3. 起動用のPythonと、次の依存ライブラリ

```powershell
python -m pip install -r requirements.txt
```

起動用PythonとCloudCompare付属Pythonは別の環境です。`pycc`はCloudCompare内で使うため、通常のPythonへインストールする必要はありません。
Animationプラグインはこのツールの動画出力には使いません。
Windows向けランチャーを含むため、Linux/macOSでの動作は未検証です。

## 使い方

リポジトリのフォルダで実行します。

```powershell
python automation/prepare_demo.py
python automation/launch.py
```

初回は設定例からローカル用の `automation/job.json` が作られます。
CloudCompareの場所を指定する場合は次を使います。

```powershell
python automation/launch.py --exe "D:\Applications\CloudCompare\CloudCompare.exe"
```

ランチャーは撮影用プラグインの検索先を利用者のCloudCompare設定へ追加します。既存の検索先は保持します。

既に点群を整理したCloudCompareが開いている場合は、**そのウィンドウのPython Plugin → File Runner** から `automation/attach_scene.py` を実行してください。
新しいCloudCompareを起動せず、現在のグループを使って撮影できます。

設定画面で対象グループを選び、回転区間の秒数を編集し、プレビューしてから動画を出力します。
例えば360度の回転を3秒から12秒に変更すると、同じ回転が4倍ゆっくりになります。
詳しくは [操作・設定仕様](automation/README.md) を参照してください。

## Gitで管理するもの

コード・テスト・設定例・導入手順を管理します。
実点群、生成動画、個人の設定JSON、共有先のパス、実行ログは `.gitignore` で除外します。
ローカルの `CLI-Anything` は別のリポジトリなので、このリポジトリには含めません。
既存のデータや設定を削除する処理はありません。

## 検証

```powershell
python -m pip install -r requirements-dev.txt
python automation/prepare_demo.py
python -m unittest discover -s automation -p "test_*.py"
python automation/verify_video_pipeline.py
```

ユニットテストにはCloudCompare本体は不要です。最後のコマンドは実際のFFmpegを使って動画生成とデコードを検証します。
設定画面・点群描画はCloudCompare内での動作確認も必要です。

## 公開について

CloudCompare、PythonRuntime、FFmpeg、実点群は同梱しません。
このリポジトリの配布ライセンスはまだ設定していません。外部公開前に決めてください。
