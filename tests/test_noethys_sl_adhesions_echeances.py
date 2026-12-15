# -*- coding: utf-8 -*-
"""P1 #426 : vraie base SQLite fictive ; aucune base PMSL, aucun wx/SMTP."""
import datetime
import unittest
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import Env, D
from Utils import UTILS_Adhesions as A
from Utils import UTILS_Adhesions_echeances as E

A_lire = A._lire_sur_connexion  # implémentation réelle (tests L5)

JOUR = D(2026, 10, 19)


class EcheancesTests(unittest.TestCase):
    def proposer(self, debut=D(2026, 9, 1), fin=D(2026, 9, 30),
                 ref=JOUR, activites=None, payeur=None):
        return E.Proposer(debut, fin, date_reference=ref,
                          liste_activites=activites or [1, 2],
                          IDcompte_payeur=payeur)

    def test_audit_rc7_anticipees_sans_ecriture_ni_suppression(self):
        with Env() as e:
            e.base.inserer("prestations",
                           ["IDprestation", "IDcompte_payeur", "IDindividu", "categorie", "date", "montant", "IDfacture"],
                           [(801, 11, 100, "cotisation", "2026-10-01", 7.5, None),
                            (802, 11, 100, "cotisation", "2026-10-01", 7.5, 99)])
            e.base.inserer("cotisations",
                           ["IDcotisation", "IDindividu", "IDtype_cotisation", "IDunite_cotisation",
                            "date_saisie", "date_debut", "date_fin", "IDprestation", "observations"],
                           [(701, 100, 1, 11, "2026-10-01", "2027-01-06", "2028-01-06", 801,
                             A.MARQUEUR_AUTO),
                            (702, 100, 1, 11, "2026-10-01", "2027-03-06", "2028-03-06", 802,
                             A.MARQUEUR_AUTO),
                            (703, 100, 1, 11, "2026-10-01", "2027-02-06", "2028-02-06",
                             None, "adhesion manuelle")])
            avant = (e.compte("cotisations"), e.compte("prestations"))
            rapport = E.AuditerCotisationsAnticipees(JOUR)
            self.assertEqual(len(rapport), 2)
            self.assertEqual([row["IDcotisation"] for row in rapport], [701, 702])
            self.assertEqual(rapport[0]["statut"], "a_verifier_avant_regularisation")
            self.assertEqual(rapport[1]["statut"], "reglement_ou_facture_a_regolariser")
            self.assertIn("prestation_anticipee", rapport[0]["motifs"])
            self.assertEqual((e.compte("cotisations"), e.compte("prestations")), avant)

    def test_audit_ne_touche_pas_aux_adhesions_manuelles(self):
        with Env() as e:
            e.adhesion(100, D(2027, 1, 1), D(2028, 1, 1),
                       observations="saisie manuelle")
            self.assertEqual(E.AuditerCotisationsAnticipees(JOUR), [])

    def test_reservation_future_jamais_financee(self):
        with Env() as e:
            e.conso(100, D(2027, 1, 6))
            p = self.proposer(D(2026, 10, 1), D(2027, 1, 31))
            self.assertFalse(p["propositions"])
            self.assertEqual(E.Executer(p, confirmation=True), [])
            self.assertEqual(e.compte("cotisations"), 0)
            self.assertEqual(e.compte("prestations"), 0)

    def test_cloture_cree_apres_participation_a_date_de_fin_de_mois(self):
        with Env() as e:
            e.conso(100, D(2026, 9, 5))
            e.conso(100, D(2026, 9, 7), activite=2)
            p = self.proposer()
            self.assertEqual(len(p["propositions"]), 1)
            self.assertEqual(e.compte("cotisations"), 0, "la prévisualisation doit rester en lecture seule")
            self.assertEqual(e.compte("prestations"), 0)
            r = E.Executer(p, confirmation=True)
            self.assertEqual([v["statut"] for v in r], [A.STATUT_CREE])
            self.assertEqual(e.lire("SELECT date_debut, date_fin FROM cotisations;"),
                             [("2026-09-05", "2027-09-05")])
            self.assertEqual(e.lire("SELECT date, date_valeur, montant, categorie FROM prestations;"),
                             [("2026-09-30", "2026-09-30", 7.5, "cotisation")])
            self.assertEqual(self.proposer()["propositions"], [])

    def test_facture_anticipee_echeance_aujourdhui(self):
        with Env() as e:
            e.conso(100, D(2026, 10, 12), etat="present")
            e.conso(100, D(2026, 10, 25), etat="reservation")
            p = self.proposer(D(2026, 10, 1), D(2026, 10, 31))
            self.assertEqual(len(p["propositions"]), 1)
            self.assertEqual(p["propositions"][0]["date_debut"], D(2026, 10, 12))
            self.assertEqual(p["propositions"][0]["date_prestation"], JOUR)
            self.assertEqual(E.Executer(p, confirmation=True)[0]["statut"], A.STATUT_CREE)
            self.assertEqual(e.lire("SELECT date FROM prestations WHERE categorie='cotisation';"),
                             [("2026-10-19",)])

    def test_annulations_successives_rapide_et_nouveau_mois(self):
        with Env() as e:
            x = e.conso(100, D(2026, 9, 7))
            y = e.conso(100, D(2026, 9, 9), activite=2)
            e.supprimer_conso(x)
            e.supprimer_conso(y)
            self.assertEqual(self.proposer()["propositions"], [])
            e.conso(100, D(2026, 10, 8))
            octobre = self.proposer(D(2026, 10, 1), D(2026, 10, 31))
            self.assertEqual(octobre["propositions"][0]["date_debut"], D(2026, 10, 8))
            E.Executer(octobre, confirmation=True)
            self.assertEqual(e.lire("SELECT date_debut FROM cotisations;"), [("2026-10-08",)])

    def test_absent_refus_et_reservation_confirmee_passee(self):
        with Env() as e:
            e.conso(100, D(2026, 9, 8), etat="absent")
            e.conso(100, D(2026, 9, 13), etat="reservation")
            p = self.proposer()
            self.assertEqual(p["propositions"][0]["date_debut"], D(2026, 9, 13))

    def test_adhesion_manuelle_est_conservee(self):
        with Env() as e:
            e.adhesion(100, D(2026, 1, 1), D(2027, 1, 1), observations="manuelle")
            e.conso(100, D(2026, 9, 15))
            p = self.proposer()
            self.assertFalse(p["propositions"])
            E.Executer(p, confirmation=True)
            self.assertEqual(e.compte("cotisations"), 1)

    def test_chevauchement_d_une_adhesion_future_manuelle_signale(self):
        with Env() as e:
            e.adhesion(100, D(2027, 1, 1), D(2028, 1, 1), observations="manuelle")
            e.conso(100, D(2026, 9, 15))
            p = self.proposer()
            self.assertEqual(p["propositions"], [])
            self.assertIn("chevauchement", [a["motif"] for a in p["a_verifier"]])

    def test_historique_incomplet_ne_decale_pas_le_debut(self):
        # L5 : la protection est conservée sous sa forme révisée. L'adhésion
        # n'est jamais décalée au premier passage du mois : elle part de la
        # première participation non couverte (10/08) et couvre septembre ;
        # le mois courant n'est plus masqué.
        with Env() as e:
            e.conso(100, D(2026, 8, 10))
            e.conso(100, D(2026, 9, 12))
            p = self.proposer()
            self.assertEqual(p["a_verifier"], [])
            self.assertEqual([(x["date_debut"], x["categorie"]) for x in p["propositions"]],
                             [(D(2026, 8, 10), "courante")])
            self.assertNotIn("premiere_participation_anterieure", [a["motif"] for a in p["a_verifier"]])

    def test_bug009_anciens_passages_ignores_meme_avec_prestations_anterieures(self):
        # L5 (révision BUG-009) : la borne n'est plus l'année civile mais le
        # début de contrôle (date saisie, période ou durée de l'unité).
        # Protections conservées : les passages antérieurs au début de
        # contrôle sont ignorés (charge bornée, aucune lecture plus ancienne),
        # le passé ne bloque jamais le mois courant, aucun ancien passage ne
        # devient une création cochée par défaut.
        with Env() as e:
            e.conso(100, D(2023, 5, 10))
            e.conso(100, D(2025, 12, 31))
            e.prestation(100, D(2025, 12, 30))
            e.conso(200, D(2025, 12, 31), payeur=12)
            e.adhesion(100, D(2024, 1, 1), D(2025, 1, 1))
            cid = e.conso(100, D(2026, 9, 5))
            lectures = []
            with patch.object(A, "_lire_sur_connexion",
                              side_effect=lambda DB, req: lectures.append(req) or A_lire(DB, req)):
                p = self.proposer(debut=D(2026, 9, 1))
            self.assertEqual(p["debut_controle"], D(2025, 9, 1))
            self.assertTrue(all("2023-" not in req for req in lectures))   # 2023 jamais relu
            self.assertEqual(p["a_verifier"], [])
            props = [x for x in p["propositions"] if x["IDtitulaire"] == 100]
            self.assertEqual([(x["date_debut"], x["date_fin"], x["categorie"]) for x in props],
                             [(D(2025, 12, 30), D(2026, 12, 30), "courante")])
            self.assertIn(cid, [x["id"] for x in p["anomalies"][0]["participations"]
                                if x["source"] == "consommation"] + [cid])
            # Lot volontairement étendu à 2023 (prestations antérieures) : le
            # passage de 2023 fait partie du lot facturé et reçoit sa propre
            # adhésion (chevauchement de transition admis avec l'adhésion 2024,
            # déjà commencée) ; l'adhésion courante reste proposée, rien n'est bloqué.
            p2 = self.proposer(debut=D(2023, 1, 1))
            self.assertEqual(p2["a_verifier"], [])
            self.assertEqual(sorted(x["date_debut"] for x in p2["propositions"] if x["IDtitulaire"] == 100),
                             [D(2023, 5, 10), D(2025, 12, 30)])
            self.assertEqual(e.compte("cotisations"), 1)
            self.assertTrue(all(r["statut"] == A.STATUT_CREE for r in E.Executer(p, confirmation=True)))
            self.assertEqual(e.lire("SELECT date_debut FROM cotisations WHERE IDindividu=100 ORDER BY date_debut;"),
                             [("2024-01-01",), ("2025-12-30",)])

    def test_bug009_adhesion_anterieure_encore_valide_et_borne_inclusive(self):
        with Env() as e:
            e.conso(100, D(2024, 12, 31))
            e.adhesion(100, D(2025, 9, 5), D(2026, 9, 5))
            e.conso(100, D(2026, 9, 5))
            p = self.proposer()
            self.assertEqual(p["propositions"], [])
            self.assertEqual(p["a_verifier"], [])
            e.conso(100, D(2026, 9, 6))
            p = self.proposer()
            self.assertEqual(p["a_verifier"], [])
            self.assertEqual(p["propositions"][0]["date_debut"], D(2026, 9, 6))
            self.assertEqual(p["propositions"][0]["date_fin"], D(2027, 9, 6))
            self.assertEqual(E.Executer(p, confirmation=True)[0]["statut"], A.STATUT_CREE)
            self.assertEqual(e.compte("cotisations"), 2)

    def test_bug009_decembre_facture_en_janvier_reste_dans_annee_facturee(self):
        with Env() as e:
            e.conso(100, D(2024, 12, 31))
            e.conso(100, D(2025, 12, 15))
            e.conso(100, D(2026, 1, 5))
            p = self.proposer(D(2025, 12, 1), D(2025, 12, 31), ref=D(2026, 1, 10))
            self.assertEqual(p["a_verifier"], [])
            self.assertEqual(len(p["propositions"]), 1)
            self.assertEqual(p["propositions"][0]["date_debut"], D(2025, 12, 15))
            self.assertEqual(p["propositions"][0]["date_prestation"], D(2025, 12, 31))
            self.assertEqual(E.Executer(p, confirmation=True)[0]["statut"], A.STATUT_CREE)

    def test_bug009_periode_deux_ans_seule_derniere_annee_facturable(self):
        # L5 : plus de restriction à l'année civile. La participation de
        # décembre, comprise dans le lot, est couverte par l'adhésion proposée ;
        # une seule adhésion, prestation datée de la dernière date facturable.
        with Env() as e:
            e.conso(100, D(2025, 12, 15))
            e.conso(100, D(2026, 1, 5))
            p = self.proposer(D(2025, 12, 1), D(2026, 1, 31), ref=D(2026, 1, 10))
            self.assertEqual(p["a_verifier"], [])
            self.assertEqual(len(p["propositions"]), 1)
            self.assertEqual(p["propositions"][0]["date_debut"], D(2025, 12, 15))
            self.assertEqual(p["propositions"][0]["date_prestation"], D(2026, 1, 10))

    def test_bug009_lecture_cotisations_seules_periodes_intersectees(self):
        with Env() as e:
            ancien = e.adhesion(100, D(2023, 1, 1), D(2024, 1, 1))
            valide = e.adhesion(100, D(2025, 1, 1), D(2026, 1, 1))
            futur = e.adhesion(100, D(2027, 1, 1), D(2028, 1, 1))
            eloigne = e.adhesion(100, D(2029, 1, 1), D(2030, 1, 1))
            self.assertEqual({x["IDcotisation"] for x in A.GetAdhesions(100, 1)},
                             {ancien, valide, futur, eloigne})
            filtre = A.GetAdhesions(100, 1, depuis=D(2026, 1, 1), jusqu_a=D(2027, 9, 30))
            self.assertEqual({x["IDcotisation"] for x in filtre}, {valide, futur})
            e.conso(100, D(2026, 9, 5))
            p = self.proposer()
            self.assertEqual(p["propositions"], [])
            self.assertEqual([x["motif"] for x in p["a_verifier"]], ["chevauchement"])

    def test_annulation_apres_apercu_empeche_toute_creation(self):
        with Env() as e:
            conso = e.conso(100, D(2026, 9, 5))
            p = self.proposer()
            e.supprimer_conso(conso)
            with self.assertRaises(ValueError):
                E.Executer(p, confirmation=True)
            self.assertEqual(e.compte("cotisations"), 0)
            self.assertEqual(e.compte("prestations"), 0)

    def test_validation_expresse_obligatoire(self):
        with Env() as e:
            e.conso(100, D(2026, 9, 5))
            p = self.proposer()
            with self.assertRaises(ValueError):
                E.Executer(p)
            self.assertEqual(e.compte("cotisations"), 0)

    def test_periode_verrouillee_bloque_avant_toute_ecriture(self):
        with Env() as e:
            e.conso(100, D(2026, 9, 5))
            e.base.inserer("periodes_gestion",
                           ["date_debut", "date_fin", "verrou_cotisations", "verrou_prestations"],
                           [("2026-09-01", "2026-09-30", 1, 1)])
            p = self.proposer()
            resultat = E.Executer(p, confirmation=True)
            self.assertEqual(resultat[0]["statut"], A.STATUT_A_VERIFIER)
            self.assertEqual(resultat[0]["motif"], "periode_verrouillee")
            self.assertEqual(e.compte("cotisations"), 0)

    def test_actes_sans_facture_ni_ventilation(self):
        with Env() as e:
            e.conso(100, D(2026, 9, 5))
            p = self.proposer()
            E.Executer(p, confirmation=True)
            self.assertEqual(e.lire("SELECT IDfacture FROM prestations WHERE categorie='cotisation';"),
                             [(None,)])
            self.assertEqual(e.compte("ventilation"), 0)

    def test_une_personne_une_adhesion_toutes_activites(self):
        with Env() as e:
            e.conso(100, D(2026, 9, 5), activite=2)
            e.conso(100, D(2026, 9, 6), activite=1)
            p = self.proposer(activites=[1, 2])
            self.assertEqual(len(p["propositions"]), 1)
            self.assertEqual(E.Executer(p, confirmation=True)[0]["statut"], A.STATUT_CREE)
            self.assertEqual(e.compte("cotisations"), 1)

    def test_date_future_de_traitement_refusee(self):
        with Env() as e:
            e.conso(100, D(2026, 9, 5))
            with self.assertRaises(ValueError):
                self.proposer(ref=D(2099, 1, 1))
            self.assertEqual(e.compte("cotisations"), 0)

    def test_preuve_participation_recontrolee_sous_verrou(self):
        with Env() as e:
            cid = e.conso(100, D(2026, 9, 5))
            p = self.proposer()
            old = A._Verrouiller
            def annuler_apres_verrou(db, titulaire, type_cotisation):
                unlock = old(db, titulaire, type_cotisation)
                db.cursor.execute("UPDATE consommations SET etat='absent' WHERE IDconso=%d" % cid)
                return unlock
            with patch.object(A, "_Verrouiller", side_effect=annuler_apres_verrou):
                result = E.Executer(p, confirmation=True)
            self.assertEqual(result[0]["motif"], "participation_modifiee")
            self.assertEqual(e.compte("cotisations"), 0)



class LecturesAdhesionsStrictes(unittest.TestCase):
    """Erreur MySQL : ne jamais prendre un échec pour zéro cotisation."""

    def test_erreur_sql_interrompt_le_controle_et_ferme_la_connexion(self):
        class DBFactice:
            echec = 0
            ferme = False

            def ExecuterReq(self, req):
                return 0

            def ResultatReq(self):
                raise AssertionError("Aucune lecture après un échec SQL")

            def Close(self):
                self.ferme = True

        db = DBFactice()
        with patch.object(A.GestionDB, "DB", return_value=db):
            with self.assertRaisesRegex(RuntimeError, "Lecture SQL"):
                A._lire("SELECT 1;")
        self.assertTrue(db.ferme)

    def test_erreur_sql_affiche_table_et_cause_sans_requete(self):
        class DBFactice:
            echec = 0
            derniere_erreur_sql = RuntimeError("1054 Unknown column defaut")

            def ExecuterReq(self, req):
                return 0

            def Close(self):
                pass

        with patch.object(A.GestionDB, "DB", return_value=DBFactice()):
            with self.assertRaisesRegex(RuntimeError,
                                        "table types_cotisations.*1054 Unknown column") as capture:
                A._lire("SELECT defaut FROM types_cotisations WHERE IDtype_cotisation=12345;")
        self.assertNotIn("12345", str(capture.exception))

    def test_erreur_sql_originale_conservee_dans_gestiondb(self):
        class CurseurFactice:
            def execute(self, req):
                raise RuntimeError("SQL erreur 1054")

        db = object.__new__(A.GestionDB.DB)
        db.echec = 0
        db.isNetwork = False
        db.cursor = CurseurFactice()
        with patch("builtins.print"):
            self.assertEqual(db.ExecuterReq("SELECT 1;"), 0)
        self.assertIn("1054", str(db.derniere_erreur_sql))

    def test_reconnexion_unique_pour_erreur_mysql_2013(self):
        class PerteConnexion(Exception):
            errno = 2013

        class BaseEnPanne:
            echec = 0
            isNetwork = True
            derniere_erreur_sql = PerteConnexion("connexion interrompue")

            def __init__(self):
                self.fermetures = 0

            def ExecuterReq(self, req):
                return 0

            def Close(self):
                self.fermetures += 1

        class BaseNeuve:
            echec = 0
            isNetwork = True

            def __init__(self):
                self.fermetures = 0

            def ExecuterReq(self, req):
                return 1

            def ResultatReq(self):
                return [(1,)]

            def Close(self):
                self.fermetures += 1

        premiere, deuxieme = BaseEnPanne(), BaseNeuve()
        with patch.object(A.GestionDB, "DB", side_effect=[premiere, deuxieme]) as ouvrir:
            self.assertEqual(A._lire("SELECT IDtype_cotisation FROM types_cotisations;"),
                             [(1,)])
        self.assertEqual(ouvrir.call_count, 2)
        self.assertEqual(ouvrir.call_args_list[1].kwargs, {"pooling": False})
        self.assertEqual((premiere.fermetures, deuxieme.fermetures), (1, 1))

    def test_mysql_1054_refuse_toute_reconnexion_et_masque_sql(self):
        class ColonneAbsente(Exception):
            errno = 1054

        class BaseIncompatible:
            echec = 0
            isNetwork = True
            derniere_erreur_sql = ColonneAbsente("Unknown column 'defaut'")

            def __init__(self):
                self.fermetures = 0

            def ExecuterReq(self, req):
                return 0

            def Close(self):
                self.fermetures += 1

        db = BaseIncompatible()
        with patch.object(A.GestionDB, "DB", return_value=db) as ouvrir:
            with self.assertRaisesRegex(RuntimeError,
                                        "table types_cotisations.*Unknown column") as capture:
                A._lire("SELECT defaut FROM types_cotisations WHERE IDtype_cotisation=12345;")
        self.assertNotIn("12345", str(capture.exception))
        self.assertEqual(ouvrir.call_count, 1)
        self.assertEqual(db.fermetures, 1)

    def test_echec_du_second_select_ne_suggere_pas_une_cotisation_absente(self):
        class PerteConnexion(Exception):
            errno = 2013

        class BaseEnPanne:
            echec = 0
            isNetwork = True
            derniere_erreur_sql = PerteConnexion("connexion interrompue")

            def __init__(self):
                self.fermetures = 0

            def ExecuterReq(self, req):
                return 0

            def Close(self):
                self.fermetures += 1

        premiere, deuxieme = BaseEnPanne(), BaseEnPanne()
        with patch.object(A.GestionDB, "DB", side_effect=[premiere, deuxieme]) as ouvrir:
            with self.assertRaisesRegex(RuntimeError, "Lecture SQL"):
                A._lire("SELECT IDtype_cotisation FROM types_cotisations;")
        self.assertEqual(ouvrir.call_count, 2)
        self.assertEqual((premiere.fermetures, deuxieme.fermetures), (1, 1))

    def test_sqlite_ne_tente_pas_de_reconnexion_mysql(self):
        class BaseLocale:
            echec = 0
            isNetwork = False
            derniere_erreur_sql = RuntimeError(2013, "db locale injoignable")

            def __init__(self):
                self.fermetures = 0

            def ExecuterReq(self, req):
                return 0

            def Close(self):
                self.fermetures += 1

        db = BaseLocale()
        with patch.object(A.GestionDB, "DB", return_value=db) as ouvrir:
            with self.assertRaisesRegex(RuntimeError, "Lecture SQL"):
                A._lire("SELECT IDtype_cotisation FROM types_cotisations;")
        self.assertEqual(ouvrir.call_count, 1)
        self.assertEqual(db.fermetures, 1)

    def test_resultat_none_n_est_jamais_assimile_a_aucune_adhesion(self):
        class DBFactice:
            echec = 0
            ferme = False

            def ExecuterReq(self, req):
                return 1

            def ResultatReq(self):
                return None

            def Close(self):
                self.ferme = True

        db = DBFactice()
        with patch.object(A.GestionDB, "DB", return_value=db):
            with self.assertRaisesRegex(RuntimeError, "sans résultat exploitable"):
                A._lire("SELECT 1;")
        self.assertTrue(db.ferme)

    def test_resultat_vide_reel_reste_valide(self):
        class DBFactice:
            echec = 0

            def ExecuterReq(self, req):
                return 1

            def ResultatReq(self):
                return []

            def Close(self):
                pass

        with patch.object(A.GestionDB, "DB", return_value=DBFactice()):
            self.assertEqual(A._lire("SELECT 1;"), [])



class ConnexionCollectiveTests(unittest.TestCase):
    """Recette BUG-007 : uniquement la base SQLite fictive de Env."""
    DEBUT = D(2026, 9, 1)
    FIN = D(2026, 9, 30)

    def proposer(self, payeur=None):
        return E.Proposer(self.DEBUT, self.FIN, JOUR, [1, 2], payeur)

    def reference(self, payeur=None):
        # Même algorithme, lectures ponctuelles historiques (sans cache).
        return E._proposer(self.DEBUT, self.FIN, JOUR, self.FIN, [1, 2], payeur)

    def test_equivalence_collective_individuelle_multi_payeur_et_structure(self):
        with Env() as e:
            e.base.inserer("inscriptions",
                           ["IDinscription", "IDindividu", "IDactivite", "IDcompte_payeur"],
                           [(301, 300, 1, 11), (302, 300, 1, 12)])
            for j in range(1, 21):
                e.conso(300, D(2026, 9, j), payeur=None,
                        inscription=301 if j % 2 else 302)
            e.conso(300, D(2026, 9, 21), payeur=11)
            e.conso(300, D(2026, 9, 22), payeur=12)
            e.conso(300, D(2026, 9, 23), payeur=None)  # deux rattachements
            e.conso(100, D(2026, 9, 6), payeur=11)
            e.adhesion(100, D(2026, 1, 1), D(2027, 1, 1))
            for payeur in (None, 11, 12):
                with self.subTest(payeur=payeur):
                    ouvrir = A.GestionDB.DB
                    with patch.object(A.GestionDB, "DB", wraps=ouvrir) as anciennes:
                        attendu = self.reference(payeur)
                    with patch.object(A.GestionDB, "DB", wraps=ouvrir) as nouvelles:
                        obtenu = self.proposer(payeur)
                    self.assertEqual(obtenu, attendu)
                    nouvelles.assert_called_once_with(pooling=False)
                    self.assertGreater(anciennes.call_count, 1)
            collectif = self.proposer()
            self.assertEqual({(p["IDtitulaire"], p["IDcompte_payeur"])
                              for p in collectif["propositions"]}, {(300, 11), (200, 12)})
            self.assertIn("payeur_indeterminable",
                          [x["motif"] for x in collectif["a_verifier"]])
            self.assertEqual(e.compte("cotisations"), 1)
            self.assertEqual(e.compte("prestations"), 0)

    def test_cache_renouvele_entre_deux_controles_et_relecture_adhesion(self):
        with Env() as e:
            e.base.inserer("inscriptions",
                           ["IDinscription", "IDindividu", "IDactivite", "IDcompte_payeur"],
                           [(301, 300, 1, 11)])
            e.conso(300, D(2026, 9, 5), payeur=None, inscription=301)
            self.assertEqual(self.proposer()["propositions"][0]["IDtitulaire"], 300)
            e.base.db.ExecuterReq("UPDATE inscriptions SET IDcompte_payeur=12 WHERE IDinscription=301;")
            e.base.db.Commit()
            nouveau = self.proposer()["propositions"][0]
            self.assertEqual((nouveau["IDtitulaire"], nouveau["IDcompte_payeur"]), (200, 12))
            e.adhesion(200, D(2026, 9, 1), D(2027, 9, 1))
            self.assertEqual(self.proposer()["propositions"], [])

    def test_charge_quatre_ans_quarante_enfants_connexions_et_sql_bornes(self):
        with Env() as e:
            n = 40
            c = e.base.db.cursor
            c.executemany("INSERT INTO familles (IDfamille) VALUES (?)",
                          [(1000 + i,) for i in range(n // 2)])
            c.executemany("INSERT INTO comptes_payeurs (IDcompte_payeur, IDfamille) VALUES (?, ?)",
                          [(2000 + i, 1000 + i) for i in range(n // 2)])
            c.executemany("INSERT INTO individus (IDindividu, nom, prenom, IDcivilite) VALUES (?, ?, ?, ?)",
                          [(10000 + i, "TEST", str(i), 1) for i in range(n)])
            c.executemany("INSERT INTO rattachements (IDfamille, IDindividu, IDcategorie, titulaire) VALUES (?, ?, ?, ?)",
                          [(1000 + i // 2, 10000 + i, 2, 0) for i in range(n)])
            c.executemany("INSERT INTO inscriptions (IDinscription, IDindividu, IDactivite, IDcompte_payeur) VALUES (?, ?, ?, ?)",
                          [(3000 + i, 10000 + i, 1, 2000 + i // 2) for i in range(n)])
            sql = ("INSERT INTO consommations (IDindividu, IDactivite, date, IDunite, etat, "
                   "IDcompte_payeur, IDinscription) VALUES (?, ?, ?, ?, ?, ?, ?)")
            c.executemany(sql, [(10000 + i, 1, str(self.FIN), 1, "present",
                                 2000 + i // 2, 3000 + i) for i in range(n)])
            e.base.db.Commit()

            def mesure():
                with patch.object(A.GestionDB, "DB", wraps=A.GestionDB.DB) as ouvrir, \
                     patch.object(A, "_lire_sur_connexion", wraps=A._lire_sur_connexion) as lire:
                    resultat = self.proposer()
                ouvrir.assert_called_once_with(pooling=False)
                return resultat, lire.call_count

            petit, nb_petit = mesure()
            self.assertEqual(len(petit["propositions"]), n)
            historique = [D(2022, 10, 1) + datetime.timedelta(weeks=j)
                          for j in range(209)]
            self.assertLess(historique[-1], self.FIN)
            c.executemany(sql, [(10000 + i, 1, str(jour), 1, "present",
                                 2000 + i // 2, 3000 + i)
                                for i in range(n) for jour in historique])
            e.base.db.Commit()
            grand, nb_grand = mesure()
            # L5 : plus de masquage ; historique borné au début de contrôle
            # (01/09/2025, durée de l'unité) : deux durées successives par
            # enfant, aucune « participation antérieure » bloquante.
            self.assertEqual(grand["a_verifier"], [])
            self.assertEqual(grand["debut_controle"], D(2025, 9, 1))
            par_enfant = {}
            for x in grand["propositions"]:
                par_enfant.setdefault(x["IDtitulaire"], []).append(x["date_debut"])
            self.assertEqual(len(par_enfant), n)
            self.assertTrue(all(len(v) == 2 and min(v) >= D(2025, 9, 1) for v in par_enfant.values()))
            self.assertEqual(nb_grand, nb_petit)
            self.assertLess(nb_grand, 10 * n)
            self.assertEqual(e.compte("cotisations"), 0)
            self.assertEqual(e.compte("prestations"), 0)
            print("BUG-007 SQLite: %d -> %d participations, 1 -> 1 connexion, %d -> %d SELECT"
                  % (n, n * (len(historique) + 1), nb_petit, nb_grand))

    def test_erreur_sql_abandonne_et_ferme_sans_reconnexion(self):
        class Base:
            isNetwork = True
            echec = 0
            derniere_erreur_sql = RuntimeError(1054, "colonne absente")

            def ExecuterReq(self, req):
                return 0

            def ResultatReq(self):
                raise AssertionError("lecture après un échec")

            def Close(self):
                self.fermee = True

        db = Base()
        with patch.object(A.GestionDB, "DB", return_value=db) as ouvrir:
            with self.assertRaisesRegex(RuntimeError, "Lecture SQL"):
                self.proposer()
            ouvrir.assert_called_once_with(pooling=False)
        self.assertTrue(db.fermee)

    def test_rupture_recommence_tout_avec_un_cache_neuf(self):
        class Base:
            isNetwork = True
            echec = 0

            def __init__(self, valeur, panne):
                self.valeur = valeur
                self.panne = panne
                self.derniere_erreur_sql = None
                self.fermetures = 0

            def ExecuterReq(self, req):
                if self.panne and req == "SELECT 2;":
                    self.derniere_erreur_sql = RuntimeError(2013, "connexion perdue")
                    return 0
                return 1

            def ResultatReq(self):
                return [(self.valeur,)]

            def Close(self):
                self.fermetures += 1

        def calcul(*args, lire, acces, acces_titulaire):
            acces_titulaire.ExecuterReq("SELECT 1;")
            valeur = acces_titulaire.ResultatReq()
            lire("SELECT 2;")
            return valeur

        premiere, deuxieme = Base(1, True), Base(2, False)
        with patch.object(E, "_proposer", side_effect=calcul) as traitement, \
             patch.object(A.GestionDB, "DB", side_effect=[premiere, deuxieme]) as ouvrir:
            self.assertEqual(self.proposer(), ((2,),))
            self.assertEqual(traitement.call_count, 2)
            self.assertEqual(ouvrir.call_count, 2)
        self.assertEqual((premiere.fermetures, deuxieme.fermetures), (1, 1))

        premiere, deuxieme = Base(1, True), Base(2, True)
        with patch.object(E, "_proposer", side_effect=calcul), \
             patch.object(A.GestionDB, "DB", side_effect=[premiere, deuxieme]) as ouvrir:
            with self.assertRaisesRegex(RuntimeError, "Lecture SQL"):
                self.proposer()
            self.assertEqual(ouvrir.call_count, 2)
        self.assertEqual((premiere.fermetures, deuxieme.fermetures), (1, 1))


if __name__ == "__main__":
    unittest.main()
