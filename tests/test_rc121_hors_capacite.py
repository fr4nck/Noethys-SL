# -*- coding: utf-8 -*-
"""RC12.1 (A4) — forçage hors capacité : confirmation explicite (Non par défaut), décision tracée,
forçage toujours possible pour l'opérateur, réponse de la demande recalculée sur la grille enregistrée.
wx simulé ; base SQLite fictive ; garde réseau."""
import sys as _sys_garde, os as _os_garde; _sys_garde.path.insert(0, _os_garde.path.dirname(_os_garde.path.abspath(__file__)))
import _garde_reseau  # noqa: E402,F401
import datetime
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from _fixtures_noethys_db import BaseTest, RedirectionGestionDB  # noqa: E402
from Data import DATA_Tables as Tables  # noqa: E402

try:
    import wx  # noqa: E402
    from Ctrl import CTRL_Grille_cases as Cases  # noqa: E402
    from Dlg import DLG_Saisie_portail_demande as Demande  # noqa: E402
except Exception:  # pragma: no cover
    Cases = None

RACINE = Path(__file__).resolve().parents[1]


class _Case(object):
    def __init__(self, complet=True):
        self.grid = SimpleNamespace(dictUnites={1: {"nom": "Journée"}})
        self.IDindividu, self.IDfamille, self.IDunite = 51, 5, 1
        self.date = datetime.date(2027, 1, 13)
        self._complet = complet

    def HasPlaceDisponible(self):
        return not self._complet

    def GetInfosPlaces(self):
        return {1: {"nbrePlacesInitial": 1, "nbrePlacesRestantes": 0 if self._complet else 1}}


@unittest.skipIf(Cases is None, "wxPython requis")
class ConfirmationHorsCapaciteTests(unittest.TestCase):
    def confirmer(self, case, reponse, ancien="attente", nouveau="reservation"):
        boite = mock.MagicMock()
        boite.return_value.ShowModal.return_value = reponse
        with mock.patch.object(Cases.wx, "MessageDialog", boite):
            ok = Cases.ConfirmerHorsCapacite(case, ancien, nouveau)
        return ok, boite

    def test_non_par_defaut_et_refus_sans_effet(self):
        case = _Case()
        ok, boite = self.confirmer(case, wx.ID_NO)
        self.assertFalse(ok)
        style = boite.call_args.args[3]
        self.assertTrue(style & wx.NO_DEFAULT and style & wx.YES_NO)
        self.assertIn(u"HORS CAPACITÉ", boite.call_args.args[1])
        self.assertIn(u"1 place(s) au maximum, 1 déjà prise(s)", boite.call_args.args[1])
        self.assertFalse(getattr(case.grid, "decisions_hors_capacite", []))

    def test_oui_forcage_possible_et_trace(self):
        case = _Case()
        ok, _ = self.confirmer(case, wx.ID_YES)
        self.assertTrue(ok)
        self.assertEqual(case.grid.decisions_hors_capacite[0]["IDindividu"], 51)
        self.assertEqual(case.grid.decisions_hors_capacite[0]["IDfamille"], 5)

    def test_aucune_boite_s_il_reste_des_places(self):
        ok, boite = self.confirmer(_Case(complet=False), wx.ID_NO)
        self.assertTrue(ok)
        boite.assert_not_called()

    def test_aucune_boite_hors_passage_en_reservation(self):
        for ancien, nouveau in (("reservation", "reservation"), ("attente", "refus"), ("reservation", "attente")):
            ok, boite = self.confirmer(_Case(), wx.ID_NO, ancien, nouveau)
            self.assertTrue(ok)
            boite.assert_not_called()

    def test_deux_types_de_cases_branches_et_trace_a_l_enregistrement(self):
        source = (RACINE / "noethys" / "Ctrl" / "CTRL_Grille_cases.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("if ConfirmerHorsCapacite(self, ancienEtat, etat) == False :"), 2)
        grille = (RACINE / "noethys" / "Ctrl" / "CTRL_Grille.py").read_text(encoding="utf-8")
        i = grille.index("decisions_hors_capacite")
        self.assertIn(u"Réservation confirmée hors capacité", grille[i:i + 800])
        self.assertLess(i, grille.index("UTILS_Historique.InsertActions(listeAjoutsHistorique, DB=DB)"))


@unittest.skipIf(Cases is None, "wxPython requis")
class ReponseApresCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.base = BaseTest()
        self.addCleanup(self.base.fermer)
        for t in ("portail_reservations", "inscriptions", "consommations"):
            if not self.base.db.IsTableExists(t):
                self.base.db.CreationTable(t, dicoDB=Tables.DB_DATA)
        self.base.inserer("inscriptions", ["IDinscription", "IDindividu", "IDfamille", "IDactivite", "statut"],
                          [(9, 51, 5, 1, "ok")])
        self.base.inserer("portail_reservations", ["IDreservation", "date", "IDinscription", "IDunite", "IDaction", "etat"],
                          [(1, "2027-01-13", 9, 101, 2008, 1), (2, "2027-01-20", 9, 101, 2008, 1)])

    def conso(self, ID, date, etat):
        self.base.inserer("consommations", ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat"],
                          [(ID, 51, 1, date, 1, etat)])

    def test_reponse_suit_la_reservation_forcee(self):
        self.conso(27, "2027-01-13", "reservation")
        self.conso(28, "2027-01-20", "attente")
        with RedirectionGestionDB(self.base.chemin):
            reponse = Demande.ReponseReservationsEnregistrees(2008)
        self.assertEqual(reponse, u"1 réservation validée et 1 réservation en attente.")

    def test_formulations(self):
        self.assertEqual(Demande.FormaterReponseReservations(1, 0), u"1 réservation validée.")
        self.assertEqual(Demande.FormaterReponseReservations(2, 1, 1),
                         u"2 réservations validées, 1 réservation en attente et 1 réservation refusée.")
        self.assertEqual(Demande.FormaterReponseReservations(0, 0), u"Aucune modification.")

    def test_branche_correction_manuelle(self):
        source = (RACINE / "noethys" / "Dlg" / "DLG_Saisie_portail_demande.py").read_text(encoding="utf-8")
        i = source.index("Correction manuelle de la grille pour une demande déjà traitée.")
        self.assertIn("ReponseReservationsEnregistrees(self.track.IDaction)", source[i:i + 900])


if __name__ == "__main__":
    unittest.main()
