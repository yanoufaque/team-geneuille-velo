#!/usr/bin/env python3
"""Met à jour le nombre d'adhésions de index.html depuis l'API HelloAsso.

Sans PUBLIER=true, le script affiche ce qu'il ferait sans rien modifier.
Les journaux GitHub Actions sont publics : ne jamais y écrire de montant,
de jeton ou de donnée personnelle.
"""
import collections
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

API = "https://api.helloasso.com"
ORG = "team-geneuille-velo-25"
# À changer à chaque nouvelle saison, avec les textes et le lien d'inscription de index.html.
FORM = "adhesion-tgv-2027-1"
SAISON = "2027"

PAGE = "index.html"
NOMBRE_RE = re.compile(r'(<strong id="nb-adherents">)\d+(</strong>)')
NOTE_RE = re.compile(r'(<p class="note" id="note-chiffres">)[^<]*(</p>)')


def appeler(url, etape, data=None, token=None):
    # L'agent par défaut « Python-urllib » est souvent bloqué par les pare-feu.
    headers = {"User-Agent": "team-geneuille-velo-site/1.0", "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if data:
        data = urllib.parse.urlencode(data).encode("utf-8")
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, data=data, headers=headers), timeout=30
        ) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        corps = e.read().decode("utf-8", "replace")
        try:
            detail = "code : {}".format(json.loads(corps).get("error", "non précisé"))
        except (ValueError, AttributeError):
            detail = "réponse non JSON, probablement un pare-feu"
        sys.exit("HelloAsso a refusé l'étape « {} » : HTTP {} ({}, serveur : {})".format(
            etape, e.code, detail, e.headers.get("Server", "inconnu")))


def lire_total():
    token = appeler(API + "/oauth2/token", "connexion", data={
        "client_id": os.environ["HELLOASSO_CLIENT_ID"].strip(),
        "client_secret": os.environ["HELLOASSO_CLIENT_SECRET"].strip(),
        "grant_type": "client_credentials",
    })["access_token"]
    print("Connexion à HelloAsso réussie.")
    stats = appeler("{}/v5/organizations/{}/forms/Membership/{}/stats".format(API, ORG, FORM),
                    "statistiques du formulaire", token=token)
    if "totalParticipant" not in stats:
        sys.exit("totalParticipant absent, champs reçus : " + ", ".join(sorted(stats)))
    print("Par tarif :", dict(lire_par_tarif(token)))
    return int(stats["totalParticipant"])


def lire_par_tarif(token):
    """Nombre d'adhésions valides par tarif (aucun nom d'adhérent n'est conservé)."""
    tarifs = collections.Counter()
    page = 1
    while True:
        rep = appeler("{}/v5/organizations/{}/forms/Membership/{}/items?{}".format(
            API, ORG, FORM, urllib.parse.urlencode({"pageIndex": page, "pageSize": 100})),
            "liste des adhésions", token=token)
        for item in rep["data"]:
            if item.get("type") == "Membership" and item.get("state") in ("Processed", "Registered"):
                tarifs[item.get("name", "?")] += 1
        if page >= rep["pagination"]["totalPages"] or not rep["data"]:
            return tarifs
        page += 1


def mettre_a_jour(html, total, date):
    note = ("Chiffres présentés à l’assemblée générale 2026. "
            "Adhésions {} : compteur HelloAsso, mis à jour le {}."
            ).format(SAISON, date.strftime("%d/%m/%Y"))
    html, n = NOMBRE_RE.subn(r"\g<1>{}\g<2>".format(total), html)
    html, m = NOTE_RE.subn(r"\g<1>{}\g<2>".format(note), html)
    if (n, m) != (1, 1):
        sys.exit("Repères nb-adherents / note-chiffres introuvables dans " + PAGE)
    return html


def main():
    total = lire_total()
    print("Adhésions {} : {}".format(SAISON, total))
    if total == 0:
        sys.exit("Aucune adhésion comptée : page laissée telle quelle.")
    with open(PAGE, encoding="utf-8", newline="") as f:
        html = f.read()
    html = mettre_a_jour(html, total, datetime.datetime.now(ZoneInfo("Europe/Paris")).date())
    if os.environ.get("PUBLIER") != "true":
        print("Essai : la page serait mise à jour, rien n'est modifié.")
        return
    with open(PAGE, "w", encoding="utf-8", newline="") as f:
        f.write(html)
    print("Page mise à jour.")


if __name__ == "__main__":
    main()
