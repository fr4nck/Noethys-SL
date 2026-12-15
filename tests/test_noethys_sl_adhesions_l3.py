# -*- coding: utf-8 -*-
"""Lot L3 : création sur les unités à dates fixes, transition, anticipation.

Tests OBLIGATOIRES (plan docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md).
Base SQLite fictive ; horloge simulée pour les scénarios 2027 ; aucune base réelle.
"""
import ast
import contextlib
import datetime
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import Env, D
from Utils import UTILS_Adhesions as A
from Utils import UTILS_Adhesions_couverture as C
from Utils import UTILS_Adhesions_echeances as E

NOETHYS = Path(__file__).resolve().parents[1] / "noethys"


@contextlib.contextmanager
def horloge(jour):
    class Jour(datetime.date):
        @classmethod
        def today(cls):
            return jour
    faux = types.SimpleNamespace(date=Jour, datetime=datetime.datetime, timedelta=datetime.timedelta)
    with patch.object(E, "datetime", faux), patch.object(A, "datetime", faux):
        yield faux


def pmsl(e, montant=7.5):
    """Paramétrage type Pêle-Mêle : saison 2026-2027 par défaut (dates fixes),
    année civile 2026 et saison 2025-2026 historiques, unité glissante conservée."""
    e.base.db.ExecuterReq("UPDATE unites_cotisations SET defaut=0;")
    e.base.db.ExecuterReq("UPDATE unites_cotisations SET montant=7.5 WHERE IDunite_cotisation=12;")
    e.base.db.Commit()
    e.base.inserer("unites_cotisations",
                   ["IDunite_cotisation", "IDtype_cotisation", "date_debut", "date_fin", "nom", "montant", "defaut"],
                   [(13, 1, "2026-09-01", "2027-08-31", "2026-2027", montant, 1),
                    (10, 1, "2026-01-01", "2026-12-31", "2026", 7.5, 0)])


def depart(e, date):
    e.base.inserer("parametres", ["categorie", "nom", "parametre"],
                   [(C.CATEGORIE_DEBUT_CONTROLE, C.NomParametreDebutControle(1), str(date))])


def seance(e, individu, date, activite=1, payeur=11, prestation=True, IDfacture=None, etat="reservation"):
    idp = e.prestation(individu, date, activite=activite, payeur=payeur, IDfacture=IDfacture) if prestation else None
    e._seq += 1
    e.base.inserer("consommations", ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat",
                                     "IDcompte_payeur", "IDprestation"],
                   [(e._seq, individu, activite, str(date), 1, etat, payeur, idp)])
    return e._seq


def lot(debut, fin, jour, activites=(1, 2), payeur=None):
    return E._proposer(debut, fin, jour, min(jour, fin), list(activites), payeur)


def resume(r):
    return sorted((p["IDtitulaire"], str(p["date_debut"]), str(p["date_fin"]), p["montant"], p.get("categorie"))
                  for p in r["propositions"])


class ModeTests(unittest.TestCase):

    def test_mode_selon_l_unite_par_defaut(self):
        with Env() as e:
            with C._Session() as s:
                self.assertEqual(C.ModeCreation(C.LireParametrage(s)), "duree")
            pmsl(e)
            with C._Session() as s:
                self.assertEqual(C.ModeCreation(C.LireParametrage(s)), "periode")

    def test_mode_glissant_dates_depuis_la_participation(self):
        # L5 : le mode glissant passe par le moteur commun (persistance) ;
        # dates : première participation non couverte + durée de l'unité.
        with Env() as e:
            seance(e, 100, D(2026, 10, 7))
            r = lot(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
            self.assertEqual(r["mode"], "duree")
            self.assertEqual([(p["date_debut"], p["date_fin"], p["IDunite_cotisation"], p["categorie"])
                              for p in r["propositions"]],
                             [(D(2026, 10, 7), D(2027, 10, 7), 11, "courante")])


class PropositionsPeriodeTests(unittest.TestCase):

    def test_dates_et_tarif_de_l_unite_une_proposition_par_titulaire_et_periode(self):
        with Env() as e:
            pmsl(e, montant=9.1)
            for j in (7, 14):
                seance(e, 100, D(2026, 10, j))
                seance(e, 100, D(2026, 10, j + 1), activite=2)
            seance(e, 300, D(2026, 10, 9))
            r = lot(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
            self.assertEqual(resume(r), [(100, "2026-09-01", "2027-08-31", 9.1, "courante"),
                                         (300, "2026-09-01", "2027-08-31", 9.1, "courante")])

    def test_participations_couvertes_aucune_proposition(self):
        with Env() as e:
            pmsl(e)
            e.adhesion(100, D(2026, 10, 19), D(2027, 10, 18), unite=11)       # glissante existante
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(3, "Familiale", "famille", 1, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(1, 3)])
            e.base.inserer("cotisations", ["IDcotisation", "IDfamille", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(950, 3, 3, "2026-09-01", "2027-08-31")])
            seance(e, 100, D(2026, 10, 20))
            seance(e, 300, D(2026, 10, 21), payeur=13)
            self.assertEqual(lot(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))["propositions"], [])

    def test_meme_mois_puis_mois_suivant_une_seule_proposition_persistante(self):
        with Env() as e:
            pmsl(e)
            seance(e, 100, D(2026, 10, 7), IDfacture=9001)
            seance(e, 100, D(2026, 11, 4))
            r = lot(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1))
            self.assertEqual(resume(r), [(100, "2026-09-01", "2027-08-31", 7.5, "courante")])
            self.assertEqual(r["propositions"][0]["participation"]["date"], D(2026, 10, 7))

    def test_saison_passee_proposee_decochee_avec_son_propre_tarif(self):
        with Env() as e:
            pmsl(e)
            depart(e, D(2025, 9, 1))
            seance(e, 100, D(2026, 5, 6), IDfacture=8001)      # saison 2025-2026 non couverte
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            seance(e, 100, D(2026, 11, 4))                     # couverte
            r = lot(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1))
            self.assertEqual(resume(r), [(100, "2025-09-01", "2026-08-31", 7.5, "anterieure")])

    def test_unite_absente_ou_tarif_absent_jamais_de_creation(self):
        with Env() as e:
            pmsl(e)
            seance(e, 100, D(2027, 10, 6))                     # aucune unité 2027-2028
            r = lot(D(2027, 10, 1), D(2027, 10, 31), D(2027, 11, 3))
            self.assertEqual(r["propositions"], [])
            self.assertEqual([a["motif"] for a in r["a_verifier"]], ["unite_periode_absente"])
        with Env() as e:
            pmsl(e)
            e.base.db.ExecuterReq("UPDATE unites_cotisations SET montant=NULL WHERE IDunite_cotisation=13;")
            e.base.db.Commit()
            seance(e, 100, D(2026, 10, 7))
            r = lot(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
            self.assertEqual(r["propositions"], [])
            self.assertEqual([a["motif"] for a in r["a_verifier"]], ["tarif_absent"])

    def test_structure_titulaire_une_proposition_pour_ses_membres(self):
        with Env() as e:
            pmsl(e)
            e.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"], [(400, "M", "A", 1), (401, "M", "B", 1)])
            e.base.inserer("rattachements", ["IDrattachement", "IDfamille", "IDindividu", "IDcategorie", "titulaire"],
                           [(9, 2, 400, 2, 0), (10, 2, 401, 2, 0)])
            seance(e, 400, D(2026, 10, 7), payeur=12)
            seance(e, 401, D(2026, 10, 8), payeur=12)
            r = lot(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
            self.assertEqual([p["IDtitulaire"] for p in r["propositions"]], [200])


class TransitionEtCreationTests(unittest.TestCase):

    def test_transition_calendaire_vers_saison_creation_chevauchement_et_pas_de_doublon(self):
        with Env() as e:
            pmsl(e)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 31), unite=10)
            seance(e, 100, D(2026, 12, 9))
            seance(e, 100, D(2027, 1, 6))
            with horloge(D(2027, 2, 3)):
                self.assertEqual(lot(D(2026, 12, 1), D(2026, 12, 31), D(2026, 12, 31))["propositions"], [])
                p = E.Proposer(D(2027, 1, 1), D(2027, 1, 31), D(2027, 2, 3), [1, 2])
                self.assertEqual(resume(p), [(100, "2026-09-01", "2027-08-31", 7.5, "courante")])
                res = E.Executer(p, confirmation=True, selection_propositions={E.CleProposition(p["propositions"][0])},
                                 IDutilisateur=7)
                self.assertEqual([x["statut"] for x in res], [A.STATUT_CREE])
                self.assertEqual(E.Proposer(D(2027, 1, 1), D(2027, 1, 31), D(2027, 2, 3), [1, 2])["propositions"], [])
            lignes = e.lire("SELECT IDunite_cotisation, date_debut, date_fin FROM cotisations ORDER BY IDcotisation")
            self.assertEqual(lignes, [(10, "2026-01-01", "2026-12-31"), (13, "2026-09-01", "2027-08-31")])
            presta = e.lire("SELECT montant, date FROM prestations WHERE categorie='cotisation'")
            self.assertEqual(presta, [(7.5, "2027-01-31")])

    def test_adhesion_future_chevauchante_laissee_a_verifier(self):
        with Env() as e:
            pmsl(e)
            e.adhesion(100, D(2026, 12, 1), D(2027, 11, 30), unite=11)   # future, saisie manuellement
            seance(e, 100, D(2026, 10, 7))
            with horloge(D(2026, 11, 5)):
                p = E.Proposer(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5), [1, 2])
            # L5 : détecté dès la proposition (motif historique « chevauchement »).
            self.assertEqual(p["propositions"], [])
            self.assertEqual([a["motif"] for a in p["a_verifier"]], ["chevauchement"])
            self.assertEqual(e.compte("cotisations"), 1)

    def test_selection_par_proposition_seules_les_retenues_sont_creees(self):
        with Env() as e:
            pmsl(e)
            depart(e, D(2025, 9, 1))
            seance(e, 100, D(2026, 5, 6))
            seance(e, 100, D(2026, 11, 4))
            with horloge(D(2026, 12, 1)):
                p = E.Proposer(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1), [1, 2])
                self.assertEqual([x["categorie"] for x in sorted(p["propositions"], key=lambda x: x["date_debut"])],
                                 ["anterieure", "courante"])
                courante = [x for x in p["propositions"] if x["categorie"] == "courante"][0]
                E.Executer(p, confirmation=True, selection_propositions={E.CleProposition(courante)})
            self.assertEqual(e.lire("SELECT date_debut FROM cotisations"), [("2026-09-01",)])


class AnticipationTests(unittest.TestCase):

    def test_reservation_future_sans_prestation_signalee_jamais_proposee(self):
        with Env() as e:
            pmsl(e)
            seance(e, 100, D(2027, 3, 10), prestation=False)
            r = lot(D(2026, 12, 1), D(2027, 8, 31), D(2026, 12, 14))
            self.assertEqual(r["propositions"], [])
            texte, synthese = E.TexteAnomalies(r)
            self.assertIn(u"PÉRIODES FUTURES NON COUVERTES", texte)
            self.assertNotIn(u"ADHÉSIONS MANQUANTES", texte)
            self.assertIn(u"1 réservation(s), dont 0 facturée(s) à l'avance", texte)

    def test_seance_future_facturee_a_l_avance_proposition_anticipee_validee(self):
        with Env() as e:
            pmsl(e)
            seance(e, 100, D(2027, 3, 10))
            with horloge(D(2026, 12, 14)):
                p = E.Proposer(D(2026, 12, 1), D(2027, 8, 31), D(2026, 12, 14), [1, 2])
                self.assertEqual(resume(p), [(100, "2026-09-01", "2027-08-31", 7.5, "anticipee")])
                self.assertEqual(p["propositions"][0]["date_prestation"], D(2026, 12, 14))
                res = E.Executer(p, confirmation=True, selection_propositions={E.CleProposition(p["propositions"][0])})
            self.assertEqual([x["statut"] for x in res], [A.STATUT_CREE])

    def test_annulation_apres_apercu_aucune_creation(self):
        with Env() as e:
            pmsl(e)
            IDconso = seance(e, 100, D(2027, 3, 10))
            with horloge(D(2026, 12, 14)):
                p = E.Proposer(D(2026, 12, 1), D(2027, 8, 31), D(2026, 12, 14), [1, 2])
                e.base.db.ExecuterReq("UPDATE consommations SET etat='refus' WHERE IDconso=%d" % IDconso)
                e.base.db.Commit()
                with self.assertRaises(ValueError):
                    E.Executer(p, confirmation=True, selection_propositions={E.CleProposition(p["propositions"][0])})
            self.assertEqual(e.compte("cotisations"), 0)

    def test_passe_et_futur_distincts_et_absence_de_date_fixe_signalee(self):
        with Env() as e:
            pmsl(e)
            seance(e, 100, D(2026, 12, 2))
            seance(e, 300, D(2027, 2, 3), prestation=False)
            r = lot(D(2026, 12, 1), D(2027, 8, 31), D(2026, 12, 14))
            texte, synthese = E.TexteAnomalies(r)
            self.assertLess(texte.index(u"ADHÉSIONS MANQUANTES"), texte.index(u"PÉRIODES FUTURES"))
            self.assertIn(u"aucune date de départ fixe", texte)
            depart(e, D(2025, 9, 1))
            texte, _s = E.TexteAnomalies(lot(D(2026, 12, 1), D(2027, 8, 31), D(2026, 12, 14)))
            self.assertNotIn(u"aucune date de départ fixe", texte)


class Bug009PreserveTests(unittest.TestCase):

    def test_prestation_datee_dans_l_exercice_retenu_par_bug009(self):
        from Utils import UTILS_Facturation as UF
        with Env() as e:
            pmsl(e)
            seance(e, 100, D(2026, 12, 9))
            r = lot(D(2026, 12, 1), D(2026, 12, 31), D(2027, 1, 5))
            date = r["propositions"][0]["date_prestation"]
            annee = UF._AnneeCotisationsFacturation(D(2026, 12, 31), D(2027, 1, 5))
            self.assertEqual((date, annee), (D(2026, 12, 31), 2026))


def _methode(nom):
    path = NOETHYS / "Dlg" / "DLG_Factures_generation.py"
    racine = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    objet = next(x for x in racine.body if isinstance(x, ast.ClassDef) and x.name == "Dialog")
    noeud = next(x for x in objet.body if isinstance(x, ast.FunctionDef) and x.name == nom)
    return compile(ast.fix_missing_locations(ast.Module(body=[noeud], type_ignores=[])), str(path), "exec")


class InterfaceTests(unittest.TestCase):

    def test_seules_les_periodes_courantes_sont_precochees(self):
        with Env() as e:
            pmsl(e)
            depart(e, D(2025, 9, 1))
            seance(e, 100, D(2026, 5, 6))
            seance(e, 100, D(2026, 11, 4))
            journal = {}

            class Choix:
                def __init__(self, parent, texte, titre, labels):
                    journal["labels"] = list(labels)

                def SetSelections(self, v):
                    journal["preselection"] = list(v)

                def ShowModal(self):
                    return 100

                def GetSelections(self):
                    return []

                def Destroy(self):
                    pass
            wx = types.SimpleNamespace(YES=1, NO=2, YES_NO=4, NO_DEFAULT=8, ICON_WARNING=16, OK=32, ICON_ERROR=64,
                                       ID_OK=100, MultiChoiceDialog=Choix, MessageBox=lambda *a: 1)
            with horloge(D(2026, 12, 1)) as faux:
                g = {"wx": wx, "_": lambda s: s, "datetime": faux}
                exec(_methode("PreparerCotisationsPourApercu"), g)
                ctx = types.SimpleNamespace(dictParametres={
                    "prestations": ["consommation", "cotisation"], "date_debut": D(2026, 11, 1),
                    "date_fin": D(2026, 11, 30), "date_anterieure": None, "listeActivites": [1],
                    "IDcompte_payeur": None})
                with patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
                    self.assertTrue(g["PreparerCotisationsPourApercu"](ctx))
            self.assertEqual(len(journal["labels"]), 2)
            anterieure = [i for i, l in enumerate(journal["labels"]) if u"période passée, à valider" in l]
            self.assertEqual(len(anterieure), 1)
            self.assertNotIn(anterieure[0], journal["preselection"])
            self.assertEqual(len(journal["preselection"]), 1)
            self.assertEqual(ctx._controle_cotisations["refusees"], [100])
            self.assertEqual(e.compte("cotisations"), 0)


if __name__ == "__main__":
    unittest.main()
