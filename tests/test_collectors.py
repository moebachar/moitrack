"""Tests du socle des collecteurs : limiteur de débit (horloge simulée, aucune requête réelle)."""
import pytest

from moitrack.collectors.base import BUDGETS, BudgetEpuise, RateLimiter, read_access


class FakeClock:
    def __init__(self):
        self.t = 1_800_000_000.0
        self.slept = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.slept += s
        self.t += s


def test_min_interval_is_respected(tmp_path):
    clk = FakeClock()
    rl = RateLimiter("tumblr", tmp_path / "c.json", clock=clk, sleep=clk.sleep)
    for _ in range(3):
        rl.wait()
    assert clk.slept >= 2 * BUDGETS["tumblr"]["intervalle_s"]      # 3 requêtes : au moins 2 attentes de 8 s


def test_daily_budget_survives_restart(tmp_path):
    clk = FakeClock()
    store = tmp_path / "c.json"
    BUDGETS["test"] = {"intervalle_s": 0.0, "par_heure": 100, "par_jour": 3}
    try:
        RateLimiter("test", store, clock=clk, sleep=clk.sleep).wait()
        RateLimiter("test", store, clock=clk, sleep=clk.sleep).wait()   # « redémarrage » : nouvel objet
        RateLimiter("test", store, clock=clk, sleep=clk.sleep).wait()
        with pytest.raises(BudgetEpuise):
            RateLimiter("test", store, clock=clk, sleep=clk.sleep).wait()
    finally:
        BUDGETS.pop("test")


def test_read_access_ignores_comments_and_empty(tmp_path):
    f = tmp_path / "a.local"
    f.write_text("# commentaire\ncle_a = valeur  # note\ncle_vide =\n", encoding="utf-8")
    assert read_access(f) == {"cle_a": "valeur"}


def test_tumblr_post_normalizes(tmp_path):
    """Un post Tumblr (format de l'API v2) passe dans le modèle commun : texte sans HTML, photo, reblog."""
    import json
    from moitrack.normalize import load
    from moitrack.schema import build, check
    post = {"id_string": "1", "blog_name": "sans-titre-123", "post_url": "https://sans-titre-123.tumblr.com/post/1",
            "type": "photo", "timestamp": 1795600000, "tags": ["glucksmann"],
            "caption": "<p>Cette affaire nuit &agrave; la r&eacute;putation</p>",
            "photos": [{"original_size": {"url": "https://64.media.tumblr.com/a.jpg", "width": 500, "height": 800},
                        "alt_sizes": [{"url": "https://64.media.tumblr.com/a_100.jpg"}]}],
            "reblogged_from_url": "https://autre.tumblr.com/post/9", "reblogged_from_name": "autre"}
    blog = {"name": "sans-titre-123", "title": "Sans titre", "posts": 3, "description": ""}
    f = tmp_path / "t.jsonl"
    f.write_text("\n".join(json.dumps({"platform": "tumblr", **r}) for r in (
        {"kind": "post", "data": post, "role": "tag"}, {"kind": "profile", "data": blog})), encoding="utf-8")
    p, a = load(f)
    r = p.iloc[0]
    assert r["text"] == "Cette affaire nuit à la réputation" and r["embed_type"] == "quote+images"
    assert r["quote_author"] == "tumblr:autre" and str(r["created_at"]).startswith("2026-")
    assert a.set_index("did").loc["tumblr:sans-titre-123", "display_name"] == "Sans titre"
    k = check(build(p, a))
    assert k["media_par_type"] == {"photo": 1} and k["plateformes_posts"] == {"tumblr": 1}


def test_telegram_message_normalizes(tmp_path):
    import json
    from moitrack.normalize import load
    from moitrack.schema import build, check
    msg = {"id": 42, "channel": "zspecialnews", "date": "2026-11-24T10:00:00+00:00", "text": "Voir https://exemple.fr/a",
           "views": 1200, "forwards": 3, "media": "MessageMediaDocument", "media_kind": "video", "duration_s": 55,
           "urls": ["https://www.exemple.fr/a"], "fwd_from_channel": 777, "reply_to": None}
    f = tmp_path / "tg.jsonl"
    f.write_text("\n".join(json.dumps({"platform": "telegram", **r}) for r in (
        {"kind": "profile", "data": {"username": "zspecialnews", "id": 1, "title": "Z news", "date": "2022-01-01T00:00:00+00:00"}},
        {"kind": "post", "data": msg, "role": "chaine"})), encoding="utf-8")
    p, a = load(f)
    r = p.iloc[0]
    assert r["uri"] == "https://t.me/zspecialnews/42" and r["embed_type"] == "video"
    assert r["link_domains"] == ["exemple.fr"] and r["quote_author"] == "telegram:id:777"
    k = check(build(p, a))
    assert k["media_par_type"] == {"video": 1} and k["posts_sans_auteur_connu"] == 0


def test_tumblr_blog_names_from_screenshot_layout():
    """Seul le mot à gauche d'un bouton « Follow », sur la même ligne, est un nom de blog (pas les mots du texte)."""
    from moitrack.collectors.tumblr import blog_names_from_lines
    lines = [{"text": "russellsaishinwoods", "box": [40, 50, 140, 62]}, {"text": "Follow", "box": [160, 52, 190, 64]},
             {"text": "5h", "box": [40, 66, 52, 76]},
             {"text": "shooting in Krakow", "box": [40, 300, 200, 315]},
             {"text": "dawnkanshifuhersch", "box": [250, 50, 350, 62]}, {"text": "Follow", "box": [370, 51, 400, 63]},
             {"text": "Gunman Opens Fire", "box": [250, 400, 360, 412]}, {"text": "Follow", "box": [380, 600, 410, 612]}]
    assert blog_names_from_lines(lines) == ["russellsaishinwoods", "dawnkanshifuhersch"]


def test_tumblr_reblog_sources():
    from moitrack.collectors.tumblr import reblog_sources
    p = {"blog_name": "a", "reblogged_from_name": "b", "reblogged_root_name": "c",
         "trail": [{"blog": {"name": "d"}}, {"blog": {"name": "a"}}]}
    assert reblog_sources(p) == {"b", "c", "d"}
