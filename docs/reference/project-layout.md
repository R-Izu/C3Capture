# 構成と動作確認

| 場所 | 役割 |
| --- | --- |
| `automation/launch.py` | Windows側のPythonで実行する起動スクリプト |
| `automation/attach_scene.py` | CloudCompareのFile Runnerから既存シーンに接続するスクリプト |
| `automation/plugins/` と `automation/capture_*.py` | PythonRuntimeから起動するプラグイン、撮影ビューア、撮影処理 |
| `automation/c3capture/` | カメラ計算、点群の階層、設定、出力、動画生成などの共通モジュール |
| `automation/job.example.json` | 初回起動時に使う設定例。ローカルの設定JSONは同じディレクトリに保持する |
| `tests/` と `tests/integration/` | ユニットテストと外部ツールを使う統合テスト |
| `docs/` | 利用・運用・技術リファレンス |

## 動作確認

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -t . -p "test_*.py"
python -m tests.integration.verify_video_pipeline
python automation/launch.py --help
```

Windows CIはGUIなしでユニットテストとFFmpeg検証を行います。CloudCompare本体で確認するときは、既存シーンへの接続とディレクトリ入力をそれぞれ実行し、DB Treeの階層・対象選択・プレビュー・MP4出力を確認してください。

## 実装で分かったこと

- 起動用PythonとPythonRuntimeのPythonは別です。CloudCompare側の既存ウィンドウへ接続するには、CloudCompareのFile Runnerから起動します。WSLはソースやデータを保持する場所として使えますが、描画用ランチャーはWindows側で実行します。
- Python側で作成したDB Treeグループは、PythonRuntimeのセッション中に参照を保持します。ディレクトリ入力の検証では、読み込み直後の表示に加えて、取り込み後の階層を再検出できることも確認します。
- 起動中のCloudCompareには古いPythonモジュールが残る場合があります。作業中の更新後に挙動が古い場合は設定画面を開き直し、モジュールの配置を変えた更新後はCloudCompareを再起動してください。
- MP4生成は一時フォルダで完了させ、検証してから出力先へコピーします。画面が重い場合は、プレビューの間引きと、全フレームを処理する本撮影の所要時間を分けて確認します。
