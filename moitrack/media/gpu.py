"""Accès à la carte graphique (GTX 1080) pour Whisper et l'OCR.

Les bibliothèques CUDA 12 (cuBLAS, cuDNN 9) sont installées par pip (paquets nvidia-cublas-cu12,
nvidia-cudnn-cu12) : sous Windows, il faut ajouter leurs dossiers `bin` au chemin de recherche des DLL
AVANT de charger CTranslate2 / onnxruntime.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_done = False


def setup_cuda() -> list[str]:
    global _done
    found = []
    for base in map(Path, sys.path):
        nv = base / "nvidia"
        if nv.is_dir():
            for d in nv.glob("*/bin"):
                found.append(str(d.resolve()))
    if not _done:
        for d in found:
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(d)
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
        _done = True
    return found


def cuda_available() -> bool:
    try:
        setup_cuda()
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False
