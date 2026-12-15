# -*- coding: utf-8 -*-
"""Lot L1 : règles de couverture sur serveur MySQL / MariaDB LOCAL et jetable.

Ne s'exécute qu'avec NOETHYS_TEST_MYSQL_* pointant vers 127.0.0.1/localhost
(garde réseau). Base à nom aléatoire créée puis détruite par la fixture
existante (test_noethys_sl_adhesions_concurrence.ConcurrenceMySQLTests).
Vérifie la parité avec SQLite : comparaisons de dates en VARCHAR(10),
NOT EXISTS corrélé, GROUP BY strict, une connexion et des SELECT constants.
"""
import datetime
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _garde_reseau  # noqa: E402
from _fixtures_noethys_db import RedirectionGestionDB  # noqa: E402
import test_noethys_sl_adhesions_concurrence as concurrence  # noqa: E402
import GestionDB  # noqa: E402
from Utils import UTILS_Adhesions as A  # noqa: E402
from Utils import UTILS_Adhesions_couverture as C  # noqa: E402

D = datetime.date

DONNEES = (
    "SET SESSION sql_mode = CONCAT(@@sql_mode, ',ONLY_FULL_GROUP_BY');",
    "INSERT INTO familles (IDfamille) VALUES (2), (3);",
    "INSERT INTO comptes_payeurs (IDcompte_payeur, IDfamille) VALUES (12, 2), (13, 3);",
    "INSERT INTO individus (IDindividu, nom, prenom, IDcivilite) VALUES "
    "(200, 'ASSOCIATION', '', 6), (300, 'MARTIN', 'Alice', 1), (400, 'MEMBRE', 'Paul', 1);",
    "INSERT INTO rattachements (IDrattachement, IDfamille, IDindividu, IDcategorie, titulaire) VALUES "
    "(2, 2, 200, 1, 1), (3, 1, 300, 2, 0), (4, 2, 400, 2, 0), (5, 3, 300, 2, 0);",
    "INSERT INTO activites (IDactivite, nom) VALUES (3, 'Hors adhesion');",
    "INSERT INTO types_cotisations (IDtype_cotisation, nom, type, carte, defaut) VALUES (3, 'Familiale', 'famille', 1, 0);",
    "INSERT INTO cotisations_activites (IDactivite, IDtype_cotisation) VALUES (1, 3);",
    "INSERT INTO unites_cotisations (IDunite_cotisation, IDtype_cotisation, nom, montant, defaut, date_debut, date_fin) VALUES "
    "(13, 1, '2026-2027', 8.4, 0, '2026-09-01', '2027-08-31');",
    # 100 : adhesion expiree le 31/08/2026 (prestation facturee, reglee partiellement)
    "INSERT INTO prestations (IDprestation, IDcompte_payeur, date, categorie, label, montant, IDindividu, IDfacture) VALUES "
    "(501, 11, '2025-09-01', 'cotisation', 'Adh', 7.5, 100, 70);",
    "INSERT INTO ventilation (IDcompte_payeur, IDreglement, IDprestation, montant) VALUES (11, 1, 501, 3.0);",
    "INSERT INTO cotisations (IDcotisation, IDindividu, IDtype_cotisation, IDunite_cotisation, date_debut, date_fin, IDprestation) VALUES "
    "(601, 100, 1, 13, '2025-09-01', '2026-08-31', 501), (604, 400, 1, 13, '2026-01-01', '2026-12-31', NULL);",
    # Personne morale 200 adherente : couvre 400 (membre, payeur famille 2)
    "INSERT INTO cotisations (IDcotisation, IDindividu, IDtype_cotisation, date_debut, date_fin) VALUES "
    "(602, 200, 1, '2026-09-01', '2027-08-31');",
    # Cotisation famille 3 (type 3) : couvre 300 quand la famille 3 paie
    "INSERT INTO cotisations (IDcotisation, IDfamille, IDtype_cotisation, date_debut, date_fin) VALUES "
    "(603, 3, 3, '2026-09-01', '2027-08-31');",
    "INSERT INTO consommations (IDconso, IDindividu, IDactivite, date, IDunite, etat, IDcompte_payeur) VALUES "
    "(1002, 100, 1, '2026-08-31', 1, 'present', 11),"
    "(1003, 300, 1, '2026-10-08', 1, 'reservation', 11),"
    "(1004, 300, 1, '2026-10-09', 1, 'reservation', 13),"
    "(1005, 400, 1, '2026-10-10', 1, 'present', 12),"
    "(1006, 300, 3, '2026-10-10', 1, 'present', 13),"
    "(1007, 300, 1, '2026-10-11', 1, 'absentj', 13);",
    "INSERT INTO prestations (IDprestation, IDcompte_payeur, date, categorie, label, montant, IDindividu, IDactivite, IDfacture) VALUES "
    "(502, 13, '2026-10-12', 'consommation', 'Forfait', 10, 300, 1, 71);",
)

# Copie des insertions de ConcurrenceMySQLTests.setUp (même jeu pour SQLite).
FIXTURE_COMMUNE = (
    "INSERT INTO familles (IDfamille) VALUES (1);",
    "INSERT INTO comptes_payeurs (IDcompte_payeur, IDfamille) VALUES (11, 1);",
    "INSERT INTO individus (IDindividu, nom, prenom, IDcivilite) VALUES (100, 'DUPUIS', 'Jean', 1);",
    "INSERT INTO rattachements (IDrattachement, IDfamille, IDindividu, IDcategorie, titulaire) VALUES (1, 1, 100, 2, 0);",
    "INSERT INTO activites (IDactivite, nom) VALUES (1, 'Activite A');",
    "INSERT INTO types_cotisations (IDtype_cotisation, nom, type, carte, defaut) VALUES (1, 'Adhesion annuelle', 'individu', 0, 1);",
    "INSERT INTO unites_cotisations (IDunite_cotisation, IDtype_cotisation, nom, montant, defaut, duree) VALUES (11, 1, 'Adhesion individuelle', 7.5, 1, 'j0-m0-a1');",
    "INSERT INTO cotisations_activites (IDactivite, IDtype_cotisation) VALUES (1, 1);",
    "INSERT INTO consommations (IDconso, IDindividu, IDactivite, date, IDunite, etat, IDcompte_payeur) VALUES (1001, 100, 1, '2026-10-07', 1, 'reservation', 11);",
)

# L2 : date de départ paramétrée et adhésion à prestation introuvable.
L2_DONNEES = (
    "INSERT INTO parametres (categorie, nom, parametre) VALUES "
    "('noethys_sl_adhesions_controle', 'type_1_debut', '2025-09-01');",
    "INSERT INTO cotisations (IDcotisation, IDindividu, IDtype_cotisation, date_debut, date_fin, IDprestation) VALUES "
    "(605, 300, 1, '2025-09-01', '2026-08-31', 999999);",
)

ATTENDU = {
    (100, D(2026, 8, 31)): C.COUVERTE,     # 601 valide jusqu'au 31/08 inclus (VARCHAR)
    (100, D(2026, 10, 7)): C.EXPIREE,      # conso de la fixture commune
    (300, D(2026, 10, 8)): C.ABSENTE,      # payeur famille 1 : aucune cotisation
    (300, D(2026, 10, 9)): C.COUVERTE,     # payeur famille 3 : cotisation famille 603
    (400, D(2026, 10, 10)): C.COUVERTE,    # personne morale 200 (et 604)
    (300, D(2026, 10, 12)): C.COUVERTE,    # prestation sans conso, payeur famille 3
}


@unittest.skipUnless(_garde_reseau.ParametresMySQLDeTest(), "serveur MySQL/MariaDB local jetable non declare")
class CouvertureMySQLTests(unittest.TestCase):
    setUp_base = concurrence.ConcurrenceMySQLTests.setUp
    tearDown = concurrence.ConcurrenceMySQLTests.tearDown
    _nom = concurrence.ConcurrenceMySQLTests._nom

    def setUp(self):
        self.setUp_base()
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            db.cursor.execute("SELECT VERSION();")
            self.version = db.cursor.fetchall()[0][0]
            for req in DONNEES:
                db.cursor.execute(req)
            db.Commit()
        finally:
            db.Close()

    def test_parite_des_statuts_avec_sqlite(self):
        with RedirectionGestionDB(self._nom(self.base)):
            parts = C.CouvertureParticipations(D(2026, 8, 1), D(2026, 12, 31))
        obtenu = {(p["IDindividu"], p["date"]): p["statut"] for p in parts if p["statut"] != C.NON_SOUMISE}
        self.assertEqual(obtenu, ATTENDU, self.version)
        # Parité stricte : même jeu de données sur SQLite, même résultat complet.
        self.assertEqual(self.resume(parts), self.resume(self.sur_sqlite(
            lambda: C.CouvertureParticipations(D(2026, 8, 1), D(2026, 12, 31)))))
        self.assertEqual([p["statut"] for p in parts if p["IDactivite"] == 3], [C.NON_SOUMISE])

    @staticmethod
    def resume(parts):
        return sorted((p["source"], p["id"], p["IDindividu"], p["IDactivite"], str(p["date"]), p["statut"],
                       p["IDfacture"], p["cotisation"]["IDcotisation"] if p["cotisation"] else None, p["motif"])
                      for p in parts)

    def sur_sqlite(self, fonction, supplement=()):
        from _fixtures_noethys_db import BaseTest
        from Data import DATA_Tables as Tables
        base = BaseTest()
        try:
            for table in concurrence.TABLES_MYSQL:
                if not base.db.IsTableExists(table):
                    base.db.CreationTable(table, dicoDB=Tables.DB_DATA)
            for req in FIXTURE_COMMUNE + DONNEES[1:] + tuple(supplement):
                base.db.cursor.execute(req)
            base.db.Commit()
            with RedirectionGestionDB(base.chemin):
                return fonction()
        finally:
            base.fermer()

    def test_anomalies_et_tarif_du_parametrage(self):
        # L5 : regroupement par période = mode « périodes » (unité 13 par défaut).
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            db.cursor.execute("UPDATE unites_cotisations SET defaut=0;")
            db.cursor.execute("UPDATE unites_cotisations SET defaut=1 WHERE IDunite_cotisation=13;")
            db.Commit()
        finally:
            db.Close()
        with RedirectionGestionDB(self._nom(self.base)):
            groupes = C.AnomaliesAdhesion(D(2026, 8, 1), D(2026, 12, 31), IDtype_creation=1)
        res = sorted((g["IDtitulaire"], g["unite"]["IDunite_cotisation"] if g["unite"] else None,
                      g["nb"], g["nb_facturees"], g["montant"]) for g in groupes)
        self.assertEqual(res, [(100, 13, 1, 0, 8.4), (300, 13, 1, 0, 8.4)], self.version)

    def test_etat_financier(self):
        with RedirectionGestionDB(self._nom(self.base)):
            etats = C.EtatFinancierAdhesions([601, 602, 603, 604])
        self.assertEqual({k: v["etat"] for k, v in etats.items()},
                         {601: C.FACTUREE_NON_REGLEE, 602: C.SANS_PRESTATION,
                          603: C.SANS_PRESTATION, 604: C.SANS_PRESTATION})

    def test_controle_lot_l2_parite_debut_parametre_et_integrite(self):
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            for req in L2_DONNEES:
                db.cursor.execute(req)
            db.Commit()
        finally:
            db.Close()

        def controle():
            r = C.ControleLot(D(2026, 10, 1), D(2026, 10, 31), [1], aujourd_hui=D(2026, 11, 5))
            return (str(r["debut_controle"]), r["source_debut_controle"],
                    sorted((g["IDtitulaire"], str(g["premiere"]), g["nb"], g["nb_facturees"]) for g in r["anomalies"]),
                    sorted((i["IDcotisation"], i["motif"]) for i in r["integrite"]),
                    sorted(r["noms"].items()), r["nb_select"])
        with RedirectionGestionDB(self._nom(self.base)):
            obtenu = controle()
        self.assertEqual(obtenu[0:2], ("2025-09-01", "parametre"), self.version)
        self.assertIn((605, "prestation_introuvable"), obtenu[3])
        self.assertEqual(obtenu, self.sur_sqlite(controle, L2_DONNEES), self.version)

    def test_l3_creation_sur_unite_de_saison_sous_verrou_sans_doublon(self):
        from Utils import UTILS_Adhesions_echeances as E
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            db.cursor.execute("UPDATE unites_cotisations SET defaut=0;")
            db.cursor.execute("UPDATE unites_cotisations SET defaut=1 WHERE IDunite_cotisation=13;")
            db.Commit()
        finally:
            db.Close()
        with RedirectionGestionDB(self._nom(self.base)):
            p = E.Proposer(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5), [1])
            props = [x for x in p["propositions"] if x["IDtitulaire"] == 100]
            self.assertEqual([(str(x["date_debut"]), str(x["date_fin"]), x["montant"], x["categorie"]) for x in props],
                             [("2026-09-01", "2027-08-31", 8.4, "courante")], self.version)
            res = E.Executer(p, confirmation=True, selection_propositions={E.CleProposition(props[0])})
            self.assertEqual([x["statut"] for x in res], ["cree"], self.version)
            apres = E.Proposer(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5), [1])
            self.assertEqual([x for x in apres["propositions"] if x["IDtitulaire"] == 100], [])
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            db.cursor.execute("SELECT IDunite_cotisation, date_debut, date_fin FROM cotisations "
                              "WHERE IDindividu=100 ORDER BY IDcotisation;")
            lignes = [tuple(str(v) for v in l) for l in db.cursor.fetchall()]
            db.cursor.execute("SELECT montant FROM prestations WHERE categorie='cotisation' AND IDindividu=100 "
                              "AND IDprestation<>501;")
            montants = [float(l[0]) for l in db.cursor.fetchall()]
        finally:
            db.Close()
        self.assertEqual(lignes, [("13", "2025-09-01", "2026-08-31"), ("13", "2026-09-01", "2027-08-31")])
        self.assertEqual(montants, [8.4])

    def test_l5_exercice_inclusions_et_anterieures_non_facturees_sur_mysql(self):
        from Utils import UTILS_Facturation as F
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            db.cursor.execute("UPDATE unites_cotisations SET defaut=0;")
            db.cursor.execute("UPDATE unites_cotisations SET defaut=1 WHERE IDunite_cotisation=13;")
            db.cursor.execute("INSERT INTO prestations (IDprestation, IDcompte_payeur, date, categorie, label, montant, "
                              "IDindividu, IDfamille) VALUES (801, 11, '2026-06-15', 'cotisation', 'Ancienne', 7.5, 100, 1), "
                              "(802, 11, '2026-03-15', 'cotisation', 'Verrouillee', 7.5, 100, 1), "
                              "(803, 11, '2026-10-02', 'cotisation', 'Courante', 7.5, 100, 1);")
            db.cursor.execute("INSERT INTO periodes_gestion (date_debut, date_fin, verrou_prestations, verrou_cotisations) "
                              "VALUES ('2026-03-01', '2026-03-31', 1, 0);")
            db.Commit()
            parametrage = F._LireParametrageCotisations(db)
            exercice = F._ExerciceCotisationsFacturation(parametrage, D(2026, 10, 31), D(2026, 11, 5))
            self.assertEqual(exercice, (D(2026, 9, 1), D(2027, 8, 31), "periode_unite"), self.version)
            condition = "(%s%s)" % (F._ConditionCotisationsPeriode(*exercice[:2]), F._ConditionInclusions([801]))
            db.cursor.execute("SELECT IDprestation FROM prestations WHERE IDprestation IN (801, 802, 803) AND %s "
                              "ORDER BY IDprestation;" % condition)
            self.assertEqual([int(l[0]) for l in db.cursor.fetchall()], [801, 803], self.version)
        finally:
            db.Close()
        with RedirectionGestionDB(self._nom(self.base)):
            r = C.ControleLot(D(2026, 10, 1), D(2026, 10, 31), [1], aujourd_hui=D(2026, 11, 5))
        self.assertEqual(sorted((c["IDprestation"], c["verrouillee"]) for c in r["cotisations_anterieures"]),
                         [(801, False), (802, True)], self.version)

    def test_l4_synthese_connecthys_aux_dates_demandees_sur_mysql(self):
        from Data import DATA_Tables as Tables
        from Utils import UTILS_Portail_situation as S
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            for table in ("portail_actions", "portail_reservations"):
                db.CreationTable(table, dicoDB=Tables.DB_DATA)
            for req in (
                "INSERT INTO inscriptions (IDinscription, IDindividu, IDfamille, IDactivite, IDcompte_payeur, statut) "
                "VALUES (71, 100, 1, 1, 11, 'ok'), (72, 300, 3, 1, 13, 'ok');",
                "INSERT INTO cotisations (IDcotisation, IDindividu, IDtype_cotisation, date_debut, date_fin) "
                "VALUES (610, 100, 1, '2026-01-01', '2026-12-31');",
                "INSERT INTO portail_actions (IDaction, IDfamille, categorie, etat) VALUES (91, 1, 'reservations', 'attente');",
                "INSERT INTO portail_reservations (date, IDinscription, IDunite, IDaction, etat) VALUES "
                "('2026-12-16', 71, 1, 91, 1), ('2027-01-06', 71, 1, 91, 1), ('2027-01-07', 71, 1, 91, 0), "
                "('2027-01-08', 72, 1, 91, 1);",
            ):
                db.cursor.execute(req)
            db.Commit()
            r = S.AdhesionsDemande(db, 91, 1)
        finally:
            db.Close()
        self.assertEqual((r["statut"], r["suppressions"]), ("manquante", 1), self.version)
        par = {x["IDindividu"]: x for x in r["enfants"]}
        self.assertIn(u"expirée le 31/12/2026 pour 1 date(s) demandée(s) le 06/01/2027", par[100]["texte"])
        self.assertEqual(par[300]["statut"], C.COUVERTE)     # cotisation famille 3 (type 3)

    def test_l6_listes_natives_parite_sqlite(self):
        """L6 : liste native et situation des inscrits identiques sur MySQL/MariaDB et SQLite
        (ONLY_FULL_GROUP_BY, dates VARCHAR(10), activités sans date de fin, intégrité)."""
        import types
        from Utils import UTILS_Cotisations_manquantes as CM
        supplement = L2_DONNEES + (
            "INSERT INTO inscriptions (IDinscription, IDindividu, IDfamille, IDactivite, IDcompte_payeur, statut) "
            "VALUES (81, 100, 1, 1, 11, 'ok'), (82, 300, 1, 1, 11, 'ok'), (83, 400, 2, 1, 12, 'ok'), "
            "(84, 300, 3, 1, 13, 'ok'), (85, 300, 3, 3, 13, 'ok');",
            "INSERT INTO cotisations (IDcotisation, IDindividu, IDtype_cotisation, date_debut, date_fin) "
            "VALUES (611, 300, 1, '2026-01-01', '2026-11-12');",
        )
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            for req in supplement:
                db.cursor.execute(req)
            db.Commit()
        finally:
            db.Close()

        def situation():
            r = C.SituationAdhesionsInscrits(D(2026, 11, 5))
            with patch.object(CM, "UTILS_Titulaires", types.SimpleNamespace(GetTitulaires=lambda: {})):
                liste = CM.GetListeCotisationsManquantes(dateReference=D(2026, 11, 5), concernes=True)
            return (sorted((l["IDfamille"], l["IDindividu"], l["IDactivite"], l["statut"], l["expiration_proche"],
                            len(l["historique"])) for l in r["lignes"]),
                    sorted(i["IDcotisation"] for i in r["integrite"]), str(r["debut_controle"]),
                    sorted((f, v["nbre"], v["cotisations"], tuple(v["integrite"])) for f, v in liste.items()),
                    r["nb_select"])
        with RedirectionGestionDB(self._nom(self.base)):
            obtenu = situation()
        lignes = {(f, i): (s, proche, h) for f, i, _a, s, proche, h in obtenu[0]}
        self.assertEqual(lignes[(1, 100)], (C.EXPIREE, False, 1), self.version)  # conso du 07/10 non couverte
        self.assertEqual(lignes[(1, 300)], (C.COUVERTE, True, 0), self.version)   # 611 expire le 12/11
        self.assertEqual(lignes[(2, 400)][0], C.COUVERTE, self.version)           # personne morale 200
        self.assertEqual(lignes[(3, 300)][0], C.COUVERTE, self.version)           # cotisation familiale 603
        self.assertIn(605, obtenu[1])
        self.assertEqual(obtenu, self.sur_sqlite(situation, supplement), self.version)

    def test_l7_indicateur_facturation_et_liste_familles_parite_sqlite(self):
        """L7 : état financier (non facturée / non réglée), fréquentation sans
        borne de fin ('9999-12-31' sur dates VARCHAR), indicateur de la liste de
        facturation et liste « familles » identiques sur MySQL/MariaDB et SQLite."""
        import types
        from Utils import UTILS_Adhesions_echeances as E
        from Utils import UTILS_Cotisations_manquantes as CM
        supplement = L2_DONNEES + (
            "INSERT INTO inscriptions (IDinscription, IDindividu, IDfamille, IDactivite, IDcompte_payeur, statut) "
            "VALUES (81, 100, 1, 1, 11, 'ok'), (82, 300, 1, 1, 11, 'ok'), (83, 400, 2, 1, 12, 'ok'), "
            "(84, 300, 3, 1, 13, 'ok'), (86, 500, 1, 1, 11, 'ok');",
            "INSERT INTO prestations (IDprestation, IDcompte_payeur, date, categorie, label, montant, IDindividu, "
            "IDfacture) VALUES (7001, 12, '2026-09-01', 'cotisation', 'Adhesion', 10.0, 200, 9100), "
            "(7002, 11, '2026-03-01', 'cotisation', 'Adhesion', 12.0, 100, NULL);",
            "INSERT INTO ventilation (IDcompte_payeur, IDreglement, IDprestation, montant) VALUES (12, 1, 7001, 4.0);",
            "UPDATE cotisations SET IDprestation = 7001 WHERE IDcotisation = 602;",
            "INSERT INTO individus (IDindividu, nom, prenom, IDcivilite) VALUES (500, 'INSCRIT', 'Absent', 1);",
            "INSERT INTO rattachements (IDrattachement, IDfamille, IDindividu, IDcategorie, titulaire) VALUES "
            "(9, 1, 500, 2, 0);",
        )
        db = GestionDB.DB(nomFichier=self._nom(self.base), suffixe=None)
        try:
            for req in supplement:
                db.cursor.execute(req)
            db.Commit()
        finally:
            db.Close()

        def calcul():
            propo = E._proposer(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5), D(2026, 10, 31), [1, 3], None)
            _t, synthese = E.TexteAnomalies(propo)
            ctl = {"statut": "verifie", "synthese": synthese, "financier": propo["financier"], "noms": propo["noms"]}
            comptes = {cp: {"IDfamille": f, "listeIDprestations": []} for cp, f in ((11, 1), (12, 2), (13, 3))}
            ind = E.IndicateursFacturation(ctl, comptes)
            s = C.SituationAdhesionsInscrits(D(2026, 11, 5))
            with patch.object(CM, "UTILS_Titulaires", types.SimpleNamespace(GetTitulaires=lambda: {})):
                familles = CM.GetListeCotisationsManquantes(dateReference=D(2026, 11, 5), concernes=True,
                                                            destinataire="familles")
            return (sorted((cp, tuple((p["IDindividu"], tuple(p["categories"])) for p in v["personnes"]))
                           for cp, v in ind.items()),
                    sorted((f["IDcotisation"], f["etat"]) for f in propo["financier"]),
                    sorted((l["IDfamille"], l["IDindividu"], l["IDactivite"], l["frequentation"])
                           for l in s["lignes"]),
                    sorted((f, v["cotisations"]) for f, v in familles.items()))
        with RedirectionGestionDB(self._nom(self.base)):
            obtenu = calcul()
        self.assertIn((602, C.FACTUREE_NON_REGLEE), obtenu[1], self.version)  # structure 200
        self.assertIn((1, 500, 1, False), obtenu[2], self.version)       # inscription sans fréquentation
        self.assertTrue(obtenu[0], self.version)
        self.assertEqual(obtenu, self.sur_sqlite(calcul, supplement), self.version)

    def test_une_connexion_physique_et_select_constants(self):
        ouvertures = []
        with RedirectionGestionDB(self._nom(self.base)):
            vrai = A.GestionDB.DB

            def compter(*a, **k):
                ouvertures.append(k)
                return vrai(*a, **k)
            with patch.object(A.GestionDB, "DB", side_effect=compter):
                _g, nb = C.AnomaliesAdhesion(D(2026, 8, 1), D(2026, 12, 31), avec_session=True)
        self.assertEqual(len(ouvertures), 1)
        self.assertEqual(ouvertures[0].get("pooling"), False)
        self.assertEqual(nb, 7)


if __name__ == "__main__":
    unittest.main()
