# -*- coding: utf-8 -*-
"""Recette L6 sur la copie réelle isolée, LECTURE SEULE (mode=ro), agrégats.

A. Liste native « Cotisations manquantes » au 14/12/2026 : ancienne version
   (code de la base wx 4eaaf4c8, exécuté sur la même connexion en lecture
   seule) contre nouvelle version (moteur commun).
B. Anomalies d'intégrité identifiées à part (même sans fréquentation).
C. Périmètre historique : sans date de départ, puis date de départ
   01/09/2025 injectée par vue TEMP (aucune écriture).
D. Cohérence des trois moteurs sur janvier 2027 (mêmes dates, activités,
   population) : liste native (mode présents), contrôle de facturation,
   synthèse Connecthys (demandes virtuelles en table TEMP).
E. Performance : durée et nombre de SELECT.
Usage : py -3.10 -I docs/diagnostics/recette_L6_copie_reelle.py <copie.sqlite> <depot_git>
"""
import collections
import datetime
import os
import sqlite3
import subprocess
import sys
import time
import types

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(RACINE, "noethys")]
from Utils import UTILS_Adhesions_couverture as C  # noqa: E402
from Utils import UTILS_Cotisations_manquantes as CM  # noqa: E402
from Utils import UTILS_Portail_situation as S  # noqa: E402

D = datetime.date
JOUR = D(2026, 12, 14)
SANS_TITULAIRES = types.SimpleNamespace(GetTitulaires=lambda: {})


class FausseDB(object):
    """Interface GestionDB minimale, en lecture seule, sur la connexion ro."""
    isNetwork = False
    echec = 0

    def __init__(self, cn, *a, **k):
        self.cursor = cn.cursor()
        self._res = []

    def ExecuterReq(self, req):
        self._res = self.cursor.execute(req).fetchall()
        return 1

    def ResultatReq(self):
        return self._res

    def Close(self):
        pass


def ancienne_liste(cn, depot):
    source = subprocess.check_output(["git", "-C", depot, "show", "4eaaf4c8:noethys/Utils/UTILS_Cotisations_manquantes.py"])
    module = types.ModuleType("ancienne_liste")
    module.__dict__.update({"__name__": "ancienne_liste"})
    code = source.decode("utf-8").replace("if __name__ == '__main__':", "if False:")
    exec(compile(code, "ancienne_liste", "exec"), module.__dict__)
    module.GestionDB = types.SimpleNamespace(DB=lambda *a, **k: FausseDB(cn))
    module.UTILS_Titulaires = SANS_TITULAIRES
    return module.GetListeCotisationsManquantes(dateReference=JOUR, concernes=True)


def nouvelle_liste(lire, **kw):
    origine = C.SituationAdhesionsInscrits
    CM.UTILS_Titulaires = SANS_TITULAIRES
    C.SituationAdhesionsInscrits = lambda *a, **k: origine(*a, lire=lire, **k)
    try:
        return CM.GetListeCotisationsManquantes(**kw)
    finally:
        C.SituationAdhesionsInscrits = origine


def main(base, depot):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()

    # ------------------------------------------------------------ A
    ancien = ancienne_liste(cn, depot)
    t0 = time.time()
    nouveau = nouvelle_liste(lire, dateReference=JOUR, concernes=True)
    duree = time.time() - t0
    situ = C.SituationAdhesionsInscrits(JOUR, lire=lire)
    entrees = CM.Entrees(situ)
    anc_f = {f for f, v in ancien.items() if v["nbre"]}
    nouv_f = {f for f, v in nouveau.items() if v["nbre"]}
    print("A. Liste native au %s (familles avec adhesion manquante)" % JOUR)
    print("   ancienne : %d familles, %d libelles | nouvelle : %d familles, %d libelles"
          % (len(anc_f), sum(ancien[f]["nbre"] for f in anc_f), len(nouv_f), sum(nouveau[f]["nbre"] for f in nouv_f)))
    print("   communes %d | seulement ancienne %d | seulement nouvelle %d"
          % (len(anc_f & nouv_f), len(anc_f - nouv_f), len(nouv_f - anc_f)))
    statuts = collections.Counter()
    for l in situ["lignes"]:
        cle = l["statut"] + ("+historique" if l["historique"] else "") + ("+expire_bientot" if l["expiration_proche"] else "")
        statuts[cle] += 1
    print("   lignes (famille, individu, activite) par statut : %s" % dict(statuts))
    print("   entrees par validite : %s" % dict(collections.Counter(v[6] for v in entrees.values())))
    # Motifs des écarts
    anc_attention = {f for f in anc_f if all(x[6] == "attention" for x in ancien[f]["liste"])}
    print("   anciennes familles dont l'unique entree detaillee etait 'attention' (expire bientot) : %d"
          % len(anc_attention))
    freres = 0
    for f in nouv_f - anc_f:
        individus = {l["IDindividu"] for l in situ["lignes"] if l["IDfamille"] == f}
        couverts = {l["IDindividu"] for l in situ["lignes"] if l["IDfamille"] == f and l["statut"] == C.COUVERTE
                    and not l["historique"]}
        if couverts and individus - couverts:
            freres += 1
    print("   nouvelles familles signalees ou un membre couvert masquait un enfant non couvert : %d" % freres)
    hist_seul = sum(1 for l in situ["lignes"] if l["statut"] == C.COUVERTE and l["historique"])
    print("   lignes couvertes aujourd'hui mais avec participations non couvertes du perimetre : %d" % hist_seul)
    cles = [(v[0], v[1], v[5]) for v in entrees.values()]
    print("   doublons d'entrees : %d" % (len(cles) - len(set(cles))))

    # ------------------------------------------------------------ B
    integ = situ["integrite"]
    sans_freq = [i for i in integ if not any(l["IDindividu"] == i["IDindividu"] for l in situ["lignes"])]
    print("\nB. Anomalies d'integrite (prestation d'adhesion introuvable) : %d, dont %d sans frequentation "
          "ni inscription active ; familles concernees dans la liste : %d"
          % (len(integ), len(sans_freq), sum(1 for v in nouveau.values() if v["integrite"])))

    # ------------------------------------------------------------ C
    print("\nC. Perimetre historique")
    print("   sans date de depart : debut %s (%s)" % (situ["debut_controle"], situ["source_debut_controle"]))
    cn.execute("CREATE TEMP VIEW parametres AS SELECT IDparametre, categorie, nom, parametre FROM main.parametres "
               "UNION ALL SELECT -1, 'noethys_sl_adhesions_controle', 'type_1_debut', '2025-09-01'")
    situ2 = C.SituationAdhesionsInscrits(JOUR, lire=lire)
    nouveau2 = nouvelle_liste(lire, dateReference=JOUR, concernes=True)
    print("   date de depart 01/09/2025 : debut %s (%s) ; familles signalees %d ; lignes avec historique %d ; "
          "integrite %d" % (situ2["debut_controle"], situ2["source_debut_controle"],
                            sum(1 for v in nouveau2.values() if v["nbre"]),
                            sum(1 for l in situ2["lignes"] if l["historique"]), len(situ2["integrite"])))
    cn.execute("DROP VIEW temp.parametres")

    # ------------------------------------------------------------ D
    j1, j2 = D(2027, 1, 1), D(2027, 1, 31)
    natif = {l["IDindividu"] for l in C.SituationAdhesionsInscrits(JOUR, presents=(j1, j2), lire=lire)["lignes"]
             if l["statut"] != C.COUVERTE}
    lot = C.ControleLot(j1, j2, None, lire=lire, aujourd_hui=D(2027, 2, 3))
    factu = {g["IDtitulaire"] for g in lot["groupes"]
             for p in g["participations"] if p["date"] and j1 <= p["date"] <= j2}
    factu_ind = {p["IDindividu"] for g in lot["groupes"] for p in g["participations"]
                 if p["date"] and j1 <= p["date"] <= j2}
    cn.execute("""CREATE TEMP TABLE portail_reservations (IDreservation INTEGER PRIMARY KEY, date TEXT,
        IDinscription INTEGER, IDunite INTEGER, IDaction INTEGER, etat INTEGER)""")
    familles = {}
    for date, insc, fam in cn.execute(
            "SELECT c.date, c.IDinscription, ins.IDfamille FROM consommations c "
            "JOIN inscriptions ins ON ins.IDinscription = c.IDinscription "
            "WHERE c.date BETWEEN '%s' AND '%s' AND c.etat IN ('reservation','present')" % (j1, j2)).fetchall():
        familles[900000 + int(fam)] = int(fam)
        cn.execute("INSERT INTO temp.portail_reservations (date, IDinscription, IDunite, IDaction, etat) "
                   "VALUES (?, ?, 1, ?, 1)", (date, insc, 900000 + int(fam)))
    db = types.SimpleNamespace(cursor=cn.cursor(), isNetwork=False, echec=0)
    connecthys = set()
    for action, fam in familles.items():
        r = S.AdhesionsDemande(db, action, fam)
        connecthys |= {x["IDindividu"] for x in r["enfants"] if x["statut"] != C.COUVERTE}
    print("\nD. Janvier 2027, individus avec au moins une participation non couverte")
    print("   liste native %d | facturation %d (titulaires) / %d (individus) | Connecthys %d"
          % (len(natif), len(factu), len(factu_ind), len(connecthys)))
    print("   native = facturation (individus) : %s ; ecarts %d / %d"
          % (natif == factu_ind, len(natif - factu_ind), len(factu_ind - natif)))
    print("   native = Connecthys : %s ; ecarts %d / %d (Connecthys ne voit que les consommations avec inscription)"
          % (natif == connecthys, len(natif - connecthys), len(connecthys - natif)))

    # ------------------------------------------------------------ E
    print("\nE. Performance : liste globale %.2f s ; %d SELECT ; %d lignes ; %d entrees"
          % (duree, situ["nb_select"], len(situ["lignes"]), len(entrees)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
