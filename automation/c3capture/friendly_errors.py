"""Japanese guidance with optional local diagnostic details."""
import errno
import json
import traceback


class UserError(ValueError):
    """A message that can be shown directly to the user."""


def describe_error(error, operation):
    if isinstance(error, (UserError, str)):
        return str(error)
    if isinstance(error, FileExistsError):
        path = str(error.filename or (error.args[0] if error.args else ''))
        if path.lower().endswith('.mp4.part'):
            return '動画の作業ファイルが残っています。別の撮影が実行中か確認し、必要なら別の保存先を選んでください。'
        return '同名のファイルまたはフォルダがあります。別の保存先やファイル名を指定してください。'
    if isinstance(error, FileNotFoundError):
        return '必要なファイルやフォルダが見つかりません。詳細に表示されるパスを確認してください。'
    if isinstance(error, PermissionError):
        return 'ファイルへのアクセスが拒否されました。アクセス権を確認し、保存時は書き込み可能な場所を選んでください。'
    if isinstance(error, OSError) and error.errno == errno.ENOSPC:
        return 'ディスクの空き容量が不足しています。保存先と一時フォルダのドライブを確認してください。'
    if isinstance(error, json.JSONDecodeError):
        return f'設定ファイルのJSONを読めません。{error.lineno}行目付近を修正するか、別の設定を開いてください。'
    if isinstance(error, TimeoutError):
        return f'{operation}が時間内に完了しませんでした。詳細を確認し、撮影の場合は短い区間で再試行してください。'
    return f'{operation}に失敗しました。「詳細を表示」で元のエラーを確認してください。'


def show_error(error, operation, parent=None):
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QMessageBox

    dialog = QMessageBox(QMessageBox.Warning, '設定・撮影の確認',
                         describe_error(error, operation), parent=parent)
    dialog.setTextFormat(Qt.PlainText)
    if isinstance(error, BaseException):
        dialog.setDetailedText(''.join(traceback.format_exception(
            type(error), error, error.__traceback__)))
    dialog.exec_()
