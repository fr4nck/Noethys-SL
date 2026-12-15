# -*- coding: utf-8 -*-
"""Lot L6 : listes natives de Noethys alignées sur le moteur commun.

- liste « Cotisations manquantes » (UTILS_Cotisations_manquantes, utilisée
  aussi par les listings de consommations, les champs de fusion et la
  synchronisation Connecthys) ;
- encadré « Informations » des fiches famille et individu (CTRL_Informations).

Base SQLite fictive ; aucune base réelle ; aucune écriture attendue.
Référence : docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md (D3, L6).
"""
import datetime
import hashlib
import inspect
import types
import unittest
from unittest.mock import patch

from tests.test_noethys_sl_adhesions_l4 import Base, pmsl
from tests.test_noethys_sl_adhesions import D
import GestionDB
from Utils import UTILS_Adhesions_couverture as C
from Utils import UTILS_Cotisations_manquantes as CM
from Utils import UTILS_Portail_situation as S

JOUR = D(2026, 12, 14)


class Env6(Base):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.base.db.ExecuterReq("UPDATE activites SET date_debut='2000-01-01', date_fin='2999-01-01';")
        self.base.db.Commit()

    def liste(self, jour=JOUR, concernes=True, activites=None, presents=None):
        with patch.object(CM, "UTILS_Titulaires", types.SimpleNamespace(GetTitulaires=lambda: {})):
            return CM.GetListeCotisationsManquantes(dateReference=jour, listeActivites=activites,
                                                    presents=presents, concernes=concernes)

    def fiche(self, IDfamille=None, IDindividu=None):
        from Ctrl import CTRL_Informations
        db = GestionDB.DB()
        try:
            faux = types.SimpleNamespace(IDfamille=IDfamille, IDindividu=IDindividu, DB=db,
                                         dictFamillesRattachees=None)
            return CTRL_Informations.CTRL.GetCotisations(faux)
        finally:
            db.Close()

    def debut_controle(self, valeur):
        self.base.inserer("parametres", ["categorie", "nom", "parametre"],
                          [(C.CATEGORIE_DEBUT_CONTROLE, C.NomParametreDebutControle(1), valeur)])

    def empreinte_complete(self):
        h = hashlib.sha256()
        for t in ("cotisations", "prestations", "factures", "consommations", "historique", "inscriptions",
                  "parametres", "rattachements"):
            h.update(repr(self.lire("SELECT * FROM %s ORDER BY 1" % t)).encode("utf-8"))
        return h.hexdigest()


def manquants(resultat):
    """{IDfamille: texte} des familles ayant au moins une adhésion manquante."""
    return {f: v["cotisations"] for f, v in resultat.items() if v["nbre"]}


class ListeNativeTests(unittest.TestCase):

    def test_adhesion_individuelle_ne_couvre_pas_le_frere(self):
        with Env6() as e:
            e.inscription(100)
            e.inscription(400)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=12)
            r = e.liste()
            self.assertEqual(r[1]["nbre"], 1)
            self.assertIn("de Tom", r[1]["cotisations"])
            self.assertNotIn("de Jean", r[1]["cotisations"])

    def test_adhesion_familiale_couvre_tous_les_enfants(self):
        with Env6() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(3, "Familiale", "famille", 1, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(1, 3)])
            e.base.inserer("cotisations", ["IDcotisation", "IDfamille", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(902, 1, 3, "2026-09-01", "2027-08-31")])
            e.inscription(100)
            e.inscription(400)
            self.assertNotIn(1, e.liste())

    def test_adhesion_de_la_structure_titulaire_reconnue(self):
        with Env6() as e:
            e.inscription(100, payeur=12)        # inscrit pour le compte de la structure (famille 2)
            e.base.db.ExecuterReq("UPDATE inscriptions SET IDfamille=2;")
            e.base.db.Commit()
            e.adhesion(200, D(2026, 9, 1), D(2027, 8, 31), unite=12)   # personne morale titulaire
            self.assertNotIn(2, e.liste())

    def test_adhesion_d_une_autre_activite_reconnue(self):
        with Env6() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(2, "Licence multisport", "individu", 0, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(1, 2)])
            e.base.inserer("cotisations", ["IDcotisation", "IDindividu", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(901, 100, 2, "2026-09-01", "2027-08-31")])
            e.inscription(100)
            self.assertNotIn(1, e.liste())

    def test_expiration_proche_attention_jamais_manquante_et_renouvellement(self):
        with Env6() as e:
            e.inscription(100)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 20), unite=12)
            self.assertNotIn(1, e.liste())                              # pas manquante
            r = e.liste(concernes=False)
            self.assertEqual([v[6] for v in CM.Entrees(C.SituationAdhesionsInscrits(JOUR)).values()],
                             ["attention"])
            self.assertEqual(r[1]["nbre"], 0)
            e.adhesion(100, D(2026, 12, 21), D(2027, 12, 20), unite=12)  # renouvellement saisi
            self.assertEqual([v[6] for v in CM.Entrees(C.SituationAdhesionsInscrits(JOUR)).values()], ["ok"])

    def test_periodes_civiles_saisons_et_dates_existantes_respectees(self):
        with Env6() as e:
            pmsl(e)
            e.inscription(100)
            e.inscription(400)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 31), unite=10)   # année civile existante
            e.adhesion(400, D(2026, 9, 1), D(2027, 8, 31), unite=13)    # saison
            e.conso(100, D(2027, 1, 20))                                 # L7 : inscrits qui fréquentent
            e.conso(400, D(2027, 1, 20))
            r = e.liste(jour=D(2027, 1, 10))
            self.assertIn(u"de Jean (expirée le 31/12/2026)", r[1]["cotisations"])
            self.assertNotIn("de Tom", r[1]["cotisations"])
            self.assertNotIn(1, e.liste(jour=D(2026, 12, 10)))           # 21 jours avant : valable

    def test_adhesion_a_venir_distinguee(self):
        with Env6() as e:
            e.inscription(100)
            e.adhesion(100, D(2027, 1, 1), D(2027, 12, 31), unite=12)
            e.conso(100, D(2027, 1, 5))                                  # L7 : réservation à venir
            self.assertIn(u"de Jean (commence le 01/01/2027)", e.liste()[1]["cotisations"])

    def test_aucun_doublon_plusieurs_activites_et_adhesion_familiale(self):
        with Env6() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(3, "Familiale", "famille", 1, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(3, 3)])
            for act in (1, 2, 3):
                e.inscription(100, activite=act)
                e.inscription(400, activite=act)
                e.conso(100, D(2027, 1, 5), activite=act)                # L7 : inscrits qui fréquentent
                e.conso(400, D(2027, 1, 5), activite=act)
            r = e.liste()
            self.assertEqual(r[1]["nbre"], 3)          # Jean, Tom (individuelle) + Familiale (une seule fois)
            self.assertEqual(len(r[1]["liste"]), 3)
            self.assertEqual(sorted(r[1]["cotisations"].split(", ")),
                             ["Adhesion annuelle de Jean", "Adhesion annuelle de Tom", "Familiale"])

    def test_anomalie_historique_conservee_dans_le_perimetre_jusqu_a_regularisation(self):
        with Env6() as e:
            e.debut_controle("2025-09-01")
            insc = e.inscription(100)
            e.conso(100, D(2025, 8, 20), inscription=insc)      # avant le périmètre : ignorée
            e.conso(100, D(2025, 10, 7), inscription=insc)      # non couverte, dans le périmètre
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=12)
            texte = e.liste()[1]["cotisations"]
            self.assertIn(u"1 participation(s) non couverte(s) du 07/10/2025 au 07/10/2025", texte)
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)   # régularisation
            self.assertNotIn(1, e.liste())

    def test_integrite_identifiee_a_part_sans_frequentation_et_sans_reparation(self):
        with Env6() as e:
            IDcot = e.adhesion(400, D(2026, 9, 1), D(2027, 8, 31), unite=12, IDprestation=99999)
            avant = e.empreinte_complete()
            r = e.liste()
            self.assertEqual(r[1]["nbre"], 0)                 # pas une adhésion manquante
            self.assertEqual(r[1]["integrite"],
                             [u"Adhesion annuelle n°%d de Tom : prestation n°99999 introuvable" % IDcot])
            self.assertEqual(e.empreinte_complete(), avant)  # rien n'est réparé

    def test_mode_presents_classe_aux_dates_des_participations(self):
        with Env6() as e:
            insc = e.inscription(100)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 31), unite=12)
            e.conso(100, D(2027, 1, 6), inscription=insc)
            # Référence au 14/12/2026 (valable) mais listing de janvier : manquante.
            r = e.liste(presents=(D(2027, 1, 4), D(2027, 1, 8)))
            self.assertIn(u"expirée le 31/12/2026", r[1]["cotisations"])
            self.assertNotIn(1, e.liste(presents=(D(2026, 12, 14), D(2026, 12, 18))))

    def test_activite_sans_adhesion_exigee_ignoree(self):
        with Env6() as e:
            e.inscription(100, activite=3)
            self.assertEqual(e.liste(), {})

    def test_synchro_connecthys_ne_recoit_que_les_manquantes(self):
        with Env6() as e:
            e.inscription(100)
            e.inscription(400)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 20), unite=12)   # attention
            e.adhesion(300, D(2026, 9, 1), D(2027, 8, 31), unite=12, IDprestation=99999)  # intégrité
            liste = e.liste()[1]["liste"]
            self.assertEqual([(v[5], v[6]) for v in liste], [(400, "pasok")])


class FicheTests(unittest.TestCase):

    def test_fiche_famille_par_enfant_attention_et_integrite(self):
        with Env6() as e:
            e.inscription(100)
            e.inscription(400)
            e.adhesion(100, D(2026, 1, 1), datetime.date.today() + datetime.timedelta(days=5), unite=12)
            e.adhesion(300, D(2026, 9, 1), D(2099, 8, 31), unite=12, IDprestation=99999)
            dico, nbre, nbre_familles = e.fiche(IDfamille=1)
            valeurs = [v for liste in dico.values() for v in liste]
            par_individu = {v[5]: v[6] for v in valeurs if v[3] != "integrite"}
            self.assertEqual(par_individu, {100: "attention", 400: "pasok"})
            self.assertEqual(len([v for v in valeurs if v[3] == "integrite"]), 1)
            self.assertEqual(nbre, 3)

    def test_fiche_individu(self):
        with Env6() as e:
            e.inscription(100)
            e.inscription(400)
            e.adhesion(100, D(2000, 1, 1), D(2099, 12, 31), unite=12)
            dico, nbre, _f = e.fiche(IDindividu=100)
            self.assertEqual(nbre, 0)
            dico, nbre, _f = e.fiche(IDindividu=400)
            self.assertEqual(nbre, 1)


class CoherenceTroisMoteursTests(unittest.TestCase):
    """À dates, activités et populations identiques : mêmes résultats."""

    def test_liste_native_facturation_et_connecthys_concordent(self):
        with Env6() as e:
            pmsl(e)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 31), unite=10)     # civile, expire le 31/12
            jours = (D(2026, 12, 16), D(2027, 1, 6))
            for ind in (100, 400):
                insc = e.inscription(ind)
                for j in jours:
                    e.conso(ind, j, inscription=insc)
            for n, j in enumerate(jours):
                # 1. liste native (listing de la journée)
                natif = {l["IDindividu"] for l in C.SituationAdhesionsInscrits(JOUR, presents=(j, j))["lignes"]
                         if l["statut"] != C.COUVERTE}
                # 2. facturation (lot de la journée, lancé ce jour-là)
                lot = C.ControleLot(j, j, [1], aujourd_hui=j)
                facturation = {g["IDtitulaire"] for g in lot["anomalies"] + lot["futures"]
                               if any(p["date"] == j for p in g["participations"])}
                # 3. Connecthys (demande portant sur cette date)
                e.demande(50 + n, [(100, j, 1, 1), (400, j, 1, 1)])
                demande = {x["IDindividu"] for x in e.evaluer(50 + n)["enfants"] if x["statut"] != C.COUVERTE}
                self.assertEqual(natif, facturation, j)
                self.assertEqual(natif, demande, j)
            self.assertEqual(natif, {100, 400})


class ContratTests(unittest.TestCase):

    def test_panne_de_lecture_jamais_bloquante_mais_signalee(self):
        # Champs de fusion des factures/PDF : une panne ne doit pas bloquer
        # l'édition (comportement historique), mais elle reste visible.
        with Env6() as e:
            e.base.db.ExecuterReq("DROP TABLE cotisations_activites;")
            e.base.db.Commit()
            self.assertEqual(e.liste(), {})
            self.assertIn("cotisations_activites", CM.DERNIERE_ERREUR)
            dico, nbre, _f = e.fiche(IDfamille=1)
            self.assertEqual(nbre, 1)
            self.assertIn(u"Vérification des adhésions indisponible", dico[None][0][7])
        with Env6() as e:
            e.liste()
            self.assertIsNone(CM.DERNIERE_ERREUR)

    def test_signatures_conservees(self):
        # L7 : un paramètre optionnel (destinataire) s'ajoute EN FIN, avec une
        # valeur par défaut : les appels existants sont inchangés.
        parametres = inspect.signature(CM.GetListeCotisationsManquantes).parameters
        self.assertEqual(list(parametres)[:4], ["dateReference", "listeActivites", "presents", "concernes"])
        self.assertEqual(parametres["destinataire"].default, "interne")
        self.assertEqual(list(parametres), ["dateReference", "listeActivites", "presents", "concernes",
                                            "destinataire"])

    def test_lecture_seule_et_select_constants(self):
        with Env6() as e:
            e.inscription(100)
            avant = e.empreinte_complete()
            n1 = C.SituationAdhesionsInscrits(JOUR)["nb_select"]
            for k in range(30):
                fam = 10 + k
                e.base.inserer("familles", ["IDfamille"], [(fam,)])
                e.base.inserer("comptes_payeurs", ["IDcompte_payeur", "IDfamille"], [(100 + fam, fam)])
                e.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"], [(1000 + k, "X", "Y%d" % k, 1)])
                e.base.inserer("rattachements", ["IDfamille", "IDindividu", "IDcategorie", "titulaire"],
                               [(fam, 1000 + k, 2, 0)])
                e._seq += 1
                e.base.inserer("inscriptions", ["IDinscription", "IDindividu", "IDfamille", "IDactivite",
                                                "IDcompte_payeur", "statut"], [(e._seq, 1000 + k, fam, 1, 100 + fam, "ok")])
                e.conso(1000 + k, D(2026, 12, 1), payeur=100 + fam, inscription=e._seq)
            avant = e.empreinte_complete()
            r = C.SituationAdhesionsInscrits(JOUR)
            self.assertEqual(r["nb_select"], n1)
            self.assertEqual(len(e.liste()), 31)
            self.assertEqual(e.empreinte_complete(), avant)


if __name__ == "__main__":
    unittest.main()
