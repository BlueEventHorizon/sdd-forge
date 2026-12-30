"""利用者のファイルの改行を保って書き換えるための共通処理。

読み書きは `newline=""` で行い（改行を変換しない）、行を足すときは `detect_newline` の値を使う。
"""


def detect_newline(text):
    """最初の改行の形（CRLF か LF）を返す。改行が無ければ LF。"""
    index = text.find("\n")
    return "\r\n" if index > 0 and text[index - 1] == "\r" else "\n"
