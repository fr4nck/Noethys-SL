# -*- coding: utf-8 -*-
"""Lot L1 : règles communes de couverture des adhésions (lecture seule).

Base SQLite fictive (RedirectionGestionDB) ; aucune base réelle, aucun wx.
Ces tests DOIVENT réussir (plan docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md).
"""
import hashlib
import unittest
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import Env, D
from Utils import UTILS_Adhesions as A
from Utils import UTILS_Adhesions_couverture as C


def statut(env, individu, jour, activite=1):
    for p in C.CouvertureParticipations(jour, jour, individus=[individu]):
        if p["IDactivite"] == activite:
            return p["statut"]
    return None


def empreinte(env):
    h = hashlib.sha256()
    for table in ("cotisations", "prestations", "factures", "consommations", "ventilation", "historique"):
        h.update(repr(env.lire("SELECT * FROM %s ORDER BY 1;" % table)).encode("utf-8"))
    return h.hexdigest()


class CouvertureTests(unittest.TestCase):

    def test_statuts_a_la_date_de_chaque_participation(self):
        with Env() as e:
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)
            e.adhesion(100, D(2026, 11, 1), D(2027, 8, 31), unite=12)
            for j in (D(2026, 8, 31), D(2026, 9, 15), D(2026, 11, 1)):
                e.conso(100, j)
            r = {p["date"]: p["statut"] for p in C.CouvertureParticipations(D(2026, 8, 1), D(2026, 12, 31))}
            self.assertEqual(r[D(2026, 8, 31)], C.COUVERTE)   # borne incluse
            self.assertEqual(r[D(2026, 9, 15)], C.EXPIREE)    # entre deux périodes
            self.assertEqual(r[D(2026, 11, 1)], C.COUVERTE)

    def test_a_venir_absente_et_activite_non_soumise(self):
        with Env() as e:
            e.adhesion(100, D(2026, 10, 1), D(2027, 8, 31), unite=12)
            e.conso(100, D(2026, 9, 10))
            e.conso(300, D(2026, 9, 10))
            e.conso(300, D(2026, 9, 11), activite=3)
            r = {(p["IDindividu"], p["IDactivite"]): p["statut"]
                 for p in C.CouvertureParticipations(D(2026, 9, 1), D(2026, 9, 30))}
            self.assertEqual(r[(100, 1)], C.A_VENIR)
            self.assertEqual(r[(300, 1)], C.ABSENTE)
            self.assertEqual(r[(300, 3)], C.NON_SOUMISE)

    def test_etats_non_participants_et_prestation_sans_conso(self):
        with Env() as e:
            for i, etat in enumerate(("absentj", "absenti", "attente", "refus")):
                e.conso(100, D(2026, 9, 1 + i), etat=etat)
            e.prestation(300, D(2026, 9, 9))
            r = C.CouvertureParticipations(D(2026, 9, 1), D(2026, 9, 30))
            self.assertEqual([(p["IDindividu"], p["source"], p["statut"]) for p in r],
                             [(300, "prestation", C.ABSENTE)])

    def test_adhesion_individuelle_ne_couvre_pas_un_autre_membre(self):
        # D3 : 100 et 300 sont dans la famille 1 ; seule 100 est adhérente.
        with Env() as e:
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=12)
            e.conso(100, D(2026, 9, 10))
            e.conso(300, D(2026, 9, 10))
            r = {p["IDindividu"]: p["statut"] for p in C.CouvertureParticipations(D(2026, 9, 1), D(2026, 9, 30))}
            self.assertEqual(r, {100: C.COUVERTE, 300: C.ABSENTE})

    def test_cotisation_famille_et_autre_type_exige_couvrent(self):
        with Env() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(2, "Licence multisport", "individu", 0, 0), (3, "Adhesion familiale", "famille", 1, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(1, 2), (1, 3)])
            e.base.inserer("cotisations", ["IDcotisation", "IDindividu", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(901, 100, 2, "2026-09-01", "2027-08-31")])
            e.base.inserer("cotisations", ["IDcotisation", "IDfamille", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(902, 1, 3, "2026-09-01", "2027-08-31")])
            e.conso(100, D(2026, 9, 10))
            e.conso(300, D(2026, 9, 10), payeur=11)   # famille 1 : couverte par la cotisation famille
            e.conso(300, D(2026, 9, 11), payeur=13)   # famille 3 : non couverte
            r = {(p["IDindividu"], p["date"]): (p["statut"], p["cotisation"]["IDcotisation"] if p["cotisation"] else None)
                 for p in C.CouvertureParticipations(D(2026, 9, 1), D(2026, 9, 30))}
            self.assertEqual(r[(100, D(2026, 9, 10))][0], C.COUVERTE)
            self.assertEqual(r[(300, D(2026, 9, 10))], (C.COUVERTE, 902))
            self.assertEqual(r[(300, D(2026, 9, 11))], (C.ABSENTE, None))

    def test_type_non_exige_pour_l_activite_ne_couvre_pas(self):
        with Env() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(2, "Licence", "individu", 0, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(3, 2)])
            e.base.inserer("cotisations", ["IDcotisation", "IDindividu", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(901, 100, 2, "2026-09-01", "2027-08-31")])
            e.conso(100, D(2026, 9, 10), activite=1)
            e.conso(100, D(2026, 9, 10), activite=3)
            r = {p["IDactivite"]: p["statut"] for p in C.CouvertureParticipations(D(2026, 9, 1), D(2026, 9, 30))}
            self.assertEqual(r, {1: C.ABSENTE, 3: C.COUVERTE})

    def test_personne_morale_titulaire_couvre_ses_membres(self):
        with Env() as e:
            e.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"], [(400, "MEMBRE", "Paul", 1)])
            e.base.inserer("rattachements", ["IDrattachement", "IDfamille", "IDindividu", "IDcategorie", "titulaire"],
                           [(9, 2, 400, 2, 0)])
            e.adhesion(200, D(2026, 9, 1), D(2027, 8, 31), unite=12)
            e.conso(400, D(2026, 9, 10), payeur=12)
            r = C.CouvertureParticipations(D(2026, 9, 1), D(2026, 9, 30))
            self.assertEqual([(p["IDindividu"], p["statut"]) for p in r], [(400, C.COUVERTE)])
            g = C.AnomaliesAdhesion(D(2026, 9, 1), D(2026, 9, 30))
            self.assertEqual(g, [])

    def test_lot_sur_deux_periodes_chaque_date_verifiee(self):
        # D2 : une adhésion de saison 2025-2026 couvre août, pas septembre.
        with Env() as e:
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)
            e.conso(100, D(2026, 8, 20))
            e.conso(100, D(2026, 9, 3))
            r = [(p["date"], p["statut"]) for p in C.CouvertureParticipations(D(2026, 8, 1), D(2026, 9, 30))]
            self.assertEqual(r, [(D(2026, 8, 20), C.COUVERTE), (D(2026, 9, 3), C.EXPIREE)])

    def test_bornes_obligatoires_et_coherentes(self):
        with Env():
            with self.assertRaises(ValueError):
                C.CouvertureParticipations(D(2026, 9, 30), D(2026, 9, 1))
            with self.assertRaises(ValueError):
                C.CouvertureParticipations(None, D(2026, 9, 1))


class AnomaliesTests(unittest.TestCase):

    def ajouter_saison(self, e, ID, debut, fin, montant, defaut=0):
        e.base.inserer("unites_cotisations",
                       ["IDunite_cotisation", "IDtype_cotisation", "date_debut", "date_fin", "nom", "montant", "defaut"],
                       [(ID, 1, str(debut), str(fin), "Saison", montant, defaut)])

    def test_une_anomalie_par_titulaire_et_par_periode_meme_facturee(self):
        # L5 : le regroupement par période d'unité suppose le mode « périodes »
        # (unité par défaut à dates fixes) ; l'unité glissante n'est plus par défaut.
        with Env() as e:
            e.base.db.ExecuterReq("UPDATE unites_cotisations SET defaut=0 WHERE IDunite_cotisation=11;")
            e.base.db.Commit()
            self.ajouter_saison(e, 13, D(2026, 9, 1), D(2027, 8, 31), 9.25, defaut=1)
            for j in (D(2026, 8, 20), D(2026, 10, 7), D(2026, 11, 4), D(2027, 1, 6)):
                e.prestation(100, j, IDfacture=77 if j.month in (10, 11) else None)
                e.conso(100, j)
            groupes = C.AnomaliesAdhesion(D(2026, 8, 1), D(2027, 1, 31))
            res = [(g["IDtitulaire"], g["unite"]["IDunite_cotisation"] if g["unite"] else None,
                    g["premiere"], g["nb"]) for g in groupes]
            self.assertEqual(res, [(100, 12, D(2026, 8, 20), 1), (100, 13, D(2026, 10, 7), 3)])
            saison = groupes[1]
            # Montant : celui du paramétrage (aucune valeur en dur).
            self.assertEqual(saison["montant"], 9.25)
            self.assertEqual(saison["statut"], C.ABSENTE)

    def test_participations_deja_facturees_restent_des_anomalies(self):
        with Env() as e:
            self.ajouter_saison(e, 13, D(2026, 9, 1), D(2027, 8, 31), 7.5, defaut=1)
            idp = e.prestation(100, D(2026, 10, 7), IDfacture=55)
            e.base.db.ExecuterReq("UPDATE prestations SET IDfacture=55 WHERE IDprestation=%d" % idp)
            e.base.db.Commit()
            e.base.inserer("consommations", ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat",
                                             "IDcompte_payeur", "IDprestation"],
                           [(5001, 100, 1, "2026-10-07", 1, "present", 11, idp)])
            g = C.AnomaliesAdhesion(D(2025, 9, 1), D(2026, 12, 31))
            self.assertEqual([(x["nb"], x["nb_facturees"]) for x in g], [(1, 1)])

    def test_unite_periode_absente_signalee_sans_unite_a_duree(self):
        with Env() as e:
            e.base.db.ExecuterReq("DELETE FROM unites_cotisations WHERE duree IS NOT NULL")
            e.base.db.Commit()
            e.conso(100, D(2027, 10, 7))
            g = C.AnomaliesAdhesion(D(2027, 9, 1), D(2027, 10, 31))
            self.assertEqual(len(g), 1)
            self.assertIsNone(g[0]["unite"])
            self.assertIn("unite_periode_absente", g[0]["motifs"])

    def test_titulaire_personne_morale_regroupe_les_membres(self):
        with Env() as e:
            e.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"],
                           [(400, "M1", "A", 1), (401, "M2", "B", 1)])
            e.base.inserer("rattachements", ["IDrattachement", "IDfamille", "IDindividu", "IDcategorie", "titulaire"],
                           [(9, 2, 400, 2, 0), (10, 2, 401, 2, 0)])
            e.conso(400, D(2026, 9, 10), payeur=12)
            e.conso(401, D(2026, 9, 12), payeur=12)
            g = C.AnomaliesAdhesion(D(2026, 9, 1), D(2026, 9, 30))
            self.assertEqual([(x["IDtitulaire"], sorted(x["individus"])) for x in g], [(200, [400, 401])])

    def test_unite_contenant_privilegie_le_defaut_puis_la_plus_recente(self):
        with Env() as e:
            self.ajouter_saison(e, 13, D(2026, 9, 1), D(2027, 8, 31), 7.5, defaut=0)
            self.ajouter_saison(e, 14, D(2026, 1, 1), D(2026, 12, 31), 7.5, defaut=0)
            with C._Session() as s:
                par = C.LireParametrage(s)
            self.assertEqual(C.UniteContenant(par, 1, D(2026, 10, 1))["IDunite_cotisation"], 13)
            e.base.db.ExecuterReq("UPDATE unites_cotisations SET defaut=1 WHERE IDunite_cotisation=14")
            e.base.db.Commit()
            with C._Session() as s:
                par = C.LireParametrage(s)
            self.assertEqual(C.UniteContenant(par, 1, D(2026, 10, 1))["IDunite_cotisation"], 14)
            self.assertIsNone(C.UniteContenant(par, 1, D(2030, 1, 1)))


class FinancierTests(unittest.TestCase):

    def test_etats_financiers_distincts_de_la_couverture(self):
        with Env() as e:
            def cot(ID, montant=None, facture=None, regle=0.0):
                idp = None
                if montant is not None:
                    idp = e.prestation(100, D(2026, 9, 1), categorie="cotisation", IDfacture=facture)
                    e.base.db.ExecuterReq("UPDATE prestations SET montant=%s WHERE IDprestation=%d" % (montant, idp))
                    if regle:
                        e.base.inserer("ventilation", ["IDcompte_payeur", "IDreglement", "IDprestation", "montant"],
                                       [(11, 1, idp, regle)])
                    e.base.db.Commit()
                e.base.inserer("cotisations", ["IDcotisation", "IDindividu", "IDtype_cotisation", "date_debut",
                                               "date_fin", "IDprestation"],
                               [(ID, 100, 1, "2026-09-01", "2027-08-31", idp)])
            cot(1)
            cot(2, 7.5)
            cot(3, 7.5, facture=9)
            cot(4, 7.5, facture=9, regle=3.0)
            cot(5, 7.5, facture=9, regle=7.5)
            cot(6, 0.0)
            e.base.inserer("cotisations", ["IDcotisation", "IDindividu", "IDtype_cotisation", "date_debut",
                                           "date_fin", "IDprestation"], [(7, 100, 1, "2026-09-01", "2027-08-31", 99999)])
            r = {k: v["etat"] for k, v in C.EtatFinancierAdhesions(range(1, 8)).items()}
            self.assertEqual(r, {1: C.SANS_PRESTATION, 2: C.NON_FACTUREE, 3: C.FACTUREE_NON_REGLEE,
                                 4: C.FACTUREE_NON_REGLEE, 5: C.REGLEE, 6: C.GRATUITE,
                                 7: C.PRESTATION_INTROUVABLE})
            # Couverture indépendante du paiement : facturée non réglée = couverte.
            e.conso(100, D(2026, 10, 1))
            self.assertEqual(statut(e, 100, D(2026, 10, 1)), C.COUVERTE)


class LectureSeuleEtChargeTests(unittest.TestCase):

    def test_aucune_ecriture(self):
        with Env() as e:
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)
            for j in range(1, 20):
                e.conso(100, D(2026, 9, j))
            avant = empreinte(e)
            C.AnomaliesAdhesion(D(2025, 9, 1), D(2026, 12, 31))
            C.EtatFinancierAdhesions([1, 2, 3])
            self.assertEqual(empreinte(e), avant)

    def test_une_connexion_et_select_constants_quel_que_soit_le_volume(self):
        """BUG-007 : 40 participations ou 8 400 => même nombre de SELECT, une connexion."""
        def mesurer(nb_enfants, nb_jours):
            with Env() as e:
                lignes = []
                ID = 10000
                for enfant in range(nb_enfants):
                    ind = 1000 + enfant
                    e.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"], [(ind, "E", "x", 1)])
                    for jour in range(nb_jours):
                        ID += 1
                        d = D(2025, 9, 1) + __import__("datetime").timedelta(days=jour)
                        lignes.append((ID, ind, 1, str(d), 1, "present", 11))
                e.base.inserer("consommations", ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat",
                                                 "IDcompte_payeur"], lignes)
                ouvertures = []
                vrai = A.GestionDB.DB

                def compter(*a, **k):
                    ouvertures.append(k)
                    return vrai(*a, **k)
                with patch.object(A.GestionDB, "DB", side_effect=compter):
                    g, nb = C.AnomaliesAdhesion(D(2025, 9, 1), D(2026, 8, 31), avec_session=True)
                return len(ouvertures), nb, sum(x["nb"] for x in g)
        petit = mesurer(2, 20)
        grand = mesurer(40, 210)
        self.assertEqual(petit[2], 40)
        self.assertEqual(grand[2], 8400)
        self.assertEqual(petit[0], 1)
        self.assertEqual(grand[0], 1)
        self.assertEqual(petit[1], grand[1])


if __name__ == "__main__":
    unittest.main()
