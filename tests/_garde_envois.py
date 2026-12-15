# -*- coding: utf-8 -*-
"""Garde des tests : aucun envoi d'email réel (CONNECTHYS-MAIL-MULTI-01).

Bloque techniquement, pour tout le processus de test :
- SMTP : toute connexion smtplib (SMTP, SMTP_SSL, LMTP) vers un hôte autre
  que la boucle locale (127.0.0.1, localhost, ::1) ou un domaine réservé
  « .invalid », jamais résolu ;
- Mailjet et toute API HTTP : toute requête `requests` (utilisée par
  mailjet_rest et par le suivi Mailjet) vers un hôte non local.

La garde intervient avant toute résolution DNS ou ouverture de socket : la
tentative est refusée (EnvoiReelInterdit) et consignée dans TENTATIVES_ENVOI.
Les doublures (mock) restent utilisables, de même qu'un serveur SMTP local
de test (127.0.0.1). Module sans effet sur les bases de données ni sur le
profil : importé par _garde_reseau, et directement par les modules de test
qui touchent à l'envoi sans utiliser _garde_reseau.
"""
from urllib.parse import urlparse

TENTATIVES_ENVOI = []
HOTES_LOCAUX = ("127.0.0.1", "localhost", "::1")


class EnvoiReelInterdit(RuntimeError):
    pass


def _hote_local(hote):
    """ Boucle locale, ou domaine réservé « .invalid » (RFC 2606) : jamais
    résolu, il ne peut atteindre aucun serveur réel (tests d'erreur DNS). """
    hote = (hote or "").strip().lower().strip("[]").rstrip(".")
    return hote in HOTES_LOCAUX or hote.endswith(".invalid")


def _hote_smtp(host, port):
    hote = host or "localhost"
    if not port and ":" in hote and hote.count(":") == 1:
        hote = hote.split(":")[0]
    return hote


def _installer_smtp():
    import smtplib
    if getattr(smtplib.SMTP.connect, "_garde_tests", False):
        return
    connect_origine = smtplib.SMTP.connect

    def connect(self, host="localhost", port=0, source_address=None):
        hote = _hote_smtp(host, port)
        if not _hote_local(hote):
            TENTATIVES_ENVOI.append(("smtp", hote, port))
            raise EnvoiReelInterdit(u"Tests : envoi SMTP réel interdit (%s)." % hote)
        return connect_origine(self, host, port, source_address)

    connect._garde_tests = True
    smtplib.SMTP.connect = connect


def _installer_http():
    try:
        import requests.adapters
    except ImportError:  # pragma: no cover - requests absent : mailjet_rest aussi
        return
    adaptateur = requests.adapters.HTTPAdapter
    if getattr(adaptateur.send, "_garde_tests", False):
        return
    send_origine = adaptateur.send

    def send(self, request, *args, **kwargs):
        hote = urlparse(getattr(request, "url", "") or "").hostname
        if not _hote_local(hote):
            TENTATIVES_ENVOI.append(("http", hote, None))
            raise EnvoiReelInterdit(u"Tests : requête réseau réelle interdite (%s)." % hote)
        return send_origine(self, request, *args, **kwargs)

    send._garde_tests = True
    adaptateur.send = send


def Installer():
    _installer_smtp()
    _installer_http()


Installer()
