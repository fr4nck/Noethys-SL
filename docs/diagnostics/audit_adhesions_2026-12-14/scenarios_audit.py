# -*- coding: utf-8 -*-
"""Audit 14/12/2026 - scenarios reproductibles adhesions / facturation.

Base SQLite FICTIVE temporaire (tests/_fixtures_noethys_db + garde reseau).
Appelle le code REEL de wx 4eaaf4c8 : UTILS_Adhesions_echeances (controle de
facturation), DLG_Factures_generation.PreparerCotisationsPourApercu /
VerifierCotisationsAvantEmission (compiles depuis la source, wx simule),
UTILS_Facturation.GetDonnees, UTILS_Factures_lot.EnregistrerLot,
UTILS_Portail_situation._adhesion (synthese Connecthys) et
UTILS_Cotisations_manquantes.GetListeCotisationsManquantes (natif).

Usage (depuis la racine du depot) :
    set PYTHONPATH=<racine>;<racine>\\tests
    py -3.10 docs/diagnostics/audit_adhesions_2026-12-14/scenarios_audit.py
Aucune modification du code source, aucune base reelle.
"""
import ast
import datetime
import os
import sys
import types
from pathlib import Path
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[3]
for p in (RACINE / "noethys", RACINE / "tests", RACINE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_noethys_sl_adhesions import Env, D  # noqa: E402  (fixture SQLite fictive)
from Data import DATA_Tables as Tables  # noqa: E402
from Utils import UTILS_Adhesions as A  # noqa: E402
from Utils import UTILS_Adhesions_echeances as E  # noqa: E402
from Utils import UTILS_Portail_situation as PS  # noqa: E402
from Utils import UTILS_Cotisations_manquantes as CM  # noqa: E402
import GestionDB  # noqa: E402

RESULTATS = []


def note(scenario, constat, valeur):
    RESULTATS.append((scenario, constat, valeur))
    print("[%s] %s -> %s" % (scenario, constat, valeur))


# ---------------------------------------------------------------- environnement
class Base(Env):
    """Env historique + toutes les tables + aides facturation."""

    def __init__(self, **kw):
        super().__init__(**kw)
        for nom in Tables.DB_DATA:
            if not self.base.db.IsTableExists(nom):
                self.base.db.CreationTable(nom, dicoDB=Tables.DB_DATA)
        self.base.db.Commit()
        # activites : dates de validite (le natif exige activites.date_fin >= ref)
        self.base.db.ExecuterReq("UPDATE activites SET date_debut='2000-01-01', date_fin='2999-01-01';")
        self.base.db.Commit()
        self.base.inserer("organisateur", ["IDorganisateur", "nom", "rue", "cp", "ville"],
                          [(1, "Organisateur fictif", "1 rue fictive", "00000", "FICTIF")])
        self.base.inserer("familles", ["IDfamille"], []) if False else None

    def inscrire(self, individu, famille, activite=1, payeur=11):
        self._seq += 1
        self.base.inserer("inscriptions",
                          ["IDinscription", "IDindividu", "IDfamille", "IDactivite", "IDgroupe",
                           "IDcategorie_tarif", "IDcompte_payeur", "date_inscription", "parti", "statut"],
                          [(self._seq, individu, famille, activite, 1, 1, payeur, "2026-09-01", 0, "ok")])
        return self._seq

    def jour(self, individu, date, activite=1, etat="reservation", payeur=11, montant=10.0, famille=1):
        """Consommation + prestation de consommation liee (comme la grille)."""
        self._seq += 1
        idp = self._seq
        self.base.inserer("prestations",
                          ["IDprestation", "IDcompte_payeur", "date", "categorie", "label", "montant",
                           "montant_initial", "IDindividu", "IDactivite", "IDfamille", "IDfacture"],
                          [(idp, payeur, str(date), "consommation", "Journee", montant, montant,
                            individu, activite, famille, None)])
        self._seq += 1
        self.base.inserer("consommations",
                          ["IDconso", "IDindividu", "IDactivite", "date", "IDunite", "etat",
                           "IDcompte_payeur", "IDprestation"],
                          [(self._seq, individu, activite, str(date), 1, etat, payeur, idp)])
        return idp

    def cotisation(self, individu=None, famille=None, debut=None, fin=None, type_=1, unite=11,
                   montant=None, facturee=None, reglee=0.0, payeur=11):
        """Cotisation manuelle (comme DLG_Saisie_cotisation), prestation optionnelle."""
        idp = None
        if montant is not None:
            self._seq += 1
            idp = self._seq
            self.base.inserer("prestations",
                              ["IDprestation", "IDcompte_payeur", "date", "categorie", "label", "montant",
                               "montant_initial", "IDindividu", "IDfamille", "IDfacture"],
                              [(idp, payeur, str(debut), "cotisation", "Adhesion", montant, montant,
                                individu, 1, facturee)])
            if reglee:
                self._seq += 1
                self.base.inserer("reglements", ["IDreglement", "IDcompte_payeur", "date", "montant"],
                                  [(self._seq, payeur, str(debut), reglee)])
                self.base.inserer("ventilation", ["IDcompte_payeur", "IDreglement", "IDprestation", "montant"],
                                  [(payeur, self._seq, idp, reglee)])
        self._seq += 1
        self.base.inserer("cotisations",
                          ["IDcotisation", "IDindividu", "IDfamille", "IDtype_cotisation", "IDunite_cotisation",
                           "date_saisie", "date_debut", "date_fin", "IDprestation", "observations"],
                          [(self._seq, individu, famille, type_, unite, str(debut), str(debut), str(fin), idp,
                            "manuelle")])
        return self._seq

    def facturer(self, IDprestations, IDfacture):
        """Simule une facture deja emise (IDfacture renseigne)."""
        self.base.db.ExecuterReq("UPDATE prestations SET IDfacture=%d WHERE IDprestation IN (%s);"
                                 % (IDfacture, ",".join(str(i) for i in IDprestations)))
        self.base.db.Commit()


# ---------------------------------------------------------------- les 3 moteurs
def moteur_facturation(debut, fin, ref, activites=(1, 2), payeur=None):
    limite = min(ref, fin)
    r = E._proposer(debut, fin, ref, limite, list(activites), payeur)
    out = {}
    for p in r["propositions"]:
        out[p["IDindividu"]] = "PROPOSITION(%s)" % p["date_debut"]
    for a in r["a_verifier"]:
        out.setdefault(a["IDindividu"], "A_VERIFIER:%s" % a["motif"])
    return out, r


def moteur_connecthys(famille, individu, jour):
    db = GestionDB.DB()
    try:
        a = PS._adhesion(db, famille, individu, jour)
        return a["statut"] + (("(%s)" % a.get("motif")) if a.get("motif") else "")
    finally:
        db.Close()


def moteur_natif(jour, activites=None):
    with patch.object(CM, "UTILS_Titulaires", types.SimpleNamespace(GetTitulaires=lambda: {})):
        d = CM.GetListeCotisationsManquantes(dateReference=jour, listeActivites=activites, concernes=True)
    return {fam: v["cotisations"] for fam, v in d.items()}


def comparer(sc, e, ind, fam, jour, debut, fin, activites=(1, 2)):
    f, _ = moteur_facturation(debut, fin, jour, activites)
    note(sc, "Facturation (lot %s..%s lance le %s)" % (debut, fin, jour), f.get(ind, "SILENCE"))
    note(sc, "Connecthys au %s" % jour, moteur_connecthys(fam, ind, jour))
    nat = moteur_natif(jour)
    note(sc, "Natif cotisations manquantes au %s" % jour, nat.get(fam, "aucune alerte"))


# ---------------------------------------------------------------- parcours complet
NOETHYS = RACINE / "noethys"


def _methode(path, nom, classe):
    racine = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    objet = next(x for x in racine.body if isinstance(x, ast.ClassDef) and x.name == classe)
    noeud = next(x for x in objet.body if isinstance(x, ast.FunctionDef) and x.name == nom)
    return compile(ast.fix_missing_locations(ast.Module(body=[noeud], type_ignores=[])), str(path), "exec")


def parcours_complet(env, sc, debut, fin, jour, reponse_avertissement=True, decocher_tout=False,
                     types_prestations=("consommation", "cotisation"), activites=(1,), IDlot=1, date_anterieure=None):
    """PreparerCotisationsPourApercu -> GetDonnees -> VerifierCotisationsAvantEmission -> EnregistrerLot.
    `jour` remplace datetime.date.today() dans les modules concernes."""
    journal = {"messages": [], "choix": []}

    class Jour(datetime.date):
        @classmethod
        def today(cls):
            return jour
    faux_datetime = types.SimpleNamespace(date=Jour, datetime=datetime.datetime, timedelta=datetime.timedelta)

    class Choix:
        def __init__(self, parent, texte, titre, labels):
            journal["choix"] = list(labels)

        def SetSelections(self, v):
            pass

        def ShowModal(self):
            return 100

        def GetSelections(self):
            return [] if decocher_tout else list(range(len(journal["choix"])))

        def Destroy(self):
            pass

    def boite(message, titre, style, parent):
        journal["messages"].append(titre)
        return 1 if reponse_avertissement else 2

    wx = types.SimpleNamespace(YES=1, NO=2, YES_NO=4, NO_DEFAULT=8, ICON_WARNING=16, OK=32,
                               ICON_ERROR=64, ID_OK=100, MultiChoiceDialog=Choix, MessageBox=boite)
    g = {"wx": wx, "_": lambda s: s, "datetime": faux_datetime}
    for nom in ("PreparerCotisationsPourApercu", "VerifierCotisationsAvantEmission"):
        exec(_methode(NOETHYS / "Dlg" / "DLG_Factures_generation.py", nom, "Dialog"), g)
    ctx = types.SimpleNamespace(dictParametres={
        "prestations": list(types_prestations), "date_debut": debut, "date_fin": fin,
        "date_anterieure": date_anterieure, "listeActivites": list(activites), "IDcompte_payeur": None})

    with patch.object(E, "datetime", faux_datetime), patch.object(E.A, "datetime", faux_datetime), \
            patch("Utils.UTILS_Identification.GetIDutilisateur", lambda: 1, create=True):
        ok = g["PreparerCotisationsPourApercu"](ctx)
        note(sc, "Etape 1 PreparerCotisationsPourApercu (boites : %s ; choix proposes : %d)"
             % (journal["messages"] or "aucune", len(journal["choix"])), ok)
        if not ok:
            return None
        from Utils import UTILS_Facturation as UF
        with patch.object(UF, "datetime", faux_datetime):
            comptes = UF.Facturation().GetDonnees(
                liste_activites=list(activites), date_debut=debut, date_fin=fin,
                date_edition=jour, date_echeance=jour, prestations=list(types_prestations),
                date_anterieure=date_anterieure)
        payeurs = sorted(comptes)
        ok2 = g["VerifierCotisationsAvantEmission"](ctx, payeurs)
        note(sc, "Etape 2 VerifierCotisationsAvantEmission", ok2)
        if not ok2:
            return None
    from Utils import UTILS_Factures_lot as FL
    lot = []
    for cp in payeurs:
        c = comptes[cp]
        lot.append({"IDcompte_payeur": cp, "prestations": [idp for _i, idp in c["listePrestations"]],
                    "champs": [("IDprefixe", None), ("numero", 0), ("IDcompte_payeur", cp),
                               ("date_edition", str(jour)), ("date_debut", str(debut)), ("date_fin", str(fin)),
                               ("total", float(c["total"])), ("IDlot", IDlot),
                               ("prestations", ";".join(types_prestations))]})
    db = GestionDB.DB()
    try:
        FL.EnregistrerLot(db, lot)
    finally:
        db.Close()
    cat = env.lire("SELECT categorie, COUNT(*), SUM(montant) FROM prestations WHERE IDfacture IN "
                   "(SELECT IDfacture FROM factures WHERE IDlot=%d) GROUP BY categorie" % IDlot)
    note(sc, "Etape 3 EnregistrerLot : factures emises / prestations facturees par categorie",
         (env.compte("factures", "IDlot=%d" % IDlot), cat))
    return comptes


# ---------------------------------------------------------------- scenarios
def S_C1_A():
    """C1 + A : ALSH depuis octobre sans adhesion ; facture ou deplacement de periode ?"""
    with Base() as e:
        e.inscrire(100, 1)
        oct_ = [e.jour(100, D(2026, 10, j)) for j in (7, 14, 21)]
        nov = [e.jour(100, D(2026, 11, j)) for j in (4, 18)]
        # (0) Lot octobre lance le 05/11, avant toute facture
        comparer("C1.0", e, 100, 1, D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31))
        # (a) Meme periode, apres emission de la facture d'octobre
        e.facturer(oct_, 9001)
        f, _ = moteur_facturation(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
        note("A.a", "Meme periode (octobre) relancee APRES facture emise", f.get(100, "SILENCE"))
        # (b) Periode deplacee a novembre, SANS facture d'octobre -> base distincte
    with Base() as e2:
        e2.inscrire(100, 1)
        for j in (7, 14, 21):
            e2.jour(100, D(2026, 10, j))
        for j in (4, 18):
            e2.jour(100, D(2026, 11, j))
        f, _ = moteur_facturation(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1))
        note("A.b", "Periode deplacee (novembre), octobre JAMAIS facture", f.get(100, "SILENCE"))
        f, _ = moteur_facturation(D(2026, 10, 1), D(2026, 11, 30), D(2026, 12, 1))
        note("A.b'", "Periode elargie oct+nov (date_anterieure), sans facture", f.get(100, "SILENCE"))
    with Base() as e3:
        e3.inscrire(100, 1)
        o = [e3.jour(100, D(2026, 10, j)) for j in (7, 14, 21)]
        for j in (4, 18):
            e3.jour(100, D(2026, 11, j))
        e3.facturer(o, 9001)
        f, _ = moteur_facturation(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1))
        note("A.c", "Periode deplacee (novembre) ET octobre facture", f.get(100, "SILENCE"))
        comparer("C1.nov", e3, 100, 1, D(2026, 12, 1), D(2026, 11, 1), D(2026, 11, 30))


def S_C2():
    """C2 : adhesion multisport sous un autre type / de type famille / 'incluse' dans le tarif."""
    with Base() as e:
        e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                       [(2, "Licence multisport (adhesion incluse)", "individu", 0, 0),
                        (3, "Adhesion familiale", "famille", 1, 0)])
        e.base.inserer("unites_cotisations", ["IDunite_cotisation", "IDtype_cotisation", "nom", "montant",
                                              "date_debut", "date_fin", "defaut"],
                       [(21, 2, "Saison", 0.0, "2026-09-01", "2027-08-31", 1),
                        (31, 3, "Saison", 15.0, "2026-09-01", "2027-08-31", 1)])
        e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(2, 2)])
        e.inscrire(100, 1, activite=1); e.inscrire(100, 1, activite=2)
        e.cotisation(individu=100, debut=D(2026, 9, 1), fin=D(2027, 8, 31), type_=2, unite=21)
        for j in (7, 14):
            e.jour(100, D(2026, 10, j), activite=1)
            e.jour(100, D(2026, 10, j + 1), activite=2)
        comparer("C2.autre_type", e, 100, 1, D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31))
    with Base() as e:
        e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                       [(3, "Adhesion familiale", "famille", 1, 0)])
        e.base.inserer("unites_cotisations", ["IDunite_cotisation", "IDtype_cotisation", "nom", "montant",
                                              "date_debut", "date_fin", "defaut"],
                       [(31, 3, "Saison", 15.0, "2026-09-01", "2027-08-31", 1)])
        e.inscrire(100, 1)
        e.cotisation(famille=1, debut=D(2026, 9, 1), fin=D(2027, 8, 31), type_=3, unite=31)
        for j in (7, 14):
            e.jour(100, D(2026, 10, j))
        comparer("C2.famille", e, 100, 1, D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31))


def S_C3():
    """C3 : adhesion saison 2025-2026 expirant le 31/08/2026, frequentation continue."""
    with Base() as e:
        e.inscrire(100, 1)
        e.cotisation(individu=100, debut=D(2025, 9, 1), fin=D(2026, 8, 31), unite=12, montant=7.5, facturee=1)
        for d in (D(2026, 7, 8), D(2026, 8, 20), D(2026, 9, 9), D(2026, 10, 7)):
            e.jour(100, d)
        comparer("C3.sept", e, 100, 1, D(2026, 10, 1), D(2026, 9, 1), D(2026, 9, 30))
        comparer("C3.oct", e, 100, 1, D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31))


def S_C4():
    """C4 : adhesion enregistree, facturee, NON reglee."""
    with Base() as e:
        e.inscrire(100, 1)
        e.cotisation(individu=100, debut=D(2026, 9, 1), fin=D(2027, 8, 31), unite=12, montant=7.5,
                     facturee=1, reglee=0.0)
        e.jour(100, D(2026, 10, 7))
        comparer("C4", e, 100, 1, D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31))
        s = e.lire("SELECT p.montant - IFNULL((SELECT SUM(v.montant) FROM ventilation v WHERE "
                   "v.IDprestation=p.IDprestation),0) FROM prestations p WHERE categorie='cotisation'")
        note("C4", "Reste du sur la cotisation (seul signal : solde/impayes)", s)


def S_C5():
    """C5 : plusieurs activites, dont une non liee dans cotisations_activites (3)."""
    with Base() as e:
        e.inscrire(100, 1, activite=3)
        for j in (7, 14):
            e.jour(100, D(2026, 10, j), activite=3)
        comparer("C5.non_liee", e, 100, 1, D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31), activites=(3,))
        f, _ = moteur_facturation(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5), activites=(1, 2, 3))
        note("C5.non_liee", "Facturation multi-activites (1,2,3)", f.get(100, "SILENCE"))
        e.jour(100, D(2026, 10, 21), activite=1)
        f, _ = moteur_facturation(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5), activites=(3,))
        note("C5.lot_separe", "Lot ne cochant QUE l'activite 3 (alors que 1 est frequentee)", f.get(100, "SILENCE"))


def S_C6():
    """C6 : adhesion saisie APRES les premieres factures."""
    with Base() as e:
        e.inscrire(100, 1)
        o = [e.jour(100, D(2026, 10, j)) for j in (7, 14)]
        e.facturer(o, 9001)
        e.cotisation(individu=100, debut=D(2026, 11, 20), fin=D(2027, 11, 19), unite=11, montant=7.5)
        e.jour(100, D(2026, 11, 25))
        comparer("C6", e, 100, 1, D(2026, 12, 1), D(2026, 11, 1), D(2026, 11, 30))
        f, _ = moteur_facturation(D(2026, 10, 1), D(2026, 11, 30), D(2026, 12, 1))
        note("C6", "Octobre (facture, non couvert) vu par un lot oct..nov ?", f.get(100, "SILENCE"))


def S_C7_E():
    """C7 + E : absence persistante sur 3 cycles et passage 31/12/2026 -> 01/01/2027."""
    with Base() as e:
        e.inscrire(100, 1)
        cycles = [(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5)),
                  (D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1)),
                  (D(2026, 12, 1), D(2026, 12, 31), D(2026, 12, 31)),
                  (D(2026, 12, 1), D(2026, 12, 31), D(2027, 1, 5)),
                  (D(2027, 1, 1), D(2027, 1, 31), D(2027, 2, 3))]
        ids = {}
        for m, jj in ((10, (7, 14)), (11, (4, 18)), (12, (2, 16)), (1, (6, 13))):
            an = 2027 if m == 1 else 2026
            ids[m] = [e.jour(100, D(an, m, j)) for j in jj]
        for i, (deb, fin, jour) in enumerate(cycles):
            f, _ = moteur_facturation(deb, fin, jour)
            note("C7/E", "cycle %d : lot %s..%s lance le %s" % (i + 1, deb, fin, jour), f.get(100, "SILENCE"))
            if i < 2:
                e.facturer(ids[[10, 11][i]], 9001 + i)
        # Cotisation 2026 creee mais non facturee : est-elle reprise apres le 01/01 ?
        e.cotisation(individu=100, debut=D(2026, 12, 10), fin=D(2027, 12, 9), unite=11, montant=7.5)
        from Utils import UTILS_Facturation as UF
        note("E", "Annee retenue pour les cotisations : lot decembre lance le 31/12/2026",
             UF._AnneeCotisationsFacturation(D(2026, 12, 31), D(2026, 12, 31)))
        note("E", "Annee retenue : lot janvier 2027 lance le 03/02/2027 (cotisation datee 2026)",
             UF._AnneeCotisationsFacturation(D(2027, 1, 31), D(2027, 2, 3)))
        note("E", "Condition SQL janvier 2027 (la prestation cotisation 10/12/2026 est exclue)",
             UF._ConditionCotisationsAnnee(2027))


def S_F():
    """F : etats de consommation."""
    for etat in ("present", "reservation", "absentj", "absenti", "attente", "refus"):
        with Base() as e:
            e.inscrire(100, 1)
            e.jour(100, D(2026, 10, 7), etat=etat)
            f, _ = moteur_facturation(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
            note("F", "etat '%s' (prestation facturable presente)" % etat, f.get(100, "SILENCE"))
    with Base() as e:
        e.inscrire(100, 1)
        e.jour(100, D(2027, 1, 6))
        f, _ = moteur_facturation(D(2026, 12, 1), D(2027, 1, 31), D(2026, 12, 14))
        note("F", "reservation FUTURE (06/01/2027) dans un lot lance le 14/12/2026", f.get(100, "SILENCE"))
    with Base() as e:
        e.inscrire(100, 1)
        idp = e.jour(100, D(2026, 10, 7))
        e.base.db.ExecuterReq("DELETE FROM consommations WHERE IDprestation=%d" % idp)
        e.base.db.Commit()
        f, _ = moteur_facturation(D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5))
        note("F", "prestation 'consommation' sans conso (forfait/conso supprimee)", f.get(100, "SILENCE"))


def S_B_H():
    """B : parcours complet ; H : regularisation ulterieure sans toucher aux factures."""
    with Base() as e:
        e.inscrire(100, 1)
        for j in (7, 14):
            e.jour(100, D(2026, 10, j))
        parcours_complet(e, "B.oct.decoche", D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5),
                         decocher_tout=True, IDlot=1)
        note("B.oct.decoche", "Adhesions creees", e.compte("cotisations"))
        for j in (4, 18):
            e.jour(100, D(2026, 11, j))
        parcours_complet(e, "B.nov", D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1), IDlot=2)
        note("B.nov", "Adhesions creees", e.compte("cotisations"))
        # H : saisie manuelle a posteriori (comme DLG_Saisie_cotisation), prestation datee du jour
        e.cotisation(individu=100, debut=D(2026, 10, 7), fin=D(2027, 10, 6), unite=11, montant=7.5)
        e.base.db.ExecuterReq("UPDATE prestations SET date='2026-12-05' WHERE categorie='cotisation'")
        e.base.db.Commit()
        avant = e.lire("SELECT IDfacture, total FROM factures ORDER BY IDfacture")
        for j in (2, 9):
            e.jour(100, D(2026, 12, j))
        parcours_complet(e, "H.dec", D(2026, 12, 1), D(2026, 12, 31), D(2026, 12, 14), IDlot=3)
        note("H", "Factures anterieures inchangees", avant == e.lire(
            "SELECT IDfacture, total FROM factures WHERE IDlot<3 ORDER BY IDfacture"))
    with Base() as e:
        e.inscrire(100, 1)
        for j in (7, 14):
            e.jour(100, D(2026, 10, j))
        parcours_complet(e, "B.oct.sans_type_cotisation", D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5),
                         types_prestations=("consommation",), IDlot=1)
    with Base() as e:
        e.inscrire(100, 1)
        for j in (7, 14):
            e.jour(100, D(2026, 10, j))
        parcours_complet(e, "B.oct.accepte", D(2026, 10, 1), D(2026, 10, 31), D(2026, 11, 5), IDlot=1)
        note("B.oct.accepte", "Adhesion creee (unite a duree, dates)", e.lire(
            "SELECT IDunite_cotisation, date_debut, date_fin, observations FROM cotisations"))


def S_H2():
    """H2 : regularisation a cheval sur le 31/12 (cotisation 2026 non facturee avant le 01/01)."""
    with Base() as e:
        e.inscrire(100, 1)
        e.jour(100, D(2026, 12, 16))
        e.cotisation(individu=100, debut=D(2026, 12, 16), fin=D(2027, 12, 15), unite=11, montant=7.5)
        e.base.db.ExecuterReq("UPDATE prestations SET date='2026-12-20' WHERE categorie='cotisation'")
        e.base.db.Commit()
        e.jour(100, D(2027, 1, 6))
        parcours_complet(e, "H2.janv_avec_date_anterieure", D(2027, 1, 1), D(2027, 1, 31), D(2027, 2, 3),
                         IDlot=1, date_anterieure=D(2026, 12, 1))
        note("H2", "Prestation cotisation 2026 restee non facturee apres le lot de janvier",
             e.compte("prestations", "categorie='cotisation' AND IDfacture IS NULL"))


if __name__ == "__main__":
    for s in (S_C1_A, S_C2, S_C3, S_C4, S_C5, S_C6, S_C7_E, S_F, S_B_H, S_H2):
        print("\n######", s.__name__, "-", s.__doc__.strip().splitlines()[0])
        try:
            s()
        except Exception as err:  # un scenario en echec ne masque pas les autres
            import traceback
            traceback.print_exc()
            note(s.__name__, "ERREUR HARNAIS", repr(err))
