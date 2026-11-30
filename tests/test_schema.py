"""Tests du modèle de données unifié (moitrack/schema.py)."""
from moitrack.normalize import load
from moitrack.schema import build, check, platform_of, write
from tests.make_fixture import build as build_bsky
from tests.make_fixture_x import build as build_x, build_2026


def test_platforms_and_ids():
    assert platform_of("x:123") == "x" and platform_of("did:plc:abc") == "bluesky"


def test_unified_tables_from_x_and_bluesky(tmp_path):
    p1 = build_x(tmp_path / "x.jsonl")
    p2 = build_bsky(tmp_path / "b.jsonl")
    posts, accounts = load([p1, p2])
    t = build(posts, accounts)
    k = check(t)
    assert set(k["plateformes_posts"]) == {"x", "bluesky"}
    assert k["doublons"] == {"accounts": 0, "posts": 0} and k["posts_sans_auteur_connu"] == 0
    # la vidéo du semeur X est un média, rattaché à son post
    med = t["media"]
    seed = med[med["post_id"] == "https://x.com/i/status/9100"]
    assert list(seed["kind"]) == ["video"] and k["media_rattaches_a_un_post_connu"] == 1.0
    assert {"publie", "repond_a", "cite", "tague", "contient_media"} <= set(k["liens_par_type"])
    out = write(t, tmp_path / "store")
    assert (tmp_path / "store" / "posts.parquet").exists() and out["lignes"]["posts"] == len(posts)


def test_written_mentions_become_typed_edges(tmp_path):
    posts, accounts = load(build_2026(tmp_path / "r.jsonl"))
    e = build(posts, accounts)["edges"]
    tags = e[(e["type"] == "tague") & (e["src"] == "https://x.com/i/status/8100")]
    assert len(tags) == 6                                  # le post semeur tague 6 comptes


def test_video_duration_is_in_seconds(tmp_path):
    """twscrape donne la durée en millisecondes : le modèle unifié la stocke en secondes."""
    import json
    from tests.make_fixture_x import T0, tweet, user
    u = user(1, "a_test", T0, 0, 0)
    tw = tweet(1, u, T0, "x", video=True)
    tw["media"]["videos"][0]["duration"] = 58500
    f = tmp_path / "r.jsonl"
    f.write_text("\n".join(json.dumps({"platform": "x", **r}) for r in (
        {"kind": "profile", "data": u}, {"kind": "post", "data": tw, "role": "historique"})), encoding="utf-8")
    posts, accounts = load(f)
    assert build(posts, accounts)["media"]["duration_s"].iloc[0] == 58.5


def test_signature_version_is_read():
    from pathlib import Path
    from moitrack.detect import Signature
    root = Path(__file__).resolve().parents[1] / "signatures"
    assert Signature.load(root / "matriochka.yaml").version == 2
    assert Signature.load(root / "matriochka_v1.yaml").version == 1


def test_media_id_stable_across_video_variants():
    """Bug du 30 nov. : deux qualités d'une même vidéo X donnaient deux identifiants (texte lu décroché du post)."""
    from moitrack.schema import media_id
    a = "https://video.twimg.com/amplify_video/2125586743097204736/vid/avc1/320x568/qDwIz6lRb8KY_-5P.mp4?tag=14"
    b = "https://video.twimg.com/amplify_video/2125586743097204736/vid/avc1/480x852/HStggU5ORSB7EqBh.mp4?tag=14"
    c = "https://video.twimg.com/ext_tw_video/999/pu/vid/avc1/640x360/x.mp4"
    assert media_id("x", a) == media_id("x", b) != media_id("x", c)
    assert media_id("x", "https://pbs.twimg.com/media/A.jpg?name=small") == media_id("x", "https://pbs.twimg.com/media/A.jpg")
    assert media_id("telegram", "tg://chaine/1") != media_id("telegram", "tg://chaine/2")
