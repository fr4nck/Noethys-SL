# -*- coding: utf-8 -*-
"""Recette L5 sur la copie réelle isolée (agrégats uniquement).

1. Contrôle et propositions (lecture seule, mode=ro), date de départ
   01/09/2025 injectée par vue TEMP : lots réels et hypothétiques, exercice,
   cotisations antérieures non facturées, cohérence janvier 2027
   (propositions / courantes / personnes distinctes, recoupements).
2. Sélection réelle des lignes de facture (UTILS_Facturation.GetDonnees) sur
   une COPIE JETABLE de la copie privée (aucune écriture attendue ; la copie
   jetable est supprimée) : ancienne règle (année civile, BUG-009) contre
   règle L5 (exercice de l'unité).
Usage : py -3.10 -I docs/diagnostics/recette_L5_copie_reelle.py <copie.sqlite> <dossier_temporaire>
"""
import collections
import datetime
import os
import shutil
import sqlite3
import sys

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(RACINE, "noethys"), os.path.join(RACINE, "tests")]
from Utils import UTILS_Adhesions as A  # noqa: E402
from Utils import UTILS_Adhesions_echeances as E  # noqa: E402

D = datetime.date
LOTS = [
    ("ALSH novembre (157)", D(2026, 12, 1), D(2026, 11, 1), D(2026, 11, 30), [1, 68]),
    ("ALSH decembre facture en janvier (hyp.)", D(2027, 1, 5), D(2026, 12, 1), D(2026, 12, 31), [1, 68]),
    ("ALSH janvier 2027 (hyp., 03/02)", D(2027, 2, 3), D(2027, 1, 1), D(2027, 1, 31), [1, 68]),
    ("ALSH aout 2027 facture en septembre (hyp.)", D(2027, 9, 6), D(2027, 8, 1), D(2027, 8, 31), [1, 68]),
]


def controle(base):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    cn.execute("CREATE TEMP VIEW parametres AS SELECT IDparametre, categorie, nom, parametre FROM main.parametres "
               "UNION ALL SELECT -1, 'noethys_sl_adhesions_controle', 'type_1_debut', '2025-09-01'")
    for nom, ref, debut, fin, acts in LOTS:
        cache = {}

        def lt(req):
            if req not in cache:
                cache[req] = tuple(lire(req))
            return cache[req]
        r = E._proposer(debut, fin, ref, min(ref, fin), acts, None, lire=lire,
                        acces=A._Lecteur(lire), acces_titulaire=A._Lecteur(lt))
        props = r["propositions"]
        cles = [E.CleProposition(p) for p in props]
        print("\n== %s : mode %s, exercice %s -> %s (%s)" % (nom, r["mode"], r["exercice"][0], r["exercice"][1],
                                                         r["exercice"][2]))
        print("   propositions %d %s | doublons %d | montants %s | a verifier %s"
              % (len(props), dict(collections.Counter(p["categorie"] for p in props)), len(cles) - len(set(cles)),
                 dict(collections.Counter(p["montant"] for p in props)),
                 dict(collections.Counter(a["motif"] for a in r["a_verifier"]))))
        print("   cotisations anterieures non facturees des payeurs du lot : %d (verrouillees %d)"
              % (len(r["cotisations_anterieures"]), sum(1 for c in r["cotisations_anterieures"] if c["verrouillee"])))
        if nom.startswith("ALSH janvier"):
            courantes = {p["IDtitulaire"] for p in props if p["categorie"] == "courante"}
            anterieures = {p["IDtitulaire"] for p in props if p["categorie"] == "anterieure"}
            texte, synthese = E.TexteAnomalies(r)
            print("   COHERENCE : %d propositions = %d courantes + %d anterieures ; personnes distinctes %d"
                  " = %d (courantes) + %d (anterieures seules) ; recoupement courante+anterieure : %d ;"
                  " personnes signalees dans la boite : %d"
                  % (len(props), sum(1 for p in props if p["categorie"] == "courante"),
                     sum(1 for p in props if p["categorie"] == "anterieure"), len(courantes | anterieures),
                     len(courantes), len(anterieures - courantes), len(courantes & anterieures), len(synthese)))


def facturation(base, dossier):
    os.makedirs(dossier, exist_ok=True)
    jetable = os.path.join(dossier, "copie_jetable_L5.sqlite")
    shutil.copyfile(base, jetable)
    try:
        import wx
        _app = wx.GetApp() or wx.App(False)
        from _fixtures_noethys_db import RedirectionGestionDB
        from Utils import UTILS_Facturation as F
        empreinte = lambda: sqlite3.connect(jetable).execute(
            "SELECT COUNT(*), SUM(IDfacture IS NULL) FROM prestations").fetchone()
        avant = empreinte()
        with RedirectionGestionDB(jetable):
            for nom, debut, fin, anterieure in (
                    ("Janvier 2027 avec prestations anterieures depuis le 01/12/2026", D(2027, 1, 1), D(2027, 1, 31),
                     D(2026, 12, 1)),
                    ("Decembre 2026", D(2026, 12, 1), D(2026, 12, 31), None)):
                cotis = {}
                for regle, fonction in (("ancienne (annee civile)", lambda par, f, ref=None: (
                        D(min(f, datetime.date.today()).year, 1, 1), D(min(f, datetime.date.today()).year, 12, 31),
                        "annee_civile")), ("L5 (exercice d'unite)", F._ExerciceCotisationsFacturation)):
                    orig = F._ExerciceCotisationsFacturation
                    F._ExerciceCotisationsFacturation = fonction
                    try:
                        comptes = F.Facturation().GetDonnees(
                            liste_activites=[1, 68], date_debut=debut, date_fin=fin, date_edition=fin,
                            prestations=["consommation", "cotisation"], date_anterieure=anterieure)
                    finally:
                        F._ExerciceCotisationsFacturation = orig
                    lignes = sqlite3.connect(jetable).execute(
                        "SELECT IDprestation FROM prestations WHERE categorie='cotisation'").fetchall()
                    ids = {l[0] for l in lignes}
                    cotis[regle] = sorted(i for c in comptes.values() for i in c["listeIDprestations"] if i in ids)
                print("\n== GetDonnees %s : cotisations retenues : %s"
                      % (nom, {k: len(v) for k, v in cotis.items()}))
        print("   ecritures pendant la recette : %s" % ("aucune" if empreinte() == avant else "ECRITURE DETECTEE"))
    finally:
        os.remove(jetable)


if __name__ == "__main__":
    controle(sys.argv[1])
    facturation(sys.argv[1], sys.argv[2])
