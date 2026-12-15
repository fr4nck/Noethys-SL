# -*- coding: utf-8 -*-
"""Audit 14/12/2026 - rejoue le moteur REEL de controle de facturation
(UTILS_Adhesions_echeances._proposer, code wx 4eaaf4c8) sur une copie isolee
ouverte en LECTURE SEULE (mode=ro). Aucune ecriture : les vues TEMP de
reconstitution vivent dans la base temporaire de la connexion.

Usage : python -I simuler_lots_reels.py <copie.sqlite>
Sortie : agregats uniquement (nombres de propositions / a_verifier par motif).
"""
import collections, datetime, os, sqlite3, sys

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(RACINE, "noethys"))
from Utils import UTILS_Adhesions as A            # noqa: E402
from Utils import UTILS_Adhesions_echeances as E  # noqa: E402

D = datetime.date
# Lots réellement émis (table factures/lots_factures de la copie)
LOTS = [
    ("ALSH septembre (lot 152)", D(2026, 10, 1), D(2026, 9, 1), D(2026, 9, 30), [1, 68]),
    ("EMS 2026-2027 (lot 153)", D(2026, 10, 15), D(2026, 9, 1), D(2027, 8, 31), [58]),
    ("Sport sante (lot 154)", D(2026, 10, 15), D(2026, 9, 1), D(2027, 8, 31), [71, 69, 70]),
    ("ALSH octobre (lot 156)", D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31), [1, 68]),
    ("ALSH novembre (lot 157)", D(2026, 12, 1), D(2026, 11, 1), D(2026, 11, 30), [1, 68]),
    # Hypothétiques (non émis)
    ("HYPO ALSH decembre lance le 31/12", D(2026, 12, 31), D(2026, 12, 1), D(2026, 12, 31), [1, 68]),
    ("HYPO ALSH decembre lance le 05/01/2027", D(2027, 1, 5), D(2026, 12, 1), D(2026, 12, 31), [1, 68]),
    ("HYPO ALSH sept->nov en un seul lot (01/12)", D(2026, 12, 1), D(2026, 9, 1), D(2026, 11, 30), [1, 68]),
]


def simuler(base, reconstituer):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    for nom, ref, debut, fin, acts in LOTS:
        for v in ("cotisations", "consommations"):
            cn.execute("DROP VIEW IF EXISTS temp.%s" % v)
        if reconstituer:
            # Etat approché à la date du lot : seules les lignes saisies avant.
            cn.execute("CREATE TEMP VIEW cotisations AS SELECT * FROM main.cotisations "
                       "WHERE date_saisie IS NULL OR date_saisie <= '%s'" % ref)
            cn.execute("CREATE TEMP VIEW consommations AS SELECT * FROM main.consommations "
                       "WHERE date_saisie IS NULL OR date_saisie <= '%s'" % ref)
        limite = min(ref, fin)
        r = E._proposer(debut, fin, ref, limite, acts, None, lire=lire,
                        acces=A._Lecteur(lire), acces_titulaire=A._Lecteur(lire))
        motifs = collections.Counter(x["motif"] for x in r["a_verifier"])
        titulaires_av = len({x.get("IDtitulaire", x["IDindividu"]) for x in r["a_verifier"]})
        print("%-45s | ref %s | fenetre %s..%s | activites controlees %s | propositions %d | a_verifier %d (titulaires %d) %s"
              % (nom, ref, max(debut, D(limite.year, 1, 1)), limite, r.get("activites"),
                 len(r["propositions"]), len(r["a_verifier"]), titulaires_av, dict(motifs)))
    cn.close()


def charger_version(tag):
    """Charge UTILS_Adhesions_echeances tel que publie dans un tag (git show)."""
    import subprocess, types
    src = subprocess.check_output(["git", "-C", RACINE, "show",
                                   "%s:noethys/Utils/UTILS_Adhesions_echeances.py" % tag])
    mod = types.ModuleType("echeances_" + tag.replace(".", "_").replace("-", "_"))
    exec(compile(src, tag, "exec"), mod.__dict__)
    return mod


def simuler_ancienne(base, tag):
    """Versions RC8.1..RC11 : _proposer lit via A._lire (GestionDB). On
    redirige A._lire vers la copie en lecture seule le temps de l'appel."""
    global E
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    ancien_lire, A._lire = A._lire, (lambda req: cn.execute(req).fetchall())
    ancien_E, E = E, charger_version(tag)
    try:
        for nom, ref, debut, fin, acts in LOTS[:5]:
            r = E.Proposer.__wrapped__(debut, fin, ref, acts) if hasattr(E.Proposer, "__wrapped__") else None
            # Proposer refuse une date future : on rejoue son corps via _fenetre contourne.
            limite = min(ref, fin)
            orig = E._fenetre
            E._fenetre = lambda a, b, c: (debut, fin, ref, limite)
            try:
                r = E.Proposer(debut, fin, date_reference=ref, liste_activites=acts)
            finally:
                E._fenetre = orig
            motifs = collections.Counter(x["motif"] for x in r["a_verifier"])
            print("%-45s | %s | propositions %d | a_verifier %d %s"
                  % (nom, tag, len(r["propositions"]), len(r["a_verifier"]), dict(motifs)))
    finally:
        A._lire, E = ancien_lire, ancien_E
        cn.close()


if __name__ == "__main__":
    print("== Etat de la copie au 14/12/2026 ==")
    simuler(sys.argv[1], False)
    print("\n== Etat reconstitue a la date de chaque lot (date_saisie <= date du lot) ==")
    simuler(sys.argv[1], True)
    print("\n== Moteur des versions publiees anterieures (etat actuel de la copie) ==")
    for tag in ("noethys-sl-0.1.0-rc.10.55", "noethys-sl-0.1.0-rc.11"):
        simuler_ancienne(sys.argv[1], tag)
