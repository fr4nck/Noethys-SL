# -*- coding: utf-8 -*-
"""Recette L4 sur la copie réelle isolée, LECTURE SEULE (mode=ro), agrégats.

A. Demandes Connecthys réelles portant sur des dates >= 01/11/2026 :
   ancienne synthèse (adhésion à la date du jour, toutes activités) contre
   nouvelle synthèse (couverture aux dates demandées, activités exigeant
   l'adhésion, suppressions ignorées).
B. Enfants dont l'adhésion se termine le 31/12/2026 et qui ont des
   réservations en janvier 2027 : demandes virtuelles construites dans une
   table TEMP de la connexion (aucune écriture dans la copie).
Usage : py -3.10 -I docs/diagnostics/recette_L4_copie_reelle.py <copie.sqlite>
"""
import collections
import datetime
import os
import sqlite3
import sys

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(RACINE, "noethys"))
from Utils import UTILS_Portail_situation as S  # noqa: E402

AUJOURDHUI = datetime.date(2026, 12, 14)


class Lecteur(object):
    """Interface minimale attendue par UTILS_Portail_situation._lire."""
    isNetwork = False
    echec = 0

    def __init__(self, cn):
        self.cursor = cn.cursor()


def ancienne(db, famille, enfants):
    """Ancienne synthèse : _adhesion à la date du jour, par enfant."""
    return [S._adhesion(db, famille, e, AUJOURDHUI)["statut"] for e in enfants]


def main(base):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    db = Lecteur(cn)
    actions = cn.execute("""SELECT DISTINCT a.IDaction, a.IDfamille FROM portail_actions a
        JOIN portail_reservations r ON r.IDaction=a.IDaction
        WHERE a.categorie='reservations' AND r.date>='2026-11-01'""").fetchall()
    nouv, croise = collections.Counter(), collections.Counter()
    exemples = collections.Counter()
    for IDaction, famille in actions:
        r = S.AdhesionsDemande(db, IDaction, famille)
        nouv[r["statut"]] += 1
        enfants = [x[0] for x in cn.execute(
            "SELECT DISTINCT i.IDindividu FROM portail_reservations r JOIN inscriptions i "
            "ON i.IDinscription=r.IDinscription WHERE r.IDaction=?", (IDaction,))]
        anciens = set(ancienne(db, famille, enfants)) if enfants else {"absente"}
        ancien = "en_cours" if anciens == {"en_cours"} else "alerte"
        croise[(ancien, r["statut"])] += 1
        for e in r["enfants"]:
            for motif in (u"expirée le", u"aucune adhésion", u"commençant le", u"à vérifier", u"valable jusqu"):
                if motif in e["texte"]:
                    exemples[motif] += 1
    print("A. Demandes reelles avec dates >= 01/11/2026 : %d" % len(actions))
    print("   nouvelle synthese (par demande) : %s" % dict(nouv))
    print("   ancienne (date du jour) -> nouvelle (dates demandees) : %s" % dict(croise))
    print("   motifs par enfant : %s" % dict(exemples))

    # B. Demandes virtuelles : réservations de janvier 2027 des enfants dont l'adhésion finit le 31/12/2026.
    enfants = [x[0] for x in cn.execute("""SELECT IDindividu FROM cotisations GROUP BY IDindividu
        HAVING MAX(date_fin)='2026-12-31'""")]
    cn.execute("""CREATE TEMP TABLE portail_reservations (IDreservation INTEGER PRIMARY KEY, date TEXT,
        IDinscription INTEGER, IDunite INTEGER, IDaction INTEGER, etat INTEGER)""")
    familles = {}
    for ind in enfants:
        for date, IDinscription, fam in cn.execute(
                """SELECT c.date, c.IDinscription, cp.IDfamille FROM consommations c
                LEFT JOIN comptes_payeurs cp ON cp.IDcompte_payeur=c.IDcompte_payeur
                WHERE c.IDindividu=? AND c.date BETWEEN '2027-01-01' AND '2027-01-31'
                AND c.etat IN ('reservation','present') AND c.IDinscription IS NOT NULL""", (ind,)):
            action = 900000 + int(fam or 0)
            familles[action] = fam
            cn.execute("INSERT INTO temp.portail_reservations (date, IDinscription, IDunite, IDaction, etat) "
                       "VALUES (?, ?, 1, ?, 1)", (date, IDinscription, action))
    stat, motifs, anciens = collections.Counter(), collections.Counter(), collections.Counter()
    nb_enfants = 0
    for action, fam in familles.items():
        r = S.AdhesionsDemande(db, action, fam)
        stat[r["statut"]] += 1
        for e in r["enfants"]:
            nb_enfants += 1
            motifs["expiree_31_12" if u"expirée le 31/12/2026" in e["texte"] else e["statut"]] += 1
            anciens[S._adhesion(db, fam, e["IDindividu"], AUJOURDHUI)["statut"]] += 1
    print("\nB. Enfants avec adhesion finissant le 31/12/2026 : %d ; avec reservations en janvier 2027 : %d"
          % (len(enfants), nb_enfants))
    print("   demandes virtuelles (familles) : %d -> nouvelle synthese %s" % (len(familles), dict(stat)))
    print("   par enfant : %s" % dict(motifs))
    print("   ancienne synthese au 14/12/2026 pour ces memes enfants : %s" % dict(anciens))


if __name__ == "__main__":
    main(sys.argv[1])
