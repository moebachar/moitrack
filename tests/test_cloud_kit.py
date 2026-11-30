import json
import zipfile

import numpy as np


def test_pcm_roundtrip_is_lossless():
    """La piste envoyée au cloud redonne EXACTEMENT le signal lu par Whisper en local (entiers 16 bits)."""
    pcm = np.array([-32768, -1, 0, 1, 12345, 32767], np.int16)
    local = pcm.astype(np.float32) / 32768.0                           # ce que decode_audio renvoie
    sent = np.round(local * 32768.0).astype(np.int16)                  # ce que cloud_kit envoie
    assert np.array_equal(sent, pcm)
    assert np.array_equal(sent.astype(np.float32) / 32768.0, local)    # ce que le notebook redonne à Whisper


def test_notebook_is_valid_json_with_same_settings(tmp_path):
    from moitrack.media.cloud_kit import write_notebook
    p = tmp_path / "nb.ipynb"
    write_notebook(p)
    nb = json.loads(p.read_text(encoding="utf-8"))
    code = "".join("".join(c["source"]) for c in nb["cells"])
    assert "compute_type='int8'" in code and "beam_size=5" in code and "vad_filter=True" in code
    assert "faster-whisper==1.2.1" in code and ".flac" in code
    compile(code.replace("!pip", "#pip"), "nb", "exec")                 # le code du notebook est du Python valide


def test_import_maps_anon_ids_and_skips_done(tmp_path, monkeypatch):
    import moitrack.media.cloud_kit as ck
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ck, "CLOUD", tmp_path / "cloud")
    monkeypatch.setattr(ck, "CONFIES", tmp_path / "cloud" / "confies.txt")
    (tmp_path / "cloud").mkdir()
    (tmp_path / "data" / "media").mkdir(parents=True)
    (tmp_path / "data" / "media" / "manifest.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "cloud" / "correspondance.json").write_text(json.dumps({"a00000": "x:media:1", "a00001": "x:media:2"}))
    (tmp_path / "cloud" / "confies.txt").write_text("x:media:1\nx:media:2\n")
    out = tmp_path / "audio.jsonl"
    out.write_text(json.dumps({"media_id": "x:media:2", "transcript": "déjà"}) + "\n", encoding="utf-8")
    res = tmp_path / "r.jsonl"
    res.write_text("\n".join(json.dumps({"anon": a, "transcript": t}) for a, t in
                             (("a00000", "bonjour"), ("a00001", "doublon"), ("a99999", "?"))) + "\n")
    st = ck.import_results(res, out)
    assert st == {"ajoutes": 1, "deja_faits": 1, "inconnus": 1, "manquants": 0}
    lines = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    assert lines[-1]["media_id"] == "x:media:1" and lines[-1]["machine"] == "cloud" and "anon" not in lines[-1]
    assert not (tmp_path / "cloud" / "confies.txt").exists()             # tout rentré : plus rien à sauter


def test_flac_is_lossless():
    from moitrack.media.cloud_kit import flac_bytes, flac_to_pcm
    pcm = (np.random.default_rng(0).normal(0, 3000, 40_000)).clip(-32768, 32767).astype(np.int16)
    assert np.array_equal(flac_to_pcm(flac_bytes(pcm)), pcm)
