# -*- coding: utf-8 -*-
"""Lot L7 : ergonomie de la liste de facturation et compléments issus de L6.

- Indicateur « Adhésion à régulariser » dans la liste de facturation
  existante (OL_Factures_generation_selection), calculé à partir du contrôle
  du moteur commun déjà effectué avant l'aperçu : aucune lecture ni connexion
  supplémentaire, une seule alerte par personne et par compte, catégories
  distinctes (manquante, expirée, à vérifier, intégrité, non facturée, non
  réglée, période facturée à l'avance).
- Listes natives : inscription active sans fréquentation distinguée des
  anomalies liées à des participations.
- Ce qui est vu par les familles (champs de fusion, Connecthys) : jamais
  d'intégrité, de « à vérifier », d'inscription sans fréquentation ni de
  décompte de participations présenté comme une dette.

Base SQLite fictive, wx simulé, garde réseau : aucun envoi de courrier.
"""
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import D
from tests import test_noethys_sl_adhesions_l2 as L2
from tests import test_noethys_sl_adhesions_l6 as L6
from Utils import UTILS_Adhesions_couverture as C
from Utils import UTILS_Adhesions_echeances as E
from Utils import UTILS_Cotisations_manquantes as CM

NOETHYS = Path(__file__).resolve().parents[1] / "noethys"
NOV = (D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1))
COMPTES = {11: {"IDfamille": 1, "listeIDprestations": []}, 12: {"IDfamille": 2, "listeIDprestations": []}}


def controle(e, activites=(1,), periode=NOV):
    """Contrôle du lot tel que DLG_Factures_generation le conserve."""
    debut, fin, jour = periode
    propo = E._proposer(debut, fin, jour, min(jour, fin), list(activites), None)
    _texte, synthese = E.TexteAnomalies(propo)
    return {"statut": "verifie", "synthese": synthese, "financier": propo["financier"],
            "noms": propo["noms"], "refusees": []}


def cotisation_prestation(e, individu=100, date=D(2026, 9, 1), IDfacture=None, payeur=11):
    return e.prestation(individu, date, activite=None, payeur=payeur, categorie="cotisation", IDfacture=IDfacture)


def categories(indicateurs, IDcp=11):
    return [(p["IDindividu"], p["categories"]) for p in indicateurs.get(IDcp, {}).get("personnes", [])]


class IndicateurCategoriesTests(unittest.TestCase):

    def test_adhesion_manquante(self):
        with L2.Env() as e:
            L2.saison(e)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            r = E.IndicateursFacturation(controle(e), COMPTES)
            self.assertEqual(categories(r), [(100, ["manquante"])])
            self.assertTrue(r[11]["grave"])
            self.assertNotIn(12, r)

    def test_adhesion_expiree(self):
        with L2.Env() as e:
            L2.saison(e)
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            r = E.IndicateursFacturation(controle(e), COMPTES)
            self.assertEqual(categories(r), [(100, ["expiree"])])
            self.assertIn(u"expirée", r[11]["texte"])

    def test_adhesion_facturee_non_reglee_puis_reglee(self):
        with L2.Env() as e:
            L2.saison(e)
            idp = cotisation_prestation(e, IDfacture=9000)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13, IDprestation=idp)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            r = E.IndicateursFacturation(controle(e), COMPTES)
            self.assertEqual(categories(r), [(100, ["non_reglee"])])
            self.assertFalse(r[11]["grave"])            # couverte : suivi financier seulement
            e.base.inserer("ventilation", ["IDcompte_payeur", "IDreglement", "IDprestation", "montant"],
                           [(11, 1, idp, 10.0)])
            self.assertEqual(E.IndicateursFacturation(controle(e), COMPTES), {})

    def test_adhesion_non_facturee_sauf_si_facturee_dans_ce_lot(self):
        with L2.Env() as e:
            L2.saison(e)
            idp = cotisation_prestation(e)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13, IDprestation=idp)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            ctl = controle(e)
            self.assertEqual(categories(E.IndicateursFacturation(ctl, COMPTES)), [(100, ["non_facturee"])])
            comptes = {11: {"IDfamille": 1, "listeIDprestations": [idp]}}
            self.assertEqual(E.IndicateursFacturation(ctl, comptes), {})

    def test_anomalie_d_integrite_distincte(self):
        with L2.Env() as e:
            L2.saison(e)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13, IDprestation=987654)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            avant = e.lire("SELECT * FROM cotisations")
            r = E.IndicateursFacturation(controle(e), COMPTES)
            self.assertEqual(categories(r), [(100, ["integrite"])])
            self.assertIn(u"anomalie d'intégrité", r[11]["texte"])
            self.assertEqual(e.lire("SELECT * FROM cotisations"), avant)     # rien n'est réparé

    def test_cotisation_anterieure_non_facturee(self):
        with L2.Env() as e:
            L2.saison(e)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)        # couverte, sans prestation
            idp = cotisation_prestation(e, date=D(2026, 3, 1))              # exercice précédent, jamais facturée
            L2.jour_facture(e, 100, D(2026, 11, 4))
            ctl = controle(e)
            self.assertEqual(categories(E.IndicateursFacturation(ctl, COMPTES)), [(100, ["non_facturee"])])
            # Intégrée à ce lot sur choix explicite : plus à régulariser.
            comptes = {11: {"IDfamille": 1, "listeIDprestations": [idp]}}
            self.assertEqual(E.IndicateursFacturation(ctl, comptes), {})

    def test_controle_indisponible_signale_sur_chaque_ligne(self):
        r = E.IndicateursFacturation({"statut": "indisponible"}, COMPTES)
        self.assertEqual(sorted(r), [11, 12])
        self.assertTrue(all(v["texte"] == u"Contrôle des adhésions indisponible" and v["grave"] for v in r.values()))

    def test_sans_controle_aucun_indicateur(self):
        self.assertEqual(E.IndicateursFacturation(None, COMPTES), {})


class UneAlerteParPersonneTests(unittest.TestCase):

    def test_categories_fusionnees_par_personne(self):
        with L2.Env() as e:
            L2.saison(e)
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)        # expirée
            cotisation_prestation(e, date=D(2026, 3, 1))                    # ancienne cotisation non facturée
            for act in (1, 2):
                L2.jour_facture(e, 100, D(2026, 11, 4), activite=act)
                L2.jour_facture(e, 100, D(2026, 11, 18), activite=act)
            L2.jour_facture(e, 400, D(2026, 11, 4))                          # frère sans adhésion
            r = E.IndicateursFacturation(controle(e, activites=(1, 2)), COMPTES)
            self.assertEqual(categories(r), [(100, ["expiree", "non_facturee"]), (400, ["manquante"])])
            self.assertEqual(r[11]["categories"], ["manquante", "expiree", "non_facturee"])
            noms = [p["nom"] for p in r[11]["personnes"]]
            self.assertEqual(len(noms), len(set(noms)))                      # une entrée par personne
            for nom in noms:
                self.assertEqual(r[11]["texte"].count(nom), 1)


class PerformanceTests(unittest.TestCase):

    def test_indicateur_sans_aucune_lecture(self):
        with L2.Env() as e:
            L2.saison(e)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            ctl = controle(e)

        def interdit(*a, **k):
            raise AssertionError(u"connexion interdite")
        with patch("GestionDB.DB", interdit):
            self.assertEqual(categories(E.IndicateursFacturation(ctl, COMPTES)), [(100, ["manquante"])])

    def test_select_constants_avec_l_etat_financier(self):
        with L2.Env() as e:
            L2.saison(e)
            idp = cotisation_prestation(e, IDfacture=9000)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13, IDprestation=idp)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            n1 = C.ControleLot(D(2026, 11, 1), D(2026, 11, 30), [1], aujourd_hui=D(2026, 12, 1))["nb_select"]
            for k in range(5):
                L2.jour_facture(e, 100, D(2026, 11, 5 + k))
                idp2 = cotisation_prestation(e, individu=400, IDfacture=9000 + k)
            e.adhesion(400, D(2026, 9, 1), D(2027, 8, 31), unite=13, IDprestation=idp2)
            L2.jour_facture(e, 400, D(2026, 11, 4))
            r = C.ControleLot(D(2026, 11, 1), D(2026, 11, 30), [1], aujourd_hui=D(2026, 12, 1))
            self.assertEqual(r["nb_select"], n1)
            self.assertEqual(sorted(f["individus"][0] for f in r["financier"]), [100, 400])


class ParcoursFacturationTests(unittest.TestCase):

    def test_adhesion_creee_dans_le_lot_n_est_plus_a_regulariser(self):
        with L2.Env() as e:
            L2.jour_facture(e, 100, D(2026, 11, 4))
            ok, journal, g, ctx = L2.ParcoursFacturationTests.executer(
                None, ("consommation", "cotisation"), D(2026, 12, 1))
            self.assertTrue(ok)
            self.assertEqual(e.compte("cotisations"), 1)
            ctl = ctx._controle_cotisations
            self.assertEqual([s for s in ctl["synthese"] if s["IDtitulaire"] == 100], [])
            # La prestation créée sera facturée dans ce lot : aucun indicateur.
            idp = e.lire("SELECT IDprestation FROM cotisations")[0][0]
            r = E.IndicateursFacturation(ctl, {11: {"IDfamille": 1, "listeIDprestations": [idp]}})
            self.assertEqual(r, {})
            # Aucune trace « malgré une adhésion à régulariser » pour cette personne.
            with patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
                self.assertEqual(g["TracerDecisionsAdhesions"](ctx, 157, [11]), 0)

    def test_detection_sans_cotisations_alimente_l_indicateur(self):
        with L2.Env() as e:
            L2.saison(e)
            L2.jour_facture(e, 100, D(2026, 11, 4))
            ok, journal, g, ctx = L2.ParcoursFacturationTests.executer(None, ("consommation",), D(2026, 12, 1))
            self.assertTrue(ok)
            r = E.IndicateursFacturation(ctx._controle_cotisations, COMPTES)
            self.assertEqual(categories(r), [(100, ["manquante"])])

    def test_liste_existante_sans_nouveau_menu_ni_parametre(self):
        source = (NOETHYS / "Ol" / "OL_Factures_generation_selection.py").read_text(encoding="utf-8")
        self.assertIn(u'ColumnDefn(_(u"Adhésion à régulariser")', source)
        self.assertIn("IndicateursFacturation(self.controle_adhesions, self.dictComptes)", source)
        self.assertNotIn("GestionDB", source.split("IndicateursFacturation")[0].split("def GetTracks")[1])
        self.assertNotIn("UTILS_Parametres", source)
        dlg = (NOETHYS / "Dlg" / "DLG_Factures_generation_selection.py").read_text(encoding="utf-8")
        self.assertIn('controle_adhesions = getattr(self.parent, "_controle_cotisations", None)', dlg)


class FrequentationTests(unittest.TestCase):

    def test_inscription_sans_frequentation_distinguee(self):
        with L6.Env6() as e:
            e.inscription(100)
            texte = e.liste()[1]["cotisations"]
            self.assertIn(u"inscription active sans fréquentation depuis le", texte)
            e.conso(100, D(2027, 1, 5))                                    # réservation à venir
            self.assertNotIn(u"sans fréquentation", e.liste()[1]["cotisations"])

    def test_participation_non_couverte_n_est_pas_sans_frequentation(self):
        with L6.Env6() as e:
            e.inscription(100)
            e.conso(100, D(2026, 12, 2), etat="present")
            texte = e.liste()[1]["cotisations"]
            self.assertIn(u"participation(s) non couverte(s)", texte)
            self.assertNotIn(u"sans fréquentation", texte)

    def test_ligne_situation_porte_la_frequentation(self):
        with L6.Env6() as e:
            e.inscription(100)
            e.inscription(400)
            e.conso(400, D(2026, 12, 2))
            s = C.SituationAdhesionsInscrits(L6.JOUR)
            freq = {l["IDindividu"]: l["frequentation"] for l in s["lignes"]}
            self.assertEqual(freq, {100: False, 400: True})
            self.assertEqual([C.SansFrequentation(l) for l in s["lignes"]], [True, False])


class VisibleFamillesTests(unittest.TestCase):

    def liste_familles(self, e, **kw):
        with patch.object(CM, "UTILS_Titulaires", types.SimpleNamespace(GetTitulaires=lambda: {})):
            return CM.GetListeCotisationsManquantes(dateReference=L6.JOUR, concernes=True,
                                                    destinataire="familles", **kw)

    def test_expiree_avec_frequentation_libelle_factuel(self):
        with L6.Env6() as e:
            e.inscription(100)
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)
            e.conso(100, D(2026, 12, 2), etat="present")                  # non couverte : interne seulement
            r = self.liste_familles(e)
            self.assertEqual(r[1]["cotisations"], u"Adhesion annuelle de Jean (expirée le 31/08/2026)")
            self.assertEqual(r[1]["integrite"], [])
            interne = e.liste()[1]["cotisations"]
            self.assertIn(u"participation(s) non couverte(s)", interne)

    def test_jamais_d_integrite_ni_sans_frequentation_ni_a_verifier(self):
        with L6.Env6() as e:
            e.inscription(100)                                             # sans fréquentation
            e.adhesion(400, D(2026, 9, 1), D(2027, 8, 31), unite=12, IDprestation=987654)  # intégrité
            e.inscription(400)
            e.conso(400, D(2027, 1, 5))
            self.assertIn(1, e.liste())                                    # interne : signalé
            self.assertTrue(e.liste()[1]["integrite"])
            self.assertEqual(self.liste_familles(e), {})                   # familles : rien

    def test_anomalie_seulement_passee_reste_interne(self):
        with L6.Env6() as e:
            e.inscription(100)
            e.conso(100, D(2026, 12, 2), etat="present")                   # non couverte...
            e.adhesion(100, D(2026, 12, 10), D(2027, 12, 9), unite=12)     # ...puis adhésion saisie
            self.assertIn(u"non couverte", e.liste()[1]["cotisations"])
            self.assertEqual(self.liste_familles(e), {})

    def test_consommateurs_familles_branches(self):
        infos = (NOETHYS / "Utils" / "UTILS_Infos_individus.py").read_text(encoding="utf-8")
        portail = (NOETHYS / "Utils" / "UTILS_Portail_synchro.py").read_text(encoding="utf-8")
        self.assertIn('GetListeCotisationsManquantes(dateReference=self.date_reference, destinataire="familles")', infos)
        self.assertIn('concernes=True, destinataire="familles")', portail)
        self.assertEqual(portail.count("GetListeCotisationsManquantes("), 1)
        self.assertEqual(infos.count("GetListeCotisationsManquantes("), 1)


if __name__ == "__main__":
    unittest.main()
