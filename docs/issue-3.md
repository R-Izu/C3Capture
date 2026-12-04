# 階層ディレクトリからの起動

`python automation/launch.py --input-dir "D:\point-clouds"` で再帰的にファイルを読み込み、DB Treeと撮影設定にディレクトリ階層を反映します。

既存シーンはFile Runnerの `automation/attach_scene.py` から開始します。ディレクトリ起動のローカル設定は `automation/job_directory.json` に保存され、Git管理から除外されます。

## 検証

ディレクトリ検出テストを実施。CloudCompare実機でDB Tree作成、階層参照の再検出を確認。任意名の既存シーン検出には #1 が必要です。

実データでの見た目・操作感は利用者の環境でも確認してください。
