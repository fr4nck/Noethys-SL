# -*- coding: utf-8 -*-
"""Lot L2 : contrôle persistant et nominatif des adhésions en facturation.

Tests OBLIGATOIRES (plan docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md).
Base SQLite fictive ; wx simulé pour les boîtes ; aucune base réelle.
"""
import ast
import datetime
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import Env, D
from Utils import UTILS_Adhesions as A
from Utils import UTILS_Adhesions_couverture as C
from Utils import UTILS_Adhesions_echeances as E

NOETHYS = Path(__file__).resolve().parents[1] / "noethys"


def parametrer_debut(e, date, IDtype=1):
    e.base.inserer("parametres", ["categorie", "nom", "parametre"],
                   [(C.CATEGORIE_DEBUT_CONTROLE, C.NomParametreDebutControle(IDtype), str(date))])


def saison(e, ID=13, debut="2026-09-01", fin="2027-08-31", nom="2026-2027", montant=7.5):
    """Paramétrage de saison (type PMSL) : l'unité 13 devient l'unité par
    défaut (mode « périodes », L3/L5) ; les autres saisons restent annexes."""
    if ID == 13:
        e.base.db.ExecuterReq("UPDATE unites_cotisations SET defaut=0;")
        e.base.db.Commit()
    e.base.inserer("unites_cotisations",
                   ["IDunite_cotisation", "IDtype_cotisation", "date_debut", "date_fin", "nom", "montant", "defaut"],
                   [(ID, 1, debut, fin, nom, montant, 1 if ID == 13 else 0)])


def jour_facture(e, individu, date, activite=1, payeur=11, IDfacture=None):
    """Consommation + prestation liée, éventuellement déjà facturée."""
    idp = e.prestation(individu, date, activite=activite, payeur=payeur, IDfacture=IDfacture)
    e._seq += 1
    e.base.inserer("consommations", ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat",
                                     "IDcompte_payeur", "IDprestation"],
                   [(e._seq, individu, activite, str(date), 1, "present", payeur, idp)])
    return idp


class PersistanceTests(unittest.TestCase):

    def test_anomalie_persistante_apres_facture_et_changement_de_mois(self):
        with Env() as e:
            saison(e)
            for j in (7, 14):
                jour_facture(e, 100, D(2026, 10, j), IDfacture=9001)   # octobre déjà facturé
            jour_facture(e, 100, D(2026, 11, 4))
            r = C.ControleLot(D(2026, 11, 1), D(2026, 11, 30), [1], aujourd_hui=D(2026, 12, 1))
            self.assertEqual([(g["IDtitulaire"], g["premiere"], g["nb"], g["nb_facturees"]) for g in r["anomalies"]],
                             [(100, D(2026, 10, 7), 3, 2)])
            self.assertEqual(r["source_debut_controle"], "periode_unite")
            self.assertEqual(r["debut_controle"], D(2026, 9, 1))

    def test_date_parametree_ne_glisse_jamais_au_changement_d_annee_ou_de_saison(self):
        with Env() as e:
            saison(e)
            saison(e, ID=14, debut="2027-09-01", fin="2028-08-31", nom="2027-2028")
            parametrer_debut(e, D(2025, 9, 1))
            jour_facture(e, 100, D(2026, 10, 7), IDfacture=9001)
            jour_facture(e, 100, D(2027, 10, 6))
            r = C.ControleLot(D(2027, 10, 1), D(2027, 10, 31), [1], aujourd_hui=D(2027, 11, 5))
            self.assertEqual(r["debut_controle"], D(2025, 9, 1))
            self.assertEqual(r["source_debut_controle"], "parametre")
            self.assertEqual(sorted((g["premiere"], g["unite"]["nom"]) for g in r["anomalies"]),
                             [(D(2026, 10, 7), "2026-2027"), (D(2027, 10, 6), "2027-2028")])

    def test_regularisation_fait_disparaitre_l_anomalie(self):
        with Env() as e:
            saison(e)
            jour_facture(e, 100, D(2026, 10, 7), IDfacture=9001)
            jour_facture(e, 100, D(2026, 11, 4))
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            r = C.ControleLot(D(2026, 11, 1), D(2026, 11, 30), [1], aujourd_hui=D(2026, 12, 1))
            self.assertEqual(r["anomalies"], [])

    def test_comportement_par_defaut_documente(self):
        # L5 : à défaut d'unité à dates fixes contenant le début du lot, le
        # contrôle part du début du lot moins la durée de l'unité glissante ;
        # l'année civile n'est plus qu'un dernier recours (aucune unité).
        with Env() as e:
            jour_facture(e, 100, D(2027, 2, 3))
            r = C.ControleLot(D(2027, 2, 1), D(2027, 2, 28), [1], aujourd_hui=D(2027, 3, 1))
            self.assertEqual((r["debut_controle"], r["source_debut_controle"]), (D(2026, 2, 1), "duree_unite"))
            # Paramètre multiple : jamais deviné, signalé, défaut appliqué.
            parametrer_debut(e, D(2025, 9, 1))
            parametrer_debut(e, D(2026, 1, 1))
            r = C.ControleLot(D(2027, 2, 1), D(2027, 2, 28), [1], aujourd_hui=D(2027, 3, 1))
            self.assertEqual(r["erreur_debut_controle"], "debut_controle_ambigu")
            self.assertEqual(r["source_debut_controle"], "duree_unite")
            # Dernier recours : aucune unité exploitable -> année civile.
            e.base.db.ExecuterReq("DELETE FROM unites_cotisations;")
            e.base.db.ExecuterReq("DELETE FROM parametres;")
            e.base.db.Commit()
            r = C.ControleLot(D(2027, 2, 1), D(2027, 2, 28), [1], aujourd_hui=D(2027, 3, 1))
            self.assertEqual((r["debut_controle"], r["source_debut_controle"]), (D(2027, 1, 1), "annee_civile"))

    def test_activite_non_cochee_controlee_pour_les_personnes_facturees(self):
        with Env() as e:
            saison(e)
            jour_facture(e, 100, D(2026, 10, 7), activite=3)   # activité facturée, non soumise
            jour_facture(e, 100, D(2026, 10, 8), activite=1)   # activité soumise, non cochée
            r = C.ControleLot(D(2026, 10, 1), D(2026, 10, 31), [3], aujourd_hui=D(2026, 11, 5))
            self.assertEqual([sorted(g["activites"]) for g in r["anomalies"]], [[1]])


class AffichageTests(unittest.TestCase):

    def propo(self, e, debut, fin, jour, activites=(1, 2)):
        return E._proposer(debut, fin, jour, min(jour, fin), list(activites), None)

    def test_une_ligne_par_personne_activites_et_periode_et_motif(self):
        with Env() as e:
            saison(e)
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)
            jour_facture(e, 100, D(2026, 10, 7), activite=1, IDfacture=9001)
            jour_facture(e, 100, D(2026, 10, 8), activite=2)
            jour_facture(e, 100, D(2026, 11, 4), activite=1)
            texte, synthese = E.TexteAnomalies(self.propo(e, D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1)))
            self.assertEqual(len(synthese), 1)
            self.assertEqual(texte.count(u"DUPUIS"), 1)
            for attendu in (u"Activite A", u"Activite B", u"du 07/10/2026 au 04/11/2026", u"[2026-2027]",
                            u"3 participation(s), dont 1 déjà facturée(s)", u"adhésion expirée le 31/08/2026"):
                self.assertIn(attendu, texte)

    def test_integrite_signalee_distinctement_sans_reparation(self):
        with Env() as e:
            saison(e)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13, IDprestation=987654)
            e.adhesion(100, D(2020, 1, 1), D(2020, 12, 31), unite=12, IDprestation=987655)  # hors période
            jour_facture(e, 100, D(2026, 11, 4))
            avant = e.lire("SELECT * FROM cotisations")
            texte, synthese = E.TexteAnomalies(self.propo(e, D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1)))
            self.assertIn(u"intégrité", texte)
            self.assertEqual(texte.count(u"prestation introuvable"), 1)   # 2020 : hors période contrôlée
            self.assertIn(u"prestation introuvable", texte)
            self.assertNotIn(u"non couvert", texte)        # adhésion valide : couverture conservée
            self.assertEqual(e.lire("SELECT * FROM cotisations"), avant)

    def test_texte_limite_avec_renvoi_a_l_historique(self):
        propo = {"anomalies": [], "noms": {}, "debut_controle": D(2025, 9, 1), "source_debut_controle": "parametre",
                 "a_verifier": [{"IDindividu": i, "motif": "payeur_indeterminable"} for i in range(1, 31)]}
        texte, synthese = E.TexteAnomalies(propo, lignes_max=25)
        self.assertEqual(len(synthese), 30)
        self.assertIn(u"et 5 autre(s) personne(s)", texte)
        self.assertIn(u"date saisie dans le type d'adhésion", texte)


def _methodes(*noms):
    path = NOETHYS / "Dlg" / "DLG_Factures_generation.py"
    racine = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    objet = next(x for x in racine.body if isinstance(x, ast.ClassDef) and x.name == "Dialog")
    corps = [x for x in objet.body if isinstance(x, ast.FunctionDef) and x.name in noms]
    return compile(ast.fix_missing_locations(ast.Module(body=corps, type_ignores=[])), str(path), "exec")


class ParcoursFacturationTests(unittest.TestCase):

    def executer(self, prestations, jour, reponse=1, selection=None):
        journal = {"messages": [], "choix": []}

        class Jour(datetime.date):
            @classmethod
            def today(cls):
                return jour

        class Choix:
            def __init__(self, parent, texte, titre, labels):
                journal["choix"] = list(labels)

            def SetSelections(self, v):
                pass

            def ShowModal(self):
                return 100

            def GetSelections(self):
                return list(range(len(journal["choix"]))) if selection is None else selection

            def Destroy(self):
                pass

        def boite(message, titre, style, parent):
            journal["messages"].append((titre, message))
            return reponse

        wx = types.SimpleNamespace(YES=1, NO=2, YES_NO=4, NO_DEFAULT=8, ICON_WARNING=16, OK=32,
                                   ICON_ERROR=64, ID_OK=100, MultiChoiceDialog=Choix, MessageBox=boite)
        faux = types.SimpleNamespace(date=Jour, datetime=datetime.datetime, timedelta=datetime.timedelta)
        g = {"wx": wx, "_": lambda s: s, "datetime": faux}
        exec(_methodes("PreparerCotisationsPourApercu", "TracerDecisionsAdhesions"), g)
        ctx = types.SimpleNamespace(dictParametres={
            "prestations": list(prestations), "date_debut": D(2026, 11, 1), "date_fin": D(2026, 11, 30),
            "date_anterieure": None, "listeActivites": [1], "IDcompte_payeur": None})
        with patch.object(E, "datetime", faux), patch.object(E.A, "datetime", faux), \
                patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
            ok = g["PreparerCotisationsPourApercu"](ctx)
        return ok, journal, g, ctx

    def test_sans_cotisations_detection_nominative_sans_creation_et_trace(self):
        with Env() as e:
            saison(e)
            jour_facture(e, 100, D(2026, 10, 7), IDfacture=9001)
            jour_facture(e, 100, D(2026, 11, 4))
            ok, journal, g, ctx = self.executer(("consommation",), D(2026, 12, 1))
            self.assertTrue(ok)
            self.assertEqual([t for t, _m in journal["messages"]], [u"Adhésions à régulariser"])
            message = journal["messages"][0][1]
            self.assertIn(u"DUPUIS", message)
            self.assertIn(u"aucune adhésion ne sera créée", message)
            self.assertEqual(journal["choix"], [])
            self.assertEqual(ctx._controle_cotisations["statut"], "detection")
            self.assertEqual(e.compte("cotisations"), 0)
            # Après émission : une trace par personne, catégorie 22 connue de la RC11.5.
            with patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
                n = g["TracerDecisionsAdhesions"](ctx, 157, [11])
            self.assertEqual(n, 1)
            traces = e.lire("SELECT IDcategorie, IDindividu, IDfamille, IDdonnee, action FROM historique")
            self.assertEqual([(t[0], t[1], t[2], t[3]) for t in traces], [(22, 100, 1, 157)])
            self.assertIn(u"lot 157", traces[0][4])
            self.assertEqual(e.compte("cotisations"), 0)

    def test_aucune_trace_pour_un_payeur_non_emis(self):
        with Env() as e:
            saison(e)
            jour_facture(e, 100, D(2026, 11, 4))
            ok, journal, g, ctx = self.executer(("consommation",), D(2026, 12, 1))
            self.assertEqual(g["TracerDecisionsAdhesions"](ctx, 157, [12]), 0)
            self.assertEqual(e.compte("historique"), 0)

    def test_refus_revient_aux_parametres_sans_ecriture(self):
        with Env() as e:
            saison(e)
            jour_facture(e, 100, D(2026, 11, 4))
            ok, journal, g, ctx = self.executer(("consommation", "cotisation"), D(2026, 12, 1), reponse=2)
            self.assertFalse(ok)
            self.assertEqual((e.compte("cotisations"), e.compte("historique")), (0, 0))

    def test_proposition_non_retenue_tracee(self):
        with Env() as e:
            jour_facture(e, 100, D(2026, 11, 4))
            ok, journal, g, ctx = self.executer(("consommation", "cotisation"), D(2026, 12, 1), selection=[])
            self.assertTrue(ok)
            self.assertEqual(ctx._controle_cotisations["refusees"], [100])
            with patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
                g["TracerDecisionsAdhesions"](ctx, 158, [11])
            action = e.lire("SELECT action FROM historique")[0][0]
            self.assertIn(u"proposition d'adhésion non retenue", action)
            self.assertEqual(e.compte("cotisations"), 0)

    def test_trace_appelee_apres_l_emission_seulement(self):
        source = (NOETHYS / "Dlg" / "DLG_Factures_generation_selection.py").read_text(encoding="utf-8")
        self.assertLess(source.index("UTILS_Factures_lot.EnregistrerLot("), source.index("TracerDecisionsAdhesions"))


class ChargeTests(unittest.TestCase):

    def test_controle_lot_une_connexion_et_select_constants(self):
        def mesurer(nb_enfants, nb_jours):
            with Env() as e:
                lignes, ID = [], 50000
                for k in range(nb_enfants):
                    ind = 2000 + k
                    e.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"], [(ind, "E", "x", 1)])
                    for j in range(nb_jours):
                        ID += 1
                        lignes.append((ID, ind, 1, str(D(2026, 9, 1) + datetime.timedelta(days=j)), 1, "present", 11))
                e.base.inserer("consommations", ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat",
                                                 "IDcompte_payeur"], lignes)
                ouvertures = []
                vrai = A.GestionDB.DB

                def compter(*a, **k):
                    ouvertures.append(k)
                    return vrai(*a, **k)
                with patch.object(A.GestionDB, "DB", side_effect=compter):
                    r = C.ControleLot(D(2026, 9, 1), D(2027, 3, 31), [1], aujourd_hui=D(2027, 4, 1))
                return len(ouvertures), r["nb_select"], sum(g["nb"] for g in r["anomalies"])
        petit, grand = mesurer(2, 20), mesurer(40, 210)
        self.assertEqual((petit[2], grand[2]), (40, 8400))
        self.assertEqual((petit[0], grand[0]), (1, 1))
        self.assertEqual(petit[1], grand[1])


class TypeCotisationDebutControleTests(unittest.TestCase):
    """Date de départ dans la fenêtre EXISTANTE du type (même transaction)."""

    def setUp(self):
        import test_noethys_sl_type_cotisation_erreurs as T
        self.T = T
        self.base_test = T._Base("setUp")
        self.base_test.setUp()
        self.addCleanup(self.base_test.doCleanups)

    def hote_avec_date(self, valeur):
        class _Date:
            def __init__(self, v):
                self.v = v

            def GetDate(self):
                return self.v

            def SetDate(self, v):
                self.v = A._en_date(v)

            def FonctionValiderDate(self):
                return True

            def Enable(self, actif=True):
                pass
        h = self.base_test.type_existant()
        h.ctrl_debut_controle = _Date(valeur)
        return h

    def valeurs(self):
        return [r[0] for r in self.base_test.lignes(
            "SELECT parametre FROM parametres WHERE categorie='%s' AND nom='type_1_debut'" % C.CATEGORIE_DEBUT_CONTROLE)]

    def test_saisie_modification_et_effacement(self):
        h = self.hote_avec_date(D(2025, 9, 1))
        self.assertTrue(self.base_test.ok(h))
        self.assertEqual(self.valeurs(), ["2025-09-01"])
        relu = self.T.hote(1)
        relu.ctrl_debut_controle = type(h.ctrl_debut_controle)(None)
        relu.Importation()
        self.assertEqual(relu.ctrl_debut_controle.GetDate(), D(2025, 9, 1))
        relu.ctrl_debut_controle.v = D(2026, 1, 1)
        self.assertTrue(self.base_test.ok(relu))
        self.assertEqual(self.valeurs(), ["2026-01-01"])
        relu.ctrl_debut_controle.v = None
        self.assertTrue(self.base_test.ok(relu))
        self.assertEqual(self.valeurs(), [])

    def test_fenetre_sans_champ_ne_touche_pas_la_date(self):
        self.base_test.base.inserer("parametres", ["categorie", "nom", "parametre"],
                                    [(C.CATEGORIE_DEBUT_CONTROLE, "type_1_debut", "2025-09-01")])
        h = self.base_test.type_existant()
        self.assertTrue(self.base_test.ok(h))
        self.assertEqual(self.valeurs(), ["2025-09-01"])


if __name__ == "__main__":
    unittest.main()
