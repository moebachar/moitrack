import json

import pandas as pd

from moitrack.media.telegram_web import download, page_url, parse

PAGE_VIDEO = ('<div class="tgme_widget_message_video_player"><i class="tgme_widget_message_video_thumb" '
              "style=\"background-image:url('https://cdn.example/t.jpg')\"></i>"
              '<video src="https://cdn.example/v.mp4?token=a&amp;b=1" class="tgme_widget_message_video"></video></div>')
PAGE_GROS = ("<i class=\"tgme_widget_message_video_thumb\" style=\"background-image:url('https://cdn.example/t.jpg')\"></i>"
             "<div>Media is too big</div>")
PAGE_PHOTO = ("<a class=\"tgme_widget_message_photo_wrap blured\" style=\"width:10px;"
              "background-image:url('https://cdn.example/p.jpg')\" href=\"https://t.me/c/1?single\"></a>")


def test_page_url():
    assert page_url("tg://chaine/42") == "https://t.me/chaine/42?embed=1&mode=tme&single=1"


def test_parse():
    assert parse(PAGE_VIDEO, "video") == ("https://cdn.example/v.mp4?token=a&b=1", "ok")
    assert parse(PAGE_GROS, "video") == ("https://cdn.example/t.jpg", "miniature")
    assert parse(PAGE_PHOTO, "photo") == ("https://cdn.example/p.jpg", "ok")
    assert parse("<html>rien</html>", "photo") == (None, "absent")


class _Resp:
    def __init__(self, text="", content=b"", status=200):
        self.text, self.content, self.status_code, self.headers = text, content, status, {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class _Session:
    headers: dict = {}

    def __init__(self):
        self.calls = []

    def get(self, url, timeout=0):
        self.calls.append(url)
        if "t.me/c/1" in url:
            return _Resp(text=PAGE_VIDEO)
        if "t.me/c/2" in url:
            return _Resp(text="<html></html>")
        return _Resp(content=b"FICHIER")


class _RL:
    n = 0

    def wait(self):
        self.n += 1


def test_download_resumable(tmp_path):
    todo = pd.DataFrame([{"media_id": "telegram:media:a", "kind": "video", "url": "tg://c/1"},
                         {"media_id": "telegram:media:b", "kind": "photo", "url": "tg://c/2"}])
    rl = _RL()
    st = download(todo, tmp_path, session=_Session(), rl=rl)
    assert st["ok"] == 1 and st["absent"] == 1 and rl.n == 3      # 2 pages + 1 fichier, chacun compté
    man = [json.loads(l) for l in (tmp_path / "manifest.jsonl").open(encoding="utf-8")]
    assert man[0]["etat"] == "ok" and (tmp_path / "telegram_media_a.mp4").read_bytes() == b"FICHIER"
    st2 = download(todo, tmp_path, session=_Session(), rl=_RL())   # reprise : rien n'est refait
    assert st2["deja_faits"] == 2 and st2["ok"] == 0
