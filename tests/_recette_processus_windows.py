# -*- coding: utf-8 -*-
"""Contrôle des processus du SEUL binaire fictif installé sur le runner.
Aucun accès au poste de production. Aucun arrêt de processus dans ce module.
"""
import os
from pathlib import Path
import time

import psutil


def _cible(executable):
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Recette processus réservée au runner Windows")
    temporaire = os.environ.get("RUNNER_TEMP")
    if not temporaire:
        raise RuntimeError("RUNNER_TEMP absent")
    cible = Path(executable).resolve()
    if (Path(temporaire).resolve() not in cible.parents
            or cible.name.lower() != "noethys.exe" or not cible.is_file()):
        raise RuntimeError("Binaire hors périmètre de recette")
    return os.path.normcase(str(cible))


def processus_restants(executable):
    """Recense le parent et tous les enfants portant exactement cette image."""
    cible = _cible(executable)
    lignes = []
    for proc in psutil.process_iter(["pid", "ppid", "name", "exe"]):
        try:
            infos = proc.info
            if (infos.get("name") or "").lower() != "noethys.exe":
                continue
            image = infos.get("exe")
            if not image:
                # Ne jamais donner un faux PASS si l'image n'est pas lisible.
                if proc.is_running():
                    raise RuntimeError("Image Noethys non vérifiable, PID %s" % proc.pid)
                continue
            if os.path.normcase(os.path.abspath(image)) == cible:
                lignes.append((infos["pid"], infos["ppid"]))
        except psutil.NoSuchProcess:
            continue
    return sorted(lignes)


def attendre_aucun(executable, phase, delai=12):
    """Trois relevés vides consécutifs ; aucun taskkill ni Stop-Process."""
    fin = time.monotonic() + delai
    vides = 0
    restants = []
    while time.monotonic() < fin:
        restants = processus_restants(executable)
        vides = 0 if restants else vides + 1
        if vides >= 3:
            print("FERMETURE_PROCESSUS_PASS", phase, "restants=0", flush=True)
            return
        time.sleep(0.25)
    raise AssertionError("Processus Noethys résiduels (%s) : PID/PPID=%r" %
                         (phase, restants))
