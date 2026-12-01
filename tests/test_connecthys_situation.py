# -*- coding: utf-8 -*-
"""Situation du jour dans Connecthys : SQLite fictif, aucune donnee reelle."""
import datetime
import unittest
from decimal import Decimal
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
for rep in (ROOT / "noethys", ROOT / "tests"):
    if str(rep) not in sys.path:
        sys.path.insert(0, str(rep))

import _garde_reseau  # noqa: E402,F401 - interdit les connexions de prod
from _fixtures_noethys_db import BaseTest, RedirectionGestionDB  # noqa: E402
from Data import DATA_Tables as Tables  # noqa: E402
from Utils import UTILS_Portail_situation as S  # noqa: E402

JOUR = datetime.date(2026, 11, 9)


class SituationConnecthysTests(unittest.TestCase):
    def setUp(self):
        self.base = BaseTest()
        self.addCleanup(self.base.fermer)
        for table in ("comptes_payeurs", "reglements", "factures",
                      "factures_prefixes", "ventilation", "types_cotisations",
                      "cotisations", "unites_cotisations",
                      "portail_actions", "portail_reservations"):
            if not self.base.db.IsTableExists(table):
                self.base.db.CreationTable(table, dicoDB=Tables.DB_DATA)
        self.base.db.Commit()
        self.base.inserer("familles", ["IDfamille"], [(3,), (4,)])
        self.base.inserer("comptes_payeurs", ["IDcompte_payeur", "IDfamille"],
                          [(30, 3), (40, 4)])
        self.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"],
                          [(77, "FICTIF", "Enfant", 1), (78, "AUTRE", "Enfant", 1),
                           (900, "STRUCTURE FICTIVE", "", 7),
                           (901, "STRUCTURE AMBIGUE", "", 7)])
        self.base.inserer("rattachements",
                          ["IDrattachement", "IDfamille", "IDindividu",
                           "IDcategorie", "titulaire"],
                          [(1, 3, 77, 2, 0), (2, 3, 78, 2, 0)])
        self.base.inserer(
            "types_cotisations",
            ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
            [(1, "Adhésion annuelle", "individu", 0, 1),
             (2, "Adhésion familiale", "famille", 1, 0),
             (3, "Prêt de matériel", "individu", 0, 0)])
        self.base.inserer("unites_cotisations",
                           ["IDunite_cotisation", "IDtype_cotisation", "nom", "montant"],
                           [(11, 1, "Adhésion individuelle", 7.50)])
        self.redirection = RedirectionGestionDB(self.base.chemin)
        self.redirection.__enter__()
        self.addCleanup(self.redirection.__exit__, None, None, None)

    def lire(self, enfant=77, jour=JOUR, famille=3):
        return S.LireSituation(famille, enfant, jour)

    def test_solde_du_jour_ne_compte_pas_prestations_ni_reglements_futurs(self):
        self.base.inserer("prestations",
            ["IDprestation", "IDfamille", "date", "montant"],
            [(101, 3, "2026-11-01", 40.00),
             (102, 3, "2026-11-19", 20.00),
             (103, 4, "2026-11-01", 100.00)])
        self.base.inserer("reglements",
            ["IDreglement", "IDcompte_payeur", "date", "montant"],
            [(1, 30, "2026-11-01", 15.00),
             (2, 30, "2026-11-19", 25.00),
             (3, 40, "2026-11-01", 150.00)])
        self.assertEqual(self.lire()["solde_du_jour"], Decimal("-25.00"))

    def test_solde_crediteur_sans_prestation_et_inconnu_distinct_de_zero(self):
        self.base.inserer("reglements",
            ["IDreglement", "IDcompte_payeur", "date", "montant"],
            [(1, 30, "2026-11-09", 21.50)])
        self.assertEqual(self.lire()["solde_du_jour"], Decimal("21.50"))
        with self.assertRaises(S.SituationIndisponible):
            S.LireSituation(0, 77, JOUR)
        with self.assertRaises(S.SituationIndisponible):
            S.LireSituation("3 OR 1=1", 77, JOUR)

    def test_factures_non_soldees_recalculees_sur_ventilation(self):
        self.base.inserer("factures",
            ["IDfacture", "numero", "IDcompte_payeur", "date_edition",
             "date_echeance", "solde"],
            [(100, 100, 30, "2026-10-01", "2026-10-20", 0),
             (101, 101, 30, "2026-10-20", "2026-12-10", 0),
             (102, 102, 30, "2026-09-20", "2026-10-10", 99),
             (103, 103, 40, "2026-09-20", "2026-10-10", 0),
             (104, 104, 30, "2026-12-15", "2026-12-29", 90)])
        self.base.inserer("prestations",
            ["IDprestation", "IDfamille", "IDcompte_payeur",
             "IDfacture", "date", "montant"],
            [(201, 3, 30, 100, "2026-10-01", 100.00),
             (202, 3, 30, 101, "2026-10-20", 50.00),
             (203, 3, 30, 102, "2026-09-20", 30.00),
             (204, 4, 40, 103, "2026-09-20", 30.00),
             (205, 3, 30, 104, "2026-12-15", 90.00)])
        self.base.inserer("ventilation",
            ["IDventilation", "IDprestation", "IDcompte_payeur", "montant"],
            [(1, 201, 30, 25.00), (2, 203, 30, 30.00),
             (3, 205, 30, 20.00)])
        result = self.lire()
        self.assertEqual([f["IDfacture"] for f in result["factures_impayees"]], [101, 100])
        self.assertEqual([f["reste"] for f in result["factures_impayees"]],
                         [Decimal("50.00"), Decimal("75.00")])
        self.assertEqual(result["total_factures"], Decimal("125.00"))
        self.assertIn("n°100", S.FormaterSituationHtml(result))
        self.assertIn("échue", S.FormaterSituationHtml(result))
        self.assertNotIn("n°102", S.FormaterSituationHtml(result))

    def test_avoir_non_ventile_n_annule_pas_facture(self):
        self.base.inserer("factures",
            ["IDfacture", "numero", "IDcompte_payeur", "date_edition"],
            [(1, 900, 30, "2026-10-01")])
        self.base.inserer("prestations",
            ["IDprestation", "IDfamille", "IDfacture", "montant", "date"],
            [(2, 3, 1, 80, "2026-10-01")])
        self.base.inserer("reglements",
            ["IDreglement", "IDcompte_payeur", "montant", "date"],
            [(1, 30, 100, "2026-10-01")])
        result = self.lire()
        self.assertEqual(result["solde_du_jour"], Decimal("20.00"))
        self.assertEqual(result["total_factures"], Decimal("80.00"))

    def test_adhesion_individuelle_limites_inclusives_et_expiration(self):
        self.base.inserer("cotisations",
            ["IDcotisation", "IDindividu", "IDtype_cotisation",
             "IDunite_cotisation", "date_debut", "date_fin"],
            [(11, 77, 1, 11, "2025-11-09", "2026-11-09")])
        self.assertEqual(self.lire()["adhesion"]["statut"], "en_cours")
        self.assertEqual(self.lire()["adhesion"]["montant"], Decimal("7.50"))
        self.assertEqual(self.lire(jour=JOUR + datetime.timedelta(days=1))
                         ["adhesion"]["statut"], "expiree")
        self.assertEqual(self.lire(enfant=78)["adhesion"]["statut"], "absente")

    def test_adhesion_familiale_couvre_l_enfant(self):
        self.base.inserer("cotisations",
            ["IDcotisation", "IDfamille", "IDtype_cotisation",
             "date_debut", "date_fin"],
            [(21, 3, 2, "2026-01-01", "2027-01-01")])
        resultat = self.lire()
        self.assertEqual(resultat["adhesion"]["statut"], "en_cours")
        self.assertEqual(resultat["adhesion"]["portee"], "famille")

    def test_personne_morale_titulaire_et_ambiguite(self):
        self.base.inserer("rattachements",
                          ["IDrattachement", "IDfamille", "IDindividu",
                           "IDcategorie", "titulaire"],
                          [(3, 3, 900, 1, 1)])
        self.base.inserer("cotisations",
            ["IDcotisation", "IDindividu", "IDtype_cotisation",
             "date_debut", "date_fin"],
            [(22, 900, 1, "2026-01-01", "2027-01-01")])
        resultat = self.lire()
        self.assertEqual(resultat["adhesion"]["portee"], "structure")
        self.assertEqual(resultat["adhesion"]["statut"], "en_cours")
        self.base.inserer("rattachements",
                          ["IDrattachement", "IDfamille", "IDindividu",
                           "IDcategorie", "titulaire"],
                          [(4, 3, 901, 1, 1)])
        self.assertEqual(self.lire()["adhesion"]["statut"], "a_verifier")

    def test_cotisation_autre_ne_devient_pas_fausse_adhesion(self):
        self.base.inserer("cotisations",
            ["IDcotisation", "IDindividu", "IDtype_cotisation",
             "date_debut", "date_fin"],
            [(22, 77, 3, "2026-01-01", "2027-01-01")])
        self.assertEqual(self.lire()["adhesion"]["statut"], "a_verifier")
        self.assertIn("Prêt de matériel",
                      S.FormaterSituationHtml(self.lire()))


    def actions_reservations(self, lignes):
        """(id, famille, date_action, etat_action, categorie)"""
        self.base.inserer("portail_actions",
            ["IDaction", "IDfamille", "horodatage", "etat", "categorie"],
            lignes)

    def demandes_reservations(self, lignes):
        """(id, action, jour, inscription, unite, ajout_ou_suppression)"""
        self.base.inserer("portail_reservations",
            ["IDreservation", "IDaction", "date", "IDinscription",
             "IDunite", "etat"], lignes)

    def test_annulations_connecthys_historique_famille_entier(self):
        """Tout le passe de la famille, deux enfants, re-reservation permise."""
        self.actions_reservations([
            (1, 3, "2024-09-01 09:00:00", "validation", "reservations"),
            (2, 3, "2024-09-02 09:00:00", "validation", "reservations"),
            (3, 3, "2025-01-01 09:00:00", "validation", "reservations"),
            (4, 3, "2025-01-02 09:00:00", "validation", "reservations"),
            (5, 3, "2025-03-01 09:00:00", "validation", "reservations"),
            (6, 3, "2026-10-01 09:00:00", "validation", "reservations"),
            (7, 3, "2026-10-05 09:00:00", "validation", "reservations"),
            (8, 4, "2026-10-06 09:00:00", "validation", "reservations"),
            (9, 3, "2026-10-07 09:00:00", "attente", "reservations"),
            (10, 3, "2026-11-20 09:00:00", "validation", "reservations"),
            (11, 3, "2026-10-08 09:00:00", "validation", "renseignements"),
        ])
        self.demandes_reservations([
            (1, 1, "2024-10-10", 701, 12, 1),
            (2, 2, "2024-10-10", 701, 12, 1),  # doublon historique
            (3, 3, "2024-10-10", 701, 12, 0),
            (4, 4, "2024-10-10", 701, 12, 1),  # re-reservation
            (5, 5, "2024-10-10", 701, 12, 0),
            (6, 6, "2026-11-20", 702, 13, 1),  # autre enfant de la famille
            (7, 7, "2026-09-17", 701, 99, 0),  # sans ajout initial
            (8, 8, "2026-09-17", 900, 19, 1),  # autre famille
            (9, 9, "2026-09-19", 701, 21, 1),  # action non traitee
            (10, 10, "2026-12-19", 701, 22, 1),  # action future
            (11, 11, "2026-09-20", 701, 23, 1),  # autre categorie
        ])
        resultat = self.lire(enfant=77)["historique_annulations"]
        self.assertEqual(resultat["perimetre"], "connecthys_traites_conserves")
        self.assertEqual(resultat["reservations"], 3)
        self.assertEqual(resultat["annulations"], 2)
        self.assertEqual(resultat["taux"], Decimal("66.7"))
        self.assertEqual(resultat["annulations_non_appariees"], 1)
        self.assertEqual(resultat["doublons_ajout"], 1)
        self.assertEqual(resultat["premiere_demande"],
                         datetime.date(2024, 9, 1))
        self.assertEqual(self.lire(enfant=78)["historique_annulations"]
                         ["reservations"], 3)  # agregation famille, pas enfant

    def test_annulations_absence_historique_ne_devient_pas_zero_pourcent(self):
        h = self.lire()["historique_annulations"]
        self.assertIsNone(h["taux"])
        self.assertEqual((h["reservations"], h["annulations"]), (0, 0))
        self.assertIsNone(h["premiere_demande"])

    def test_annulations_en_attente_et_suppression_orpheline_exclues(self):
        self.actions_reservations([
            (11, 3, "2026-10-01 10:00:00", "attente", "reservations"),
            (12, 3, "2026-10-02 10:00:00", "validation", "reservations")])
        self.demandes_reservations([
            (11, 11, "2026-11-01", 701, 10, 1),
            (12, 12, "2026-11-01", 701, 10, 0)])
        h = self.lire()["historique_annulations"]
        self.assertIsNone(h["taux"])
        self.assertEqual(h["reservations"], 0)
        self.assertEqual(h["annulations_non_appariees"], 1)

    def test_annulations_zero_sur_reservations_confirmees(self):
        self.actions_reservations([
            (22, 3, "2025-01-01 10:00:00", "validation", "reservations")])
        self.demandes_reservations([
            (22, 22, "2025-02-03", 701, 10, 1)])
        h = self.lire()["historique_annulations"]
        self.assertEqual((h["reservations"], h["annulations"]), (1, 0))
        self.assertEqual(h["taux"], Decimal("0.0"))

    def test_annulations_historique_manquant_ne_cache_pas_soldes_adhesion(self):
        self.base.db.ExecuterReq("DROP TABLE portail_reservations")
        self.base.db.Commit()
        self.base.inserer("reglements",
            ["IDreglement", "IDcompte_payeur", "date", "montant"],
            [(333, 30, "2026-10-01", 14.0)])
        situation = self.lire()
        self.assertEqual(situation["solde_du_jour"], Decimal("14.00"))
        self.assertEqual(situation["historique_annulations"]["perimetre"],
                         "indisponible")
        self.assertIsNone(situation["historique_annulations"]["taux"])

    def test_annulations_demandes_manuelles_ne_sont_pas_reconstruites(self):
        if not self.base.db.IsTableExists("historique"):
            self.base.db.CreationTable("historique", dicoDB=Tables.DB_DATA)
            self.base.db.Commit()
        self.base.inserer("historique",
            ["IDaction", "IDfamille", "IDcategorie", "action"],
            [(99, 3, 10, "Suppression de 10 consommations")])
        h = self.lire()["historique_annulations"]
        self.assertEqual((h["reservations"], h["annulations"]), (0, 0))
        self.assertIsNone(h["taux"])

    def test_html_echappe_les_donnees_de_facture_et_d_adhesion(self):
        rendu = S.FormaterSituationHtml({
            "date": JOUR, "solde_du_jour": Decimal("-10.00"),
            "factures_impayees": [{
                "IDfacture": 5, "numero": "5", "prefixe": "<script>",
                "reste": Decimal("10.00"), "echeance": None}],
            "total_factures": Decimal("10.00"),
            "adhesion": {"statut": "en_cours", "nom": "<img src=x>",
                          "portee": "enfant", "fin": JOUR},
        })
        self.assertNotIn("<script>", rendu)
        self.assertNotIn("<img src=x>", rendu)
        self.assertIn("&lt;img src=x&gt;", rendu)

    def test_raccordement_lecture_seule_de_la_fenetre_connecthys(self):
        import ast
        source = (ROOT / "noethys" / "Dlg" /
                  "DLG_Saisie_portail_demande.py").read_text(encoding="utf-8")
        arbre = ast.parse(source)
        dialogue = next(x for x in arbre.body
                        if isinstance(x, ast.ClassDef) and x.name == "Dialog")
        methodes = {
            n.name: ast.get_source_segment(source, n)
            for n in dialogue.body if isinstance(n, ast.FunctionDef)
        }
        self.assertIn("self.MAJ_situation()", methodes["MAJ_informations"])
        self.assertIn("UTILS_Portail_situation.LireSituation(", methodes["MAJ_situation"])
        self.assertIn("self.situation_factures_table.InsertItem(", methodes["MAJ_situation"])
        self.assertIn("self.situation_adhesion_statut.SetLabel(", methodes["MAJ_situation"])
        self.assertIn("self.panel_situation.Show(True)", methodes["MAJ_situation"])
        self.assertIn("self.situation_solde_jour.SetLabel(", methodes["MAJ_situation"])
        self.assertIn("self.situation_solde_annulations.SetLabel(",
                      methodes["MAJ_situation"])
        # Un traitement manuel d'une demande provenant du portail n'est
        # pas une demande creee hors portail : texte non ambigu.
        self.assertIn("Taux d'annulation :", methodes["MAJ_situation"])
        self.assertIn("traitées en mode automatique ou manuel",
                      methodes["MAJ_situation"])
        self.assertNotIn("annulations manuelles non comptabilisées",
                         methodes["MAJ_situation"])
        self.assertIn("self.situation_solde_historique.SetLabel(",
                      methodes["MAJ_situation"])
        self.assertIn("self.situation_solde_annulations", methodes["_ConstruireSituationFamille"])
        # Non-redondance : le solde rouge historique ne figure plus sur la
        # ligne Famille. Le controle cache reste requis pour le mail.
        self.assertIn("self.ctrl_solde.Hide()", methodes["__init__"])
        self.assertNotIn("self.label_solde", methodes["__init__"])
        self.assertNotIn("self.label_solde", methodes["__do_layout"])
        self.assertNotIn("grid_sizer_famille.Add(self.ctrl_solde",
                         methodes["__do_layout"])
        self.assertIn("rows=1, cols=2", methodes["__do_layout"])
        self.assertIn("self.ctrl_solde.GetSolde()", methodes["MAJ_situation"])
        # La variable d'email est generee dans CreationPDF, jamais dans
        # Envoyer : ce dernier delegue l'expedition au service d'emails.
        self.assertIn('dict_champs["{SOLDE_FAMILLE}"] = self.ctrl_solde.GetSolde()',
                      methodes["CreationPDF"])
        self.assertNotIn('dict_champs["{SOLDE_FAMILLE}"]', methodes["Envoyer"])
        self.assertIn("self.situation_factures_carte", methodes["_ConstruireSituationFamille"])
        self.assertIn("self.situation_solde_carte", methodes["_ConstruireSituationFamille"])
        self.assertIn("self.situation_adhesion_carte", methodes["_ConstruireSituationFamille"])
        self.assertIn("sizer_informations.Add(self.panel_situation",
                      methodes["__do_layout"])
        self.assertIn("sizer_informations.Add(self.ctrl_informations",
                      methodes["__do_layout"])
        self.assertIn("grid_sizer_demande.Add(sizer_informations",
                      methodes["__do_layout"])
        self.assertNotIn("grid_sizer_contenu.Add(self.panel_situation",
                         methodes["__do_layout"])
        self.assertNotIn("SetBackgroundColour", methodes["_ConstruireSituationFamille"])
        self.assertNotIn("situation_titre", methodes["_ConstruireSituationFamille"])
        self.assertIn("wx.BORDER_NONE", methodes["_ConstruireSituationFamille"])
        self.assertIn("UTILS_Portail_affichage.LireReservations(", methodes["MAJ"])
        self.assertIn("UTILS_Portail_affichage.FormaterReservations(", methodes["MAJ"])
        self.assertIn('description += u"<p><ul>%s</ul></p>" % "".join(liste_lignes)',
                      methodes["MAJ"])
        self.assertIn("Total pour la période", methodes["MAJ_informations"])
        self.assertIn("En règlement de", methodes["MAJ_informations"])
        self.assertIn("wx.BoxSizer(wx.HORIZONTAL)",
                      methodes["_ConstruireSituationFamille"])
        self.assertIn('_(u"N° facture")', methodes["_ConstruireSituationFamille"])
        self.assertIn('_(u"Restant dû")', methodes["_ConstruireSituationFamille"])
        self.assertIn("self.panel_situation.Show(False)", methodes["MAJ_situation"])
        # La maquette validee distribue l'indisponibilite entre les trois
        # cartes et ne doit jamais afficher une valeur de zero fictive.
        self.assertIn('Solde du jour : indisponible', methodes["MAJ_situation"])
        self.assertIn('Données indisponibles', methodes["MAJ_situation"])
        self.assertIn('Situation indisponible', methodes["MAJ_situation"])
        self.assertNotIn("INSERT", methodes["MAJ_situation"])
        self.assertNotIn("UPDATE", methodes["MAJ_situation"])

    def test_erreur_de_lecture_n_est_pas_interpretee_comme_absence(self):
        self.base.db.ExecuterReq("DROP TABLE factures_prefixes")
        self.base.db.Commit()
        with self.assertRaises(S.SituationIndisponible):
            self.lire()



class DescriptionReservationsTests(unittest.TestCase):
    """003 : vraies lectures SQLite fictives, rendu sans wx ni production."""

    def setUp(self):
        import sqlite3
        from types import SimpleNamespace
        from Utils import UTILS_Portail_affichage
        self.M = UTILS_Portail_affichage
        self.connexion = sqlite3.connect(":memory:")
        self.addCleanup(self.connexion.close)
        self.connexion.executescript("""
            CREATE TABLE portail_reservations (IDreservation INTEGER PRIMARY KEY,
                date TEXT, etat INTEGER, IDinscription INTEGER, IDunite INTEGER, IDaction INTEGER);
            CREATE TABLE portail_actions (IDaction INTEGER PRIMARY KEY, IDindividu INTEGER,
                IDperiode INTEGER, IDfamille INTEGER);
            CREATE TABLE portail_unites (IDunite INTEGER PRIMARY KEY, nom TEXT, IDactivite INTEGER);
            CREATE TABLE portail_periodes (IDperiode INTEGER PRIMARY KEY, IDactivite INTEGER);
            CREATE TABLE inscriptions (IDinscription INTEGER PRIMARY KEY, IDindividu INTEGER,
                IDactivite INTEGER, IDgroupe INTEGER);
            CREATE TABLE individus (IDindividu INTEGER PRIMARY KEY, nom TEXT, prenom TEXT);
            CREATE TABLE activites (IDactivite INTEGER PRIMARY KEY, nom TEXT);
            CREATE TABLE groupes (IDgroupe INTEGER PRIMARY KEY, IDactivite INTEGER, nom TEXT);
            INSERT INTO individus VALUES (10,'ENFANT-FICTIF','Lou'), (20,'AUTRE-FICTIF','Sam'),
                (30,'AUTEUR-FICTIF','Parent');
            INSERT INTO activites VALUES (1,'Accueil de loisirs Bais'),
                (2,'Accueil de loisirs La Guerche');
            INSERT INTO groupes VALUES (11,1,'6-10 ans'), (12,2,'6-10 ans');
            INSERT INTO inscriptions VALUES (101,10,1,11), (102,20,2,12);
            INSERT INTO portail_actions VALUES (1,30,1,7), (2,20,2,7);
            INSERT INTO portail_periodes VALUES (1,1),(2,2);
            INSERT INTO portail_unites VALUES (1,'Journée',1),(2,'Repas',1),(3,'Journée',2);
        """)
        self.db = SimpleNamespace(cursor=self.connexion.cursor(), isNetwork=False, echec=0)

    def ajouter(self, IDreservation, jour, etat=1, inscription=101, unite=1, action=1):
        self.connexion.execute("INSERT INTO portail_reservations VALUES (?,?,?,?,?,?)",
                              (IDreservation, jour, etat, inscription, unite, action))

    def rendre(self, action=1):
        return self.M.FormaterReservations(
            self.M.LireReservations(self.db, action), lambda jour: jour)

    def test_enfant_reel_accueil_et_neuf_lignes_sans_troncature(self):
        for i in range(9, 0, -1):
            self.ajouter(i, "2026-12-%02d" % (10 + i),
                         etat=0 if i == 9 else 1, unite=2 if i % 2 == 0 else 1)
        self.ajouter(10, "2026-12-10", inscription=102, unite=3, action=2)
        entete, puces = self.rendre()
        self.assertIn("ENFANT-FICTIF Lou", entete)
        self.assertIn("Accueil de loisirs Bais", entete)
        self.assertIn("6-10 ans", entete)
        self.assertNotIn("AUTEUR-FICTIF", entete)
        self.assertEqual(len(puces), 9)
        self.assertIn("Ajout du 2026-12-11 (Journée)", puces[0])
        self.assertIn("Ajout du 2026-12-12 (Repas)", puces[1])
        self.assertIn("Suppression du 2026-12-19 (Journée)", puces[-1])
        self.assertNotIn("AUTRE-FICTIF", "".join(puces))

    def test_plusieurs_enfants_et_accueils_distincts(self):
        self.ajouter(1, "2026-12-11")
        self.ajouter(2, "2026-12-12", inscription=102, unite=3)
        entete, puces = self.rendre()
        self.assertIn("Plusieurs enfants ou accueils", entete)
        self.assertEqual(len(puces), 2)
        self.assertIn("ENFANT-FICTIF Lou", puces[0])
        self.assertIn("Bais", puces[0])
        self.assertIn("AUTRE-FICTIF Sam", puces[1])
        self.assertIn("La Guerche", puces[1])

    def test_inscription_absente_reste_visible_avec_reference_explicitement_signalee(self):
        self.ajouter(1, "2026-12-11", inscription=999, unite=3)
        entete, puces = self.rendre()
        self.assertIn("inscription non retrouvée", entete)
        self.assertIn("référence portail", entete)
        self.assertIn("enfant non confirmé", entete)
        self.assertIn("La Guerche", entete)
        self.assertEqual(len(puces), 1)

    def test_noms_et_unites_echappes_html(self):
        self.connexion.execute("UPDATE individus SET nom='<x>&' WHERE IDindividu=10")
        self.connexion.execute("UPDATE activites SET nom='ALSH <A>' WHERE IDactivite=1")
        self.connexion.execute("UPDATE portail_unites SET nom='Repas <B>' WHERE IDunite=1")
        self.ajouter(1, "2026-12-11")
        entete, puces = self.rendre()
        self.assertIn("&lt;x&gt;&amp;", entete)
        self.assertIn("ALSH &lt;A&gt;", entete)
        self.assertIn("Repas &lt;B&gt;", puces[0])
        self.assertNotIn("<x>", entete)

    def test_echec_sql_distinct_de_l_absence_de_reservation(self):
        import sqlite3
        self.assertIn("Aucune réservation détaillée", self.rendre()[1][0])
        self.connexion.execute("DROP TABLE inscriptions")
        with self.assertRaises(sqlite3.OperationalError):
            self.rendre()



if __name__ == "__main__":
    unittest.main()
