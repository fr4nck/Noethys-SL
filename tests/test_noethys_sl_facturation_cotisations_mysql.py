# -*- coding: utf-8 -*-
"""Facturation : recette du service sur MySQL 5.7 local et jetable.

Ces tests ne ciblent jamais un profil utilisateur ou une base de production.
La garde de ConcurrenceMySQLTests impose le serveur local de recette
(NOETHYS_TEST_MYSQL_HOST=127.0.0.1), cree une base zz_test_adh_* unique et
ne supprime que cette base creee par le test.
"""
import datetime
import os
import unittest
from unittest import mock
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from tests.test_noethys_sl_adhesions_concurrence import ConcurrenceMySQLTests
from tests._fixtures_noethys_db import RedirectionGestionDB
import GestionDB
from Utils import UTILS_Adhesions as A
from Utils import UTILS_Adhesions_echeances as E
from Utils import UTILS_Factures_lot as L
from Data import DATA_Tables as Tables

D = datetime.date


@unittest.skipUnless(os.environ.get("NOETHYS_TEST_MYSQL_HOST") == "127.0.0.1",
                     "serveur MySQL de recette exclusivement local non declare")
class FacturationCotisationsMySQLTests(unittest.TestCase):
    setUp = ConcurrenceMySQLTests.setUp
    tearDown = ConcurrenceMySQLTests.tearDown
    _nom = ConcurrenceMySQLTests._nom
    _compter = ConcurrenceMySQLTests._compter

    def _proposer(self):
        return E.Proposer(
            date_debut=D(2026, 10, 1), date_fin=D(2026, 10, 31),
            date_reference=D(2026, 10, 19), liste_activites=[1])

    def test_selection_individuelle_mysql_reel_sans_cotisation_pour_dispense(self):
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            self.assertEqual(db.echec, 0, getattr(db, "erreur", ""))
            for sql in (
                "INSERT INTO familles (IDfamille) VALUES (2);",
                "INSERT INTO comptes_payeurs (IDcompte_payeur, IDfamille) VALUES (12, 2);",
                "INSERT INTO individus (IDindividu, nom, prenom, IDcivilite) VALUES (200, 'TEST', 'Camille', 1);",
                "INSERT INTO rattachements (IDrattachement, IDfamille, IDindividu, IDcategorie, titulaire) VALUES (2, 2, 200, 2, 0);",
                "INSERT INTO consommations (IDconso, IDindividu, IDactivite, date, IDunite, etat, IDcompte_payeur) VALUES (1002, 200, 1, '2026-10-08', 1, 'reservation', 12);",
            ):
                db.cursor.execute(sql)
            db.Commit()
        finally:
            db.Close()

        with RedirectionGestionDB(self._nom(self.base)):
            propositions = self._proposer()
            self.assertEqual(
                {p["IDtitulaire"] for p in propositions["propositions"]},
                {100, 200})
            self.assertEqual(E.Executer(propositions, confirmation=True,
                                        selection_titulaires=[]), [])
            self.assertEqual(self._compter("SELECT COUNT(*) FROM cotisations;"), 0)
            self.assertEqual(self._compter(
                "SELECT COUNT(*) FROM prestations WHERE categorie='cotisation';"), 0)
            resultats = E.Executer(propositions, confirmation=True,
                                  selection_titulaires=[100])
            self.assertEqual([r["statut"] for r in resultats], [A.STATUT_CREE])
            restant = self._proposer()
            self.assertEqual(
                [p["IDtitulaire"] for p in restant["propositions"]], [200])
            self.assertEqual(self._compter(
                "SELECT COUNT(*) FROM cotisations WHERE IDindividu=100;"), 1)
            self.assertEqual(self._compter(
                "SELECT COUNT(*) FROM cotisations WHERE IDindividu=200;"), 0)
            self.assertEqual(self._compter(
                "SELECT COUNT(*) FROM prestations WHERE categorie='cotisation';"), 1)

    def test_2005_initial_repris_par_une_connexion_mysql_reelle(self):
        class ErreurDNS(Exception):
            errno = 2005

        class ConnexionInterrompue:
            isNetwork = True
            echec = 1
            erreur = ErreurDNS(2005, "Unknown server host (11001)")
            derniere_erreur_sql = None
            fermetures = 0
            def Close(self):
                self.fermetures += 1

        with RedirectionGestionDB(self._nom(self.base)):
            ouvrir_reel = GestionDB.DB
            premier = ConnexionInterrompue()
            compteur = []
            def ouvrir(*args, **kwargs):
                compteur.append(kwargs)
                if len(compteur) == 1:
                    return premier
                return ouvrir_reel(*args, **kwargs)
            with mock.patch.object(GestionDB, "DB", side_effect=ouvrir):
                valeurs = A._lire("SELECT IDtype_cotisation FROM types_cotisations;")
        self.assertEqual(valeurs[0][0], 1)
        self.assertEqual(len(compteur), 2)
        self.assertEqual(compteur[1], {"pooling": False})
        self.assertEqual(premier.fermetures, 1)
        self.assertEqual(self._compter("SELECT COUNT(*) FROM cotisations;"), 0)


    def test_bug007_connexions_physiques_et_identite_des_propositions(self):
        # Base jetable du fixture : aucune donnée ni serveur de production.
        # Conserver 156 participations réellement lues pour le seuil BUG-007.
        # Ajouter plusieurs années exclues pour BUG-009.
        ancien = [D(2023, 1, 7) + datetime.timedelta(weeks=j)
                  for j in range(156)]
        self.assertLess(ancien[-1], D(2026, 1, 1))
        historique = [D(2026, 1, 1) + datetime.timedelta(days=j)
                      for j in range(156)]
        self.assertLess(historique[-1], D(2026, 10, 1))
        sql = ("INSERT INTO consommations (IDindividu, IDactivite, date, IDunite, etat, "
               "IDcompte_payeur) VALUES (%s, %s, %s, %s, %s, %s)")
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None, pooling=False)
        try:
            self.assertEqual(db.echec, 0)
            db.cursor.executemany(sql, [(100, 1, str(jour), 1, "present", 11)
                                        for jour in ancien + historique])
            db.Commit()
        finally:
            db.Close()

        with RedirectionGestionDB(self._nom(self.base)):
            ouvrir = GestionDB.GetConnexionReseau

            def sans_pool(nomFichier="", pooling=True):
                # Mesurer les ouvertures PHYSIQUES, même avec mysql.connector.
                return ouvrir(nomFichier, pooling=False)

            with mock.patch.object(GestionDB, "GetConnexionReseau",
                                   side_effect=sans_pool) as anciennes:
                reference = E._proposer(D(2026, 10, 1), D(2026, 10, 31),
                                        D(2026, 10, 19), D(2026, 10, 19), [1], None)
            with mock.patch.object(GestionDB, "GetConnexionReseau",
                                   wraps=ouvrir) as nouvelles:
                resultat = self._proposer()
            self.assertEqual(resultat, reference)
            # L5 : le moteur commun lit par requêtes groupées ; même sans cache,
            # le nombre d'ouvertures reste borné (il dépassait 300 avant L5).
            self.assertLessEqual(anciennes.call_count, 10)
            self.assertEqual(nouvelles.call_count, 1)
            self.assertIs(nouvelles.call_args.args[1], False)
            # L5 (révision BUG-009) : historique borné au début de contrôle
            # (lot - durée de l'unité = 01/10/2025), plus de masquage : une
            # régularisation décochée par défaut et l'adhésion courante.
            self.assertEqual(resultat["a_verifier"], [])
            self.assertEqual(resultat["debut_controle"], D(2025, 10, 1))
            self.assertEqual(sorted(x["categorie"] for x in resultat["propositions"]),
                             ["anterieure", "courante"])
            self.assertTrue(all(x["date_debut"] >= D(2025, 10, 1) for x in resultat["propositions"]))
            print("BUG-007 MySQL: %d participations, %d -> %d connexions physiques"
                  % (len(historique) + 1, anciennes.call_count, nouvelles.call_count))

        n = 30
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None, pooling=False)
        try:
            self.assertEqual(db.echec, 0)
            c = db.cursor
            c.executemany("INSERT INTO familles (IDfamille) VALUES (%s)",
                          [(1000 + i,) for i in range(n // 2)])
            c.executemany("INSERT INTO comptes_payeurs (IDcompte_payeur, IDfamille) VALUES (%s, %s)",
                          [(2000 + i, 1000 + i) for i in range(n // 2)])
            c.executemany("INSERT INTO individus (IDindividu, nom, prenom, IDcivilite) VALUES (%s, %s, %s, %s)",
                          [(10000 + i, "TEST", str(i), 1) for i in range(n)])
            c.executemany("INSERT INTO rattachements (IDfamille, IDindividu, IDcategorie, titulaire) VALUES (%s, %s, %s, %s)",
                          [(1000 + i // 2, 10000 + i, 2, 0) for i in range(n)])
            dates = ancien + historique + [D(2026, 10, 7)]
            c.executemany(sql, [(10000 + i, 1, str(jour), 1, "present", 2000 + i // 2)
                                for i in range(n) for jour in dates])
            db.Commit()
        finally:
            db.Close()
        with RedirectionGestionDB(self._nom(self.base)):
            with mock.patch.object(GestionDB, "GetConnexionReseau",
                                   wraps=GestionDB.GetConnexionReseau) as ouvertures:
                resultat = self._proposer()
            self.assertEqual(ouvertures.call_count, 1)
            self.assertIs(ouvertures.call_args.args[1], False)
            self.assertEqual(resultat["a_verifier"], [])
            par_titulaire = {}
            for x in resultat["propositions"]:
                par_titulaire.setdefault(x["IDtitulaire"], []).append(x["categorie"])
            self.assertEqual(len(par_titulaire), n + 1)
            self.assertTrue(all(sorted(v) == ["anterieure", "courante"] for v in par_titulaire.values()))
        self.assertEqual(self._compter("SELECT COUNT(*) FROM cotisations;"), 0)
        self.assertEqual(self._compter("SELECT COUNT(*) FROM prestations;"), 0)
        print("BUG-007/009 MySQL charge: %d participations 2026, %d anciennes exclues, une connexion physique"
              % ((n + 1) * (len(historique) + 1), (n + 1) * len(ancien)))


    def test_bug009_anciens_passages_et_adhesions_valides_mysql(self):
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None, pooling=False)
        try:
            self.assertEqual(db.echec, 0)
            for sql in (
                "INSERT INTO consommations (IDindividu, IDactivite, date, IDunite, etat, IDcompte_payeur) VALUES (100, 1, '2025-12-31', 1, 'present', 11);",
                "INSERT INTO cotisations (IDindividu, IDtype_cotisation, IDunite_cotisation, date_debut, date_fin) VALUES (100, 1, 11, '2023-01-01', '2024-01-01');",
            ):
                db.cursor.execute(sql)
            db.Commit()
        finally:
            db.Close()
        with RedirectionGestionDB(self._nom(self.base)):
            p = E.Proposer(D(2023, 1, 1), D(2026, 10, 31), D(2026, 10, 19), [1])
            self.assertEqual(p["a_verifier"], [])
            self.assertEqual(len(p["propositions"]), 1)
            # L5 : l'adhésion part de la première participation non couverte
            # (31/12/2025) et couvre octobre 2026 ; l'adhésion 2023 n'est pas touchée.
            self.assertEqual(p["propositions"][0]["date_debut"], D(2025, 12, 31))
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None, pooling=False)
        try:
            self.assertEqual(db.echec, 0)
            db.cursor.execute("INSERT INTO cotisations (IDindividu, IDtype_cotisation, IDunite_cotisation, date_debut, date_fin) VALUES (100, 1, 11, '2025-10-19', '2026-10-19');")
            db.Commit()
        finally:
            db.Close()
        with RedirectionGestionDB(self._nom(self.base)):
            p = self._proposer()
            self.assertEqual(p["propositions"], [])
            self.assertEqual(p["a_verifier"], [])
        self.assertEqual(self._compter("SELECT COUNT(*) FROM cotisations;"), 2)
        self.assertEqual(self._compter("SELECT COUNT(*) FROM prestations;"), 0)

    def _lot_mysql_preparer(self):
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None, pooling=False)
        try:
            self.assertEqual(db.echec, 0, getattr(db, "erreur", ""))
            db.CreationTable("factures", dicoDB=Tables.DB_DATA)
            for ident in (501, 502):
                db.cursor.execute(
                    "INSERT INTO prestations "
                    "(IDprestation, IDcompte_payeur, categorie, montant) "
                    "VALUES (%s, %s, %s, %s)",
                    (ident, 11, "consommation", 5.0))
            db.Commit()
        finally:
            db.Close()

    @staticmethod
    def _facture_lot_mysql(prestations):
        return {"IDcompte_payeur": 11,
                "champs": [("IDprefixe", None), ("numero", None),
                           ("IDcompte_payeur", 11), ("total", 5.0)],
                "prestations": prestations}

    def test_emission_mysql_rollback_si_prestation_manquante(self):
        self._lot_mysql_preparer()
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None, pooling=False)
        try:
            with self.assertRaises(L.EmissionFacturesImpossible):
                L.EnregistrerLot(db, [self._facture_lot_mysql([501, 999])])
        finally:
            db.Close()
        self.assertEqual(self._compter("SELECT COUNT(*) FROM factures;"), 0)
        self.assertEqual(self._compter(
            "SELECT COUNT(*) FROM prestations WHERE IDfacture IS NOT NULL;"), 0)

    def test_deux_connexions_mysql_numeros_uniques(self):
        self._lot_mysql_preparer()
        barriere = Barrier(2)
        identite = self._nom(self.base)

        def emettre(ident):
            db = GestionDB.DB(nomFichier=identite, suffixe=None, pooling=False)
            try:
                if db.echec:
                    raise RuntimeError("Connexion de recette indisponible")
                barriere.wait(timeout=10)
                ids = L.EnregistrerLot(db, [self._facture_lot_mysql([ident])])
                return ids[0]
            finally:
                db.Close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(emettre, 501)
            b = pool.submit(emettre, 502)
            self.assertNotEqual(a.result(timeout=30), b.result(timeout=30))
        self.assertEqual(self._compter("SELECT COUNT(DISTINCT numero) FROM factures;"), 2)
        self.assertEqual(self._compter("SELECT COUNT(*) FROM factures;"), 2)
        self.assertEqual(self._compter(
            "SELECT COUNT(*) FROM prestations WHERE IDfacture IS NOT NULL;"), 2)

    def test_moteur_mysql_refuse_table_non_transactionnelle(self):
        self._lot_mysql_preparer()
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None, pooling=False)
        try:
            db.cursor.execute("ALTER TABLE factures ENGINE=MyISAM;")
            with self.assertRaisesRegex(L.EmissionFacturesImpossible, "InnoDB"):
                L.EnregistrerLot(db, [self._facture_lot_mysql([501])])
        finally:
            db.Close()
        self.assertEqual(self._compter("SELECT COUNT(*) FROM factures;"), 0)


if __name__ == "__main__":
    unittest.main()
