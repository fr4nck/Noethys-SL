# -*- coding: utf-8 -*-
"""RC12.1 (A4) — réponse de la demande recalculée sur la grille enregistrée après une correction manuelle.
La confirmation et la trace spécifiques du forçage hors capacité ont été retirées (directive « l'utilisateur
est maître à bord » du 17/12/2026) : voir tests/test_directive_utilisateur_maitre_a_bord.py.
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
