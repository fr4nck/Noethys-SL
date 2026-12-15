# -*- coding: utf-8 -*-
"""Recette CONNECTHYS-MAIL-MULTI-01 sur la copie réelle isolée, LECTURE SEULE
(mode=ro), agrégats uniquement. AUCUN ENVOI : aucun module d'envoi n'est
appelé, seule la règle de destinataires (lecture) est exécutée.

A. Familles ayant des demandes de réservation Connecthys : nombre d'adresses
   retenues (0, 1, 2, 3+), contre l'existant (boîte de choix sans
   présélection dès 2 adresses de titulaires, perso et pro confondues).
B. Adresses écartées par motif (décès, archivage, pro non désignée,
   non-titulaire, invalide, doublon) ; adresses pro désignées ; champs
   contenant plusieurs adresses ; adresses refusées par l'ancien
   ValidationEmail mais valides.
C. Performance du traitement collectif : requêtes et durée pour toutes les
   familles concernées en un appel.
D. Suivis de confirmation existants (catégorie dédiée de `parametres`).
Le détail nominatif (familles sans adresse, adresses invalides) est écrit
HORS dépôt, dans le dossier privé, jamais dans Git.
Usage : py -3.10 -I docs/diagnostics/recette_MAIL_MULTI_copie_reelle.py <copie.sqlite> <dossier_prive>
"""
import collections
import hashlib
import json
import os
import sqlite3
import sys
import time

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(RACINE, "noethys")]
import wx  # noqa: E402,F401  (UTILS_Envoi_email importe wx ; aucune fenêtre)
from Utils import UTILS_Envoi_email as E  # noqa: E402
from Utils import UTILS_Emails_acceptes as S  # noqa: E402


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


class Lecteur(object):
    """ Adaptateur lecture seule compatible AdressesNotificationFamilles. """

    def __init__(self, cn):
        self.cn = cn
        self.requetes = 0
        self.isNetwork = False
        self.echec = 0
        lecteur = self

        class _Curseur(object):
            def execute(self_, req, *args):
                lecteur.requetes += 1
                self_.res = cn.execute(req, *args).fetchall()

            def fetchall(self_):
                return self_.res
        self.cursor = _Curseur()

    def Close(self):
        pass


def main(base, prive):
    avant = empreinte(base)
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    sortie = []
    ecrire = lambda t=u"": sortie.append(t)

    demandes = lire("SELECT IDfamille, etat, horodatage FROM portail_actions WHERE categorie='reservations' AND IDfamille IS NOT NULL")
    familles = sorted(set(int(f) for f, e, h in demandes))
    recentes = sorted(set(int(f) for f, e, h in demandes if (h or "") >= "2026-09-01"))
    ecrire(u"Demandes de réservation : %d (familles : %d ; depuis le 01/09/2026 : %d familles)"
           % (len(demandes), len(familles), len(recentes)))

    # Existant : titulaires, perso + pro bruts, sans validation ni filtre.
    existant = collections.defaultdict(list)
    for fam, mail, pro in lire("""SELECT r.IDfamille, i.mail, i.travail_mail FROM rattachements r
            LEFT JOIN individus i ON i.IDindividu = r.IDindividu WHERE r.IDcategorie=1 AND r.titulaire=1"""):
        for a in (mail, pro):
            if a not in (None, "") and a not in existant[fam]:
                existant[fam].append(a)

    lecteur = Lecteur(cn)
    debut = time.perf_counter()
    res = E.AdressesNotificationFamilles(familles, DB=lecteur)
    duree = time.perf_counter() - debut
    ecrire(u"\nC. Performance : %d familles, %d requêtes, %.3f s (un seul appel)" % (len(familles), lecteur.requetes, duree))

    for titre, perimetre in ((u"toutes les familles concernées", familles), (u"familles actives depuis le 01/09/2026", recentes)):
        ecrire(u"\nA. Nombre d'adresses — %s (%d)" % (titre, len(perimetre)))
        avant_n = collections.Counter(min(len(existant.get(f, [])), 3) for f in perimetre)
        apres_n = collections.Counter(min(len(res[f]["adresses"]), 3) for f in perimetre)
        ecrire(u"   adresses   existant(boîte dès 2)   nouvelle règle")
        for n in range(4):
            ecrire(u"   %-9s  %-22d  %d" % ({3: "3 ou +"}.get(n, str(n)), avant_n.get(n, 0), apres_n.get(n, 0)))
        boite = sum(1 for f in perimetre if len(existant.get(f, [])) >= 2)
        ecrire(u"   boîte de choix sans présélection affichée dans l'existant : %d familles ; nouvelle règle : 0" % boite)
        un_seul = sum(1 for f in perimetre if len(res[f]["adresses"]) >= 2)
        ecrire(u"   familles notifiées à au moins 2 adresses sans manipulation : %d" % un_seul)

    ecrire(u"\nB. Adresses écartées (familles concernées) par motif")
    motifs = collections.Counter(e["motif"] for f in familles for e in res[f]["exclues"])
    for motif, n in motifs.most_common():
        ecrire(u"   %-20s %d  (%s)" % (motif, n, E.MOTIFS_EXCLUSION[motif]))
    multiples = sum(1 for f, in lire("SELECT i.mail FROM individus i") if f and (";" in f or "," in f))
    ecrire(u"   champs « mail » contenant plusieurs adresses (base entière) : %d" % multiples)
    ancien_refus = sum(1 for f in familles for a in res[f]["adresses"] if not E.ValidationEmail(a["adresse"]))
    ecrire(u"   adresses retenues que l'ancien ValidationEmail aurait refusées : %d" % ancien_refus)
    sans = [f for f in recentes if not res[f]["adresses"]]
    ecrire(u"   familles actives sans aucune adresse valide (nominatif hors dépôt) : %d" % len(sans))

    ecrire(u"\nD. Suivis de confirmation existants")
    statuts = collections.Counter()
    for nom, texte in lire("SELECT nom, parametre FROM parametres WHERE categorie='%s'" % S.CATEGORIE):
        try:
            suivi = S._Decoder(texte)
        except S.SuiviIllisible as err:
            suivi = err
        statuts[S.EtatNotification(suivi)["statut"]] += 1
    ecrire(u"   %s" % (dict(statuts) or u"aucun"))

    with open(os.path.join(prive, "MAIL_MULTI_adresses_a_verifier.tsv"), "w", encoding="utf-8") as f:
        f.write(u"IDfamille\tfamille_active\tadresse\tIDindividu\tmotif\n")
        for fam in familles:
            for e in res[fam]["exclues"]:
                if e["motif"] in ("invalide", "pro", "non_titulaire") or not res[fam]["adresses"]:
                    f.write(u"%d\t%s\t%s\t%s\t%s\n" % (fam, fam in recentes, e["adresse"], e["IDindividu"], e["motif"]))
            if not res[fam]["adresses"] and not res[fam]["exclues"]:
                f.write(u"%d\t%s\t\t\taucune adresse\n" % (fam, fam in recentes))
    cn.close()
    apres = empreinte(base)
    ecrire(u"\nEmpreinte de la copie inchangée : %s" % (avant == apres))
    texte = u"\n".join(sortie)
    with open(os.path.join(prive, "recette_MAIL_MULTI_sortie.txt"), "w", encoding="utf-8") as f:
        f.write(texte + u"\n")
    print(texte)
    print(json.dumps({"sha256": apres}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
