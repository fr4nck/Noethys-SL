# -*- coding: utf-8 -*-
"""RC12.1 (A5) — fusion des courriels de l'éditeur : champs fournis pour les destinataires choisis dans
l'éditeur (familles, individus), valeurs différentes par destinataire, champ sans valeur = texte vide,
conversion identique pour la vérification et l'envoi. La preuve sur messages réellement reçus est faite par
la campagne graphique (capture SMTP locale)."""
import sys as _sys_garde, os as _os_garde; _sys_garde.path.insert(0, _os_garde.path.dirname(_os_garde.path.abspath(__file__)))
import _garde_envois  # noqa: E402,F401
import datetime
import unittest
from pathlib import Path
from types import SimpleNamespace

RACINE = Path(__file__).resolve().parents[1]
try:
    import wx  # noqa: E402,F401
    from Ol import OL_Destinataires_emails as OL  # noqa: E402
    from Dlg import DLG_Mailer  # noqa: E402
except Exception:  # pragma: no cover
    OL = None


class _Infos(object):
    def __init__(self):
        self.appels = []
        self.valeurs = {("famille", 3): {"{FAMILLE_NOM}": u"MARTIN-RECETTE Paul et Claire",
                                         "{COTISATIONS_MANQUANTES}": u"Adhésion annuelle de Zoé"},
                        ("famille", 4): {"{FAMILLE_NOM}": u"BERNARD-RECETTE Marc", "{COTISATIONS_MANQUANTES}": u""},
                        ("individu", 120): {"{INDIVIDU_PRENOM}": u"Yann"}}

    def GetDictValeurs(self, mode, ID, formatChamp=True):
        self.appels.append((mode, ID))
        return dict(self.valeurs.get((mode, ID), {}))


@unittest.skipIf(OL is None, "wxPython requis")
class ChampsSelectionTests(unittest.TestCase):
    def test_valeurs_differentes_par_destinataire(self):
        donnees = {"familles": {"liste_ID": [3, 4], "liste_adresses": ["paul@example.test", "marc@example.test"]},
                   "individus": {"liste_ID": [120], "liste_adresses": ["yann@example.test"]}}
        r = OL.ChampsFusionSelection(donnees, informations=_Infos())
        self.assertEqual(r["paul@example.test"]["{COTISATIONS_MANQUANTES}"], u"Adhésion annuelle de Zoé")
        self.assertEqual(r["marc@example.test"]["{COTISATIONS_MANQUANTES}"], u"")
        self.assertEqual(r["yann@example.test"], {"{INDIVIDU_PRENOM}": u"Yann"})

    def test_adresse_partagee_premiere_famille(self):
        infos = _Infos()
        donnees = {"familles": {"liste_ID": [3], "liste_adresses": ["x@example.test"]},
                   "individus": {"liste_ID": [120], "liste_adresses": ["x@example.test"]}}
        r = OL.ChampsFusionSelection(donnees, informations=infos)
        self.assertIn("{FAMILLE_NOM}", r["x@example.test"])

    def test_saisie_manuelle_sans_champs(self):
        self.assertEqual(OL.ChampsFusionSelection({"saisie_manuelle": {"liste_adresses": ["a@example.test"]}},
                                                  informations=_Infos()), {})

    def test_editeur_branche(self):
        source = (RACINE / "noethys" / "Ol" / "OL_Destinataires_emails.py").read_text(encoding="utf-8")
        i = source.index("def Modifier(")
        self.assertIn("ChampsFusionSelection(self.memoire_donnees)", source[i:i + 1500])
        self.assertNotIn('"champs":{} }', source[i:i + 1500])


@unittest.skipIf(OL is None, "wxPython requis")
class ValeurFusionTests(unittest.TestCase):
    def test_conversions(self):
        V = DLG_Mailer._ValeurFusion
        self.assertEqual(V(None), u"")
        self.assertEqual(V(12), u"12")
        self.assertEqual(V(1.5), u"1.5")
        self.assertEqual(V(datetime.date(2026, 12, 16)), u"16/12/2026")
        self.assertEqual(V(u"Zoé"), u"Zoé")

    def test_verification_et_envoi_meme_conversion(self):
        source = (RACINE / "noethys" / "Dlg" / "DLG_Mailer.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("texte.replace(motcle, _ValeurFusion(valeur))"), 2)

    def test_champs_sans_valeur_definis_pour_toutes_les_familles(self):
        source = (RACINE / "noethys" / "Utils" / "UTILS_Infos_individus.py").read_text(encoding="utf-8")
        self.assertIn('dictFamille.setdefault("COTISATIONS_MANQUANTES", u"")', source)
        self.assertIn('dictFamille.setdefault("PIECES_MANQUANTES", u"")', source)


if __name__ == "__main__":
    unittest.main()
