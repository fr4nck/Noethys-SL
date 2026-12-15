# -*- coding: utf-8 -*-
"""CONNECTHYS-MAIL-MULTI-01 sur MySQL 5.7 / MariaDB 11.8 (serveur local
jetable déclaré par NOETHYS_TEST_MYSQL_*, base zz_test_adh_* créée puis
supprimée) : règle des destinataires, envois partiels, reprises après arrêt
et lecture groupée des statuts, mêmes scénarios que sur SQLite.

Transporteur factice, adresses fictives : aucun email n'est envoyé.
"""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _garde_reseau  # noqa: F401
import _garde_envois  # noqa: F401
import GestionDB
from _fixtures_noethys_db import RedirectionGestionDB, _sql_valeur
from Data import DATA_Tables as Tables
import test_noethys_sl_adhesions_concurrence as concurrence
import test_connecthys_mail_multi as multi

MYSQL = os.environ.get("NOETHYS_TEST_MYSQL_HOST")
RAISON = "serveur MySQL local de test non déclaré (NOETHYS_TEST_MYSQL_*)"


class _BaseMySQL(object):
    """ Équivalent de BaseTest sur la base MySQL jetable. """

    def __init__(self, chemin):
        self.chemin = chemin
        self.db = GestionDB.DB(nomFichier=chemin, suffixe=None)
        assert self.db.echec == 0, getattr(self.db, "erreur", "")
        for req in ("DELETE FROM rattachements;", "DELETE FROM individus;", "DELETE FROM familles;",
                    "DELETE FROM parametres;"):
            self.db.cursor.execute(req)
        if "portail_actions" not in self.db.GetListeTables():
            self.db.CreationTable("portail_actions", dicoDB=Tables.DB_DATA)
        self.db.Commit()

    def inserer(self, table, colonnes, lignes):
        for ligne in lignes:
            self.db.cursor.execute("INSERT INTO %s (%s) VALUES (%s);" % (
                table, ", ".join(colonnes), ", ".join(_sql_valeur(v) for v in ligne)))
        self.db.Commit()

    def fermer(self):
        self.db.Close()


class _MixinMySQL(object):
    _nom = concurrence.ConcurrenceMySQLTests._nom


def _preparer(test):
    """ Crée la base jetable (via les tests de concurrence) et renvoie
    l'adaptateur ; la base est supprimée au nettoyage. """
    concurrence.ConcurrenceMySQLTests.setUp(test)
    nom = test.base

    def supprimer():
        test.base = nom
        concurrence.ConcurrenceMySQLTests.tearDown(test)
    test.addCleanup(supprimer)
    base = _BaseMySQL(test._nom(nom))
    test.addCleanup(base.fermer)
    return base


@unittest.skipUnless(MYSQL, RAISON)
class RegleDestinatairesMySQLTests(_MixinMySQL, multi.RegleDestinatairesTests):
    def setUp(self):
        self.base = _preparer(self)
        self.ind = 100


@unittest.skipUnless(MYSQL, RAISON)
class EnvoiMultiDestinatairesMySQLTests(_MixinMySQL, multi.EnvoiMultiDestinatairesTests):
    def setUp(self):
        self.base = _preparer(self)
        self._installer()


@unittest.skipUnless(MYSQL, RAISON)
class DeuxPostesMySQLTests(_MixinMySQL, multi.EnvoiMultiDestinatairesTests):
    """ Deux postes, une même demande : le verrou nommé MySQL (session
    distincte = autre poste) refuse le second envoi simultané. """

    def setUp(self):
        self.base = _preparer(self)
        self._installer()

    def test_second_poste_refuse_pendant_l_envoi_du_premier(self):
        poste_a = GestionDB.DB(nomFichier=self.base.chemin, suffixe=None)
        self.addCleanup(poste_a.Close)
        nom = "CONCAT('noethys_suivi_email_', LEFT(MD5(DATABASE()), 12), '_%s')" % multi.CLE
        poste_a.cursor.execute("SELECT GET_LOCK(%s, 0);" % nom)
        self.assertEqual(poste_a.cursor.fetchall()[0][0], 1)
        self.assertFalse(self.envoyer())  # poste B pendant l'envoi du poste A
        self.assertEqual(multi._Transporteur.instances, [])
        self.assertTrue(any(u"déjà en cours d'envoi" in l for l in self.journal.lignes))
        poste_a.cursor.execute("SELECT RELEASE_LOCK(%s);" % nom)
        poste_a.cursor.fetchall()
        self.assertTrue(self.envoyer())  # verrou libéré : envoi normal, une seule fois
        self.assertEqual(self.envoyes(), [multi.A, multi.B, multi.C])

    def test_poste_b_apres_poste_a_aucun_renvoi(self):
        self.assertFalse(self.envoyer({multi.B: "echec"}))
        autre = RedirectionGestionDB(self.base.chemin)  # nouvelles connexions : autre poste
        self.redirection.__exit__(None, None, None)
        self.redirection = autre
        autre.__enter__()
        self.assertTrue(self.envoyer())
        self.assertEqual(self.envoyes(), [multi.A, multi.B, multi.C, multi.B])


@unittest.skipUnless(MYSQL, RAISON)
class LectureGroupeeMySQLTests(_MixinMySQL, multi.LectureGroupeeTests):
    def setUp(self):
        self.base = _preparer(self)
        self.redirection = RedirectionGestionDB(self.base.chemin)
        self.redirection.__enter__()
        self.addCleanup(lambda: self.redirection.__exit__(None, None, None))


@unittest.skipUnless(MYSQL, RAISON)
class PariteSQLiteTests(unittest.TestCase):
    def test_memes_destinataires_et_exclusions_que_sqlite(self):
        sqlite = multi.RegleDestinatairesTests("test_une_adresse")
        sqlite.setUp()
        self.addCleanup(sqlite.doCleanups)
        mysql = RegleDestinatairesMySQLTests("test_une_adresse")
        mysql.setUp()
        self.addCleanup(mysql.doCleanups)
        for t in (sqlite, mysql):
            t.famille(1, [{"mail": multi.A, "travail_mail": "pro@example.test", "prenom": u"Zoé"},
                          {"mail": u" A@EXAMPLE.TEST; %s" % multi.B},
                          {"mail": "d@example.test", "deces": 1},
                          {"mail": "nt@example.test", "titulaire": 0}],
                     email_factures=u"101;travail;")
            t.famille(2, [{"mail": "x@example.test"}], etat="archive")
        attendu = multi.UTILS_Envoi_email.AdressesNotificationFamilles([1, 2], DB=sqlite.base.db)
        obtenu = multi.UTILS_Envoi_email.AdressesNotificationFamilles([1, 2], DB=mysql.base.db)
        self.assertEqual(obtenu, attendu)
        self.assertEqual([e["adresse"] for e in obtenu[1]["adresses"]], [multi.A, multi.B])  # pro jamais automatique


if __name__ == "__main__":
    unittest.main()
