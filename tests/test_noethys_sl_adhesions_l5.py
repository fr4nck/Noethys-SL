# -*- coding: utf-8 -*-
"""Lot L5 : révision de BUG-009 (exercice par unité, persistance, choix explicite).

Tests OBLIGATOIRES (plan docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md).
Base SQLite fictive ; vraie requête de facturation (UTILS_Facturation.GetDonnees).
"""
import ast
import datetime
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

TESTS = Path(__file__).resolve().parent
for chemin in (TESTS, TESTS.parent / "noethys"):
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

import wx  # noqa: E402
_APP = wx.GetApp() or wx.App(False)

from _fixtures_noethys_db import RedirectionGestionDB  # noqa: E402
from Data import DATA_Tables as Tables  # noqa: E402
import test_vanilla_facture_prestation_sans_activite as V  # noqa: E402
from tests.test_noethys_sl_adhesions import Env  # noqa: E402
from Utils import UTILS_Adhesions_couverture as C  # noqa: E402
from Utils import UTILS_Adhesions_echeances as E  # noqa: E402
from Utils import UTILS_Facturation as F  # noqa: E402

D = datetime.date
COLONNES_PRESTA = ["IDprestation", "IDcompte_payeur", "date", "categorie", "label", "montant_initial", "montant",
                   "IDactivite", "IDfacture", "IDfamille", "IDindividu"]


def base_facturation(mode="saison"):
    """Base de facturation réelle (harnais vanilla) + paramétrage d'adhésion."""
    base, _modele = V._creer_base_facture_avec_prestation_sans_activite()
    for table in ("types_cotisations", "unites_cotisations", "cotisations", "cotisations_activites",
                  "periodes_gestion", "parametres", "inscriptions", "consommations"):
        if not base.db.IsTableExists(table):
            base.db.CreationTable(table, dicoDB=Tables.DB_DATA)
    base.db.Commit()
    base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                 [(1, "Adhesion", "individu", 0, 1)])
    base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(10, 1)])
    unites = {
        "saison": [(12, "2025-2026", "2025-09-01", "2026-08-31", None, 0),
                   (13, "2026-2027", "2026-09-01", "2027-08-31", None, 1)],
        "civile": [(10, "2026", "2026-01-01", "2026-12-31", None, 1),
                   (11, "2027", "2027-01-01", "2027-12-31", None, 0)],
        "duree": [(20, "12 mois", None, None, "j0-m0-a1", 1)],
    }[mode]
    base.inserer("unites_cotisations", ["IDunite_cotisation", "IDtype_cotisation", "nom", "date_debut", "date_fin",
                                        "duree", "defaut", "montant"],
                 [(ID, 1, nom, d, f, duree, defaut, 7.5) for ID, nom, d, f, duree, defaut in unites])
    # La facture n°1 (septembre 2026, déjà émise) est conservée telle quelle.
    return base


def lot(fac, debut, fin, **kw):
    return fac.GetDonnees(liste_activites=[10], date_debut=debut, date_fin=fin, date_edition=fin,
                          prestations=["consommation", "cotisation"], **kw).get(1)


class ExerciceTests(unittest.TestCase):

    def parametrage(self, mode):
        base = base_facturation(mode)
        self.addCleanup(base.fermer)
        with C._Session(lambda req: base.db.cursor.execute(req).fetchall()) as s:
            return C.LireParametrage(s)

    def test_decembre_facture_en_janvier_garde_l_exercice_de_decembre(self):
        for mode, attendu in (("saison", (D(2026, 9, 1), D(2027, 8, 31), "periode_unite")),
                              ("civile", (D(2026, 1, 1), D(2026, 12, 31), "periode_unite")),
                              ("duree", (D(2025, 12, 31), D(2026, 12, 31), "duree_unite"))):
            with self.subTest(mode=mode):
                self.assertEqual(F._ExerciceCotisationsFacturation(self.parametrage(mode), D(2026, 12, 31),
                                                                   D(2027, 1, 5)), attendu)

    def test_changement_de_saison_au_1er_septembre(self):
        par = self.parametrage("saison")
        self.assertEqual(F._ExerciceCotisationsFacturation(par, D(2026, 8, 31), D(2026, 9, 5))[:2],
                         (D(2025, 9, 1), D(2026, 8, 31)))
        self.assertEqual(F._ExerciceCotisationsFacturation(par, D(2026, 9, 30), D(2026, 10, 2))[:2],
                         (D(2026, 9, 1), D(2027, 8, 31)))

    def test_repli_annee_civile_sans_parametrage(self):
        self.assertEqual(F._ExerciceCotisationsFacturation(None, D(2026, 12, 31), D(2027, 1, 5)),
                         (D(2026, 1, 1), D(2026, 12, 31), "annee_civile"))


class GetDonneesTests(unittest.TestCase):

    def setUp(self):
        self.base = base_facturation("saison")
        self.addCleanup(self.base.fermer)
        self.base.inserer("prestations", COLONNES_PRESTA, [
            (300, 1, "2026-06-15", "cotisation", "Adhesion 2025-2026", 7.5, 7.5, None, None, 1, 2),
            (301, 1, "2026-12-20", "cotisation", "Adhesion 2026-2027", 7.5, 7.5, None, None, 1, 2),
            (302, 1, "2026-06-16", "consommation", "Repas juin", 4.0, 4.0, 10, None, 1, 2),
            (303, 1, "2027-01-06", "consommation", "Repas janvier", 5.0, 5.0, 10, None, 1, 2),
            (304, 1, "2026-09-03", "consommation", "Repas sept", 6.0, 6.0, 10, None, 1, 2),
        ])

    def test_changement_d_annee_ne_fait_plus_disparaitre_la_cotisation_de_la_saison(self):
        # Ancien BUG-009 (H2) : exclue au 1er janvier. L5 : même saison -> intégrée.
        with RedirectionGestionDB(self.base.chemin):
            compte = lot(F.Facturation(), D(2027, 1, 1), D(2027, 1, 31), date_anterieure=D(2026, 12, 1))
        self.assertIn(301, compte["listeIDprestations"])

    def test_cotisation_d_une_saison_passee_jamais_integree_automatiquement(self):
        with RedirectionGestionDB(self.base.chemin):
            fac = F.Facturation()
            compte = lot(fac, D(2026, 9, 1), D(2026, 9, 30), date_anterieure=D(2026, 1, 1))
            self.assertNotIn(300, compte["listeIDprestations"])   # saison 2025-2026
            self.assertIn(302, compte["listeIDprestations"])      # autres catégories inchangées
            sans = lot(fac, D(2026, 9, 1), D(2026, 9, 30))
            reports = sans["total_reports"]
            # Ni intégrée ni reportée silencieusement : seul le repas de juin (4 €) est reporté
            # (la facture n°1 du harnais est soldée) ; la cotisation 2025-2026 en est exclue.
            self.assertEqual(reports, 4)

    def test_integration_sur_choix_explicite_seulement(self):
        with RedirectionGestionDB(self.base.chemin):
            compte = lot(F.Facturation(), D(2026, 9, 1), D(2026, 9, 30), cotisations_incluses=[300])
        self.assertIn(300, compte["listeIDprestations"])
        self.assertIn(304, compte["listeIDprestations"])

    def test_lot_d_aout_facture_en_septembre_garde_la_saison_passee(self):
        with RedirectionGestionDB(self.base.chemin):
            compte = lot(F.Facturation(), D(2026, 6, 1), D(2026, 8, 31))
        self.assertEqual(set(compte["listeIDprestations"]), {300, 302})

    def test_reedition_conserve_les_lignes_et_filtre_les_reports_par_exercice(self):
        with RedirectionGestionDB(self.base.chemin):
            compte = F.Facturation().GetDonnees(listeFactures=[{
                "IDfacture": 1, "date_debut": D(2026, 9, 1), "date_fin": D(2026, 9, 30),
                "date_edition": D(2026, 9, 30), "date_echeance": None,
                "mention1": "", "mention2": "", "mention3": ""}])[1]
        self.assertEqual(set(compte["listeIDprestations"]), {100, 101})
        # Report dynamique : le repas de juin (4 €) ; la cotisation 2025-2026 jamais facturée exclue.
        self.assertEqual(compte["total_reports"], 4)

    def test_aucune_ecriture_ni_modification_des_factures(self):
        avant = self.base.db.cursor.execute("SELECT * FROM factures").fetchall(), \
            self.base.db.cursor.execute("SELECT IDprestation, IDfacture, date, montant FROM prestations").fetchall()
        with RedirectionGestionDB(self.base.chemin):
            lot(F.Facturation(), D(2026, 9, 1), D(2026, 9, 30), cotisations_incluses=[300])
        apres = self.base.db.cursor.execute("SELECT * FROM factures").fetchall(), \
            self.base.db.cursor.execute("SELECT IDprestation, IDfacture, date, montant FROM prestations").fetchall()
        self.assertEqual(avant, apres)


def seance(e, individu, date, activite=1, payeur=11):
    idp = e.prestation(individu, date, activite=activite, payeur=payeur)
    e._seq += 1
    e.base.inserer("consommations", ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat",
                                     "IDcompte_payeur", "IDprestation"],
                   [(e._seq, individu, activite, str(date), 1, "present", payeur, idp)])


def pmsl(e):
    e.base.db.ExecuterReq("UPDATE unites_cotisations SET defaut=0;")
    e.base.db.ExecuterReq("UPDATE unites_cotisations SET montant=7.5 WHERE IDunite_cotisation=12;")
    e.base.db.Commit()
    e.base.inserer("unites_cotisations", ["IDunite_cotisation", "IDtype_cotisation", "date_debut", "date_fin", "nom",
                                          "montant", "defaut"],
                   [(13, 1, "2026-09-01", "2027-08-31", "2026-2027", 7.5, 1)])


class ControleEtChoixTests(unittest.TestCase):

    def ancienne_cotisation(self, e, date="2026-06-15", IDp=700):
        e.base.inserer("prestations", ["IDprestation", "IDcompte_payeur", "date", "categorie", "label", "montant",
                                       "IDindividu", "IDfamille"],
                       [(IDp, 11, date, "cotisation", "Adhesion 2025-2026", 7.5, 100, 1)])
        e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12, IDprestation=IDp)

    def test_cotisation_anterieure_non_facturee_listee_et_jamais_perdue(self):
        with Env() as e:
            pmsl(e)
            e.base.inserer("parametres", ["categorie", "nom", "parametre"],
                           [(C.CATEGORIE_DEBUT_CONTROLE, "type_1_debut", "2025-09-01")])
            self.ancienne_cotisation(e)
            seance(e, 100, D(2026, 11, 4))
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            for debut, fin, jour in ((D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1)),
                                     (D(2027, 1, 1), D(2027, 1, 31), D(2027, 2, 3))):
                with self.subTest(jour=jour):
                    if jour.year == 2027:
                        seance(e, 100, D(2027, 1, 6))
                    r = C.ControleLot(debut, fin, [1], aujourd_hui=jour)
                    self.assertEqual(r["exercice"][:2], (D(2026, 9, 1), D(2027, 8, 31)))
                    self.assertEqual([c["IDprestation"] for c in r["cotisations_anterieures"]], [700])
            texte, _s = E.TexteAnomalies(E._proposer(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1),
                                                     D(2026, 11, 30), [1], None))
            self.assertIn(u"COTISATIONS ANTÉRIEURES NON FACTURÉES", texte)
            self.assertIn(u"intégrable sur choix explicite", texte)

    def test_sans_date_de_depart_la_dette_non_facturee_ne_disparait_pas(self):
        with Env() as e:
            pmsl(e)
            self.ancienne_cotisation(e)              # 15/06/2026, saison 2025-2026, jamais facturée
            seance(e, 100, D(2027, 1, 6))
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            r = C.ControleLot(D(2027, 1, 1), D(2027, 1, 31), [1], aujourd_hui=D(2027, 2, 3))
            self.assertEqual(r["source_debut_controle"], "periode_unite")
            self.assertEqual([c["IDprestation"] for c in r["cotisations_anterieures"]], [700])

    def test_periode_verrouillee_signalee_jamais_proposee(self):
        with Env() as e:
            pmsl(e)
            e.base.inserer("parametres", ["categorie", "nom", "parametre"],
                           [(C.CATEGORIE_DEBUT_CONTROLE, "type_1_debut", "2025-09-01")])
            self.ancienne_cotisation(e)
            e.base.inserer("periodes_gestion", ["IDperiode", "date_debut", "date_fin", "verrou_prestations",
                                                "verrou_cotisations"], [(1, "2026-01-01", "2026-06-30", 1, 0)])
            seance(e, 100, D(2026, 11, 4))
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            r = C.ControleLot(D(2026, 11, 1), D(2026, 11, 30), [1], aujourd_hui=D(2026, 12, 1))
            self.assertEqual([c["verrouillee"] for c in r["cotisations_anterieures"]], [True])
            ok, journal, ctx, g = executer_interface(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1), [0])
            self.assertEqual(journal.get("labels", []), [])
            self.assertEqual(ctx.dictParametres["cotisations_incluses"], [])

    def test_integration_explicite_decochee_par_defaut_puis_tracee(self):
        with Env() as e:
            pmsl(e)
            e.base.inserer("parametres", ["categorie", "nom", "parametre"],
                           [(C.CATEGORIE_DEBUT_CONTROLE, "type_1_debut", "2025-09-01")])
            self.ancienne_cotisation(e)
            seance(e, 100, D(2026, 11, 4))
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            ok, journal, ctx, g = executer_interface(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1), [0])
            self.assertTrue(ok)
            self.assertEqual(len(journal["labels"]), 1)
            self.assertIn(u"cotisation antérieure non facturée, à valider", journal["labels"][0])
            self.assertEqual(journal["preselection"], [])
            self.assertEqual(ctx.dictParametres["cotisations_incluses"], [700])
            with patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
                g["TracerDecisionsAdhesions"](ctx, 160, [11])
            traces = e.lire("SELECT IDcategorie, IDdonnee FROM historique ORDER BY IDcategorie")
            self.assertIn((43, 700), traces)
            self.assertEqual(e.compte("cotisations"), 2)   # aucune création, aucune modification


def _methodes(*noms):
    path = TESTS.parent / "noethys" / "Dlg" / "DLG_Factures_generation.py"
    racine = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    objet = next(x for x in racine.body if isinstance(x, ast.ClassDef) and x.name == "Dialog")
    corps = [x for x in objet.body if isinstance(x, ast.FunctionDef) and x.name in noms]
    return compile(ast.fix_missing_locations(ast.Module(body=corps, type_ignores=[])), str(path), "exec")


def executer_interface(debut, fin, jour, selection, ctx=None):
    journal = {}

    class Jour(datetime.date):
        @classmethod
        def today(cls):
            return jour

    class Choix:
        def __init__(self, parent, texte, titre, labels):
            journal["labels"] = list(labels)

        def SetSelections(self, v):
            journal["preselection"] = list(v)

        def ShowModal(self):
            return 100

        def GetSelections(self):
            return list(selection)

        def Destroy(self):
            pass
    wxf = types.SimpleNamespace(YES=1, NO=2, YES_NO=4, NO_DEFAULT=8, ICON_WARNING=16, OK=32, ICON_ERROR=64,
                                ID_OK=100, MultiChoiceDialog=Choix, MessageBox=lambda *a: 1)
    faux = types.SimpleNamespace(date=Jour, datetime=datetime.datetime, timedelta=datetime.timedelta)
    g = {"wx": wxf, "_": lambda s: s, "datetime": faux}
    exec(_methodes("PreparerCotisationsPourApercu", "TracerDecisionsAdhesions"), g)
    if ctx is None:
        ctx = types.SimpleNamespace(dictParametres={
            "prestations": ["consommation", "cotisation"], "date_debut": debut, "date_fin": fin,
            "date_anterieure": None, "listeActivites": [1], "IDcompte_payeur": None})
    from Utils import UTILS_Adhesions as A
    with patch.object(E, "datetime", faux), patch.object(A, "datetime", faux), \
            patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
        ok = g["PreparerCotisationsPourApercu"](ctx)
    return ok, journal, ctx, g


if __name__ == "__main__":
    unittest.main()
