# -*- coding: utf-8 -*-
"""Lot L0 : recette de référence des causes racines de l'audit du 14/12/2026.

Chaque test marqué `expectedFailure` décrit le comportement VOULU (décision
PMSL du 14/12/2026) et échoue sur le code actuel ; le lot indiqué doit le
faire réussir, puis retirer le marqueur. Les tests sans marqueur sont des
gardes qui doivent rester vertes à chaque lot.

Base SQLite fictive (RedirectionGestionDB), wx simulé ; aucune base réelle.
Références : docs/diagnostics/AUDIT_ADHESIONS_FACTURATION_2026-12-14.md,
docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md.
"""
import ast
import datetime
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import Env, D
from Utils import UTILS_Adhesions_echeances as E

NOETHYS = Path(__file__).resolve().parents[1] / "noethys"


def lot(e, debut, fin, jour, activites=(1, 2)):
    """Contrôle de facturation tel que lancé le `jour` (sans contrainte d'horloge)."""
    return E._proposer(debut, fin, jour, min(jour, fin), list(activites), None)


def titulaires_proposes(resultat):
    return {p["IDtitulaire"] for p in resultat["propositions"]}


def config_saison(e, montant=7.5):
    """Paramétrage type PMSL : saison 2026-2027 à dates fixes par défaut,
    unité à durée conservée mais non par défaut, année civile 2026 historique."""
    e.base.db.ExecuterReq("UPDATE unites_cotisations SET defaut=0;")
    e.base.db.Commit()
    e.base.inserer("unites_cotisations",
                   ["IDunite_cotisation", "IDtype_cotisation", "date_debut", "date_fin", "nom", "montant", "defaut"],
                   [(13, 1, "2026-09-01", "2027-08-31", "2026-2027", montant, 1),
                    (10, 1, "2026-01-01", "2026-12-31", "2026", montant, 0)])


class GardesTests(unittest.TestCase):
    """Comportements déjà conformes : doivent rester verts."""

    def test_l_emission_d_une_facture_ne_fait_pas_disparaitre_l_anomalie(self):
        # Audit A.a : même période relancée après facture -> même résultat.
        with Env() as e:
            for j in (7, 14):
                e.conso(100, D(2026, 10, j))
            avant = titulaires_proposes(lot(e, D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5)))
            e.base.db.ExecuterReq("UPDATE consommations SET IDprestation=NULL;")
            e.prestation(100, D(2026, 10, 7), IDfacture=9001)
            apres = titulaires_proposes(lot(e, D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5)))
            self.assertEqual(avant, {100})
            self.assertEqual(apres, avant)

    def test_le_controle_n_ecrit_rien(self):
        with Env() as e:
            e.conso(100, D(2026, 10, 7))
            lot(e, D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
            self.assertEqual((e.compte("cotisations"), e.compte("prestations"), e.compte("historique")), (0, 0, 0))

    def test_reservation_future_jamais_financee(self):
        with Env() as e:
            e.conso(100, D(2027, 1, 6))
            self.assertEqual(lot(e, D(2026, 12, 1), D(2027, 1, 31), D(2026, 12, 14))["propositions"], [])

    def test_participation_couverte_aucune_proposition(self):
        with Env() as e:
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=12)
            e.conso(100, D(2026, 10, 7))
            self.assertEqual(lot(e, D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))["propositions"], [])


class PersistanceL2Tests(unittest.TestCase):
    """CR-1 / CR-8 : l'anomalie ne doit pas disparaître au changement de période."""

    def test_lot_du_mois_suivant_propose_encore(self):
        with Env() as e:
            for j in (7, 14):
                e.conso(100, D(2026, 10, j))
            e.conso(100, D(2026, 11, 4))
            r = lot(e, D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1))
            self.assertIn(100, titulaires_proposes(r))

    def test_anomalie_anterieure_ne_masque_pas_le_mois_courant(self):
        # Avec 'premiere_participation_anterieure', le break masque novembre.
        with Env() as e:
            e.conso(100, D(2026, 10, 7))
            e.conso(100, D(2026, 11, 4))
            r = lot(e, D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1))
            motifs = {a["motif"] for a in r["a_verifier"] if a.get("IDindividu") == 100}
            self.assertNotIn("premiere_participation_anterieure", motifs)

    def test_changement_d_annee_conserve_l_anomalie_de_la_saison(self):
        with Env() as e:
            config_saison(e)
            e.conso(100, D(2026, 10, 7))
            e.conso(100, D(2027, 1, 6))
            r = lot(e, D(2027, 1, 1), D(2027, 1, 31), D(2027, 2, 3))
            props = [p for p in r["propositions"] if p["IDtitulaire"] == 100]
            self.assertEqual(len(props), 1)
            self.assertLessEqual(props[0]["date_debut"], D(2026, 10, 7))


class ModeleSaisonL3Tests(unittest.TestCase):
    """CR-6 / D5 : création sur l'unité à dates fixes, chevauchement admis."""

    def test_creation_aux_dates_de_l_unite_de_saison_et_a_son_tarif(self):
        with Env() as e:
            config_saison(e, montant=8.4)
            e.conso(100, D(2026, 10, 7))
            r = lot(e, D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
            p = r["propositions"][0]
            self.assertEqual((p["date_debut"], p["date_fin"], p["montant"]),
                             (D(2026, 9, 1), D(2027, 8, 31), 8.4))

    def test_transition_calendaire_vers_saison_chevauchement_admis(self):
        with Env() as e:
            config_saison(e)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 31), unite=10)
            e.conso(100, D(2026, 12, 9))   # couverte par l'adhésion 2026
            e.conso(100, D(2027, 1, 6))    # plus couverte
            r = lot(e, D(2027, 1, 1), D(2027, 1, 31), D(2027, 2, 3))
            props = [p for p in r["propositions"] if p["IDtitulaire"] == 100]
            # Nouvelle adhésion = saison paramétrée, qui chevauche l'adhésion 2026.
            self.assertEqual([(p["date_debut"], p["date_fin"]) for p in props],
                             [(D(2026, 9, 1), D(2027, 8, 31))])
            self.assertFalse([a for a in r["a_verifier"] if a["motif"] == "chevauchement"])

    def test_transition_avant_expiration_rien_n_est_propose(self):
        # Garde : tant que la participation est couverte, aucune proposition.
        with Env() as e:
            config_saison(e)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 31), unite=10)
            e.conso(100, D(2026, 12, 9))
            self.assertEqual(lot(e, D(2026, 12, 1), D(2026, 12, 31), D(2026, 12, 14))["propositions"], [])

    def test_adhesion_d_un_autre_type_exige_empeche_une_double_adhesion(self):
        with Env() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(2, "Licence multisport", "individu", 0, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(1, 2)])
            e.base.inserer("cotisations", ["IDcotisation", "IDindividu", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(901, 100, 2, "2026-09-01", "2027-08-31")])
            e.conso(100, D(2026, 10, 7))
            self.assertEqual(lot(e, D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))["propositions"], [])

    def test_adhesion_familiale_exigee_empeche_une_double_adhesion(self):
        with Env() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(3, "Adhesion familiale", "famille", 1, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(1, 3)])
            e.base.inserer("cotisations", ["IDcotisation", "IDfamille", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(902, 1, 3, "2026-09-01", "2027-08-31")])
            e.conso(100, D(2026, 10, 7))
            self.assertEqual(lot(e, D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))["propositions"], [])


def _methode(nom):
    path = NOETHYS / "Dlg" / "DLG_Factures_generation.py"
    racine = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    objet = next(x for x in racine.body if isinstance(x, ast.ClassDef) and x.name == "Dialog")
    noeud = next(x for x in objet.body if isinstance(x, ast.FunctionDef) and x.name == nom)
    return compile(ast.fix_missing_locations(ast.Module(body=[noeud], type_ignores=[])), str(path), "exec")


class InterfaceFacturationL2Tests(unittest.TestCase):
    """CR-2 / CR-4 : signalement nominatif, contrôle même sans 'Cotisations'."""

    def executer(self, prestations, jour):
        messages = []

        class Jour(datetime.date):
            @classmethod
            def today(cls):
                return jour

        class Choix:
            def __init__(self, parent, texte, titre, labels):
                messages.append(texte + "\n" + "\n".join(labels))

            def SetSelections(self, v):
                pass

            def ShowModal(self):
                return 100

            def GetSelections(self):
                return []

            def Destroy(self):
                pass

        wx = types.SimpleNamespace(YES=1, NO=2, YES_NO=4, NO_DEFAULT=8, ICON_WARNING=16, OK=32,
                                   ICON_ERROR=64, ID_OK=100, MultiChoiceDialog=Choix,
                                   MessageBox=lambda m, *a: messages.append(m) or 1)
        faux = types.SimpleNamespace(date=Jour, datetime=datetime.datetime, timedelta=datetime.timedelta)
        g = {"wx": wx, "_": lambda s: s, "datetime": faux}
        exec(_methode("PreparerCotisationsPourApercu"), g)
        ctx = types.SimpleNamespace(dictParametres={
            "prestations": list(prestations), "date_debut": D(2026, 11, 1), "date_fin": D(2026, 11, 30),
            "date_anterieure": None, "listeActivites": [1], "IDcompte_payeur": None})
        with patch.object(E, "datetime", faux), patch.object(E.A, "datetime", faux), \
                patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
            ok = g["PreparerCotisationsPourApercu"](ctx)
        return ok, "\n".join(messages)

    def test_le_signalement_nomme_les_enfants(self):
        with Env() as e:
            e.conso(100, D(2026, 10, 7))
            e.conso(100, D(2026, 11, 4))
            ok, texte = self.executer(("consommation", "cotisation"), D(2026, 12, 1))
            self.assertTrue(ok)               # jamais bloquant (principe du 16/11/2026)
            self.assertIn("DUPUIS", texte)

    def test_controle_actif_meme_si_cotisations_decochees(self):
        with Env() as e:
            e.conso(100, D(2026, 11, 4))
            ok, texte = self.executer(("consommation",), D(2026, 12, 1))
            self.assertTrue(ok)
            self.assertIn("DUPUIS", texte)


class ListeNativeL6Tests(unittest.TestCase):
    """CR-7 / D3 : défauts de la liste native."""

    def natif(self, e, jour):
        from Utils import UTILS_Cotisations_manquantes as CM
        e.base.db.ExecuterReq("UPDATE activites SET date_debut='2000-01-01', date_fin='2999-01-01';")
        e.base.db.Commit()
        with patch.object(CM, "UTILS_Titulaires", types.SimpleNamespace(GetTitulaires=lambda: {})):
            return CM.GetListeCotisationsManquantes(dateReference=jour, concernes=True)

    def inscrire(self, e, ind, fam):
        e._seq += 1
        e.base.inserer("inscriptions", ["IDinscription", "IDindividu", "IDfamille", "IDactivite", "IDgroupe",
                                        "IDcompte_payeur", "date_inscription", "parti", "statut"],
                       [(e._seq, ind, fam, 1, 1, 11, "2026-09-01", 0, "ok")])

    def test_adhesion_individuelle_ne_couvre_pas_le_frere(self):
        with Env() as e:
            self.inscrire(e, 100, 1)
            self.inscrire(e, 300, 1)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=12)
            self.assertIn(1, self.natif(e, datetime.date.today()))

    def test_adhesion_qui_expire_bientot_n_est_pas_manquante(self):
        with Env() as e:
            self.inscrire(e, 100, 1)
            jour = datetime.date.today()
            e.adhesion(100, jour - datetime.timedelta(days=300), jour + datetime.timedelta(days=5), unite=12)
            self.assertNotIn(1, self.natif(e, jour))


if __name__ == "__main__":
    unittest.main()
