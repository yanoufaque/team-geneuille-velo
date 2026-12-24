#!/usr/bin/env python3
"""Met à jour les nombres d'adhésions et de licenciés de index.html depuis l'API HelloAsso.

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
# Noms exacts des tarifs du formulaire HelloAsso.
TARIFS_LICENCIES = {
    "Adhésion licencié",  # premières inscriptions, avant les tarifs par licence
    "Licence FFC Loisir",
    "Licence FFC Épreuve de masse",
    "Licence FFC Access",
    "Licence FFC Open",
    "Licence FFC Jeune (U7 à U17)",
    "Licence FSGT Adulte",
    "Licence FSGT Jeune (13 à 17 ans)",
    "Licence FSGT Enfant (0 à 12 ans)",
}
TARIFS = TARIFS_LICENCIES | {"Non licencié"}

PAGE = "index.html"
NOMBRE_RE = re.compile(r'(<strong id="nb-adherents">)\d+(</strong>)')
LICENCIES_RE = re.compile(r'(<strong id="nb-licencies">)\d+(</strong>)')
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


def se_connecter():
    token = appeler(API + "/oauth2/token", "connexion", data={
        "client_id": os.environ["HELLOASSO_CLIENT_ID"].strip(),
        "client_secret": os.environ["HELLOASSO_CLIENT_SECRET"].strip(),
        "grant_type": "client_credentials",
    })["access_token"]
    print("Connexion à HelloAsso réussie.")
    return token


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


def mettre_a_jour(html, total, licencies, date):
    note = ("Adhésions et licenciés {} : compteur HelloAsso, mis à jour le {}."
            ).format(SAISON, date.strftime("%d/%m/%Y"))
    html, n = NOMBRE_RE.subn(r"\g<1>{}\g<2>".format(total), html)
    html, k = LICENCIES_RE.subn(r"\g<1>{}\g<2>".format(licencies), html)
    html, m = NOTE_RE.subn(r"\g<1>{}\g<2>".format(note), html)
    if (n, k, m) != (1, 1, 1):
        sys.exit("Repères nb-adherents / nb-licencies / note-chiffres introuvables dans " + PAGE)
    return html


def main():
    tarifs = lire_par_tarif(se_connecter())
    inconnus = set(tarifs) - TARIFS
    if inconnus:
        sys.exit("Tarifs inconnus, à ajouter au script : " + ", ".join(sorted(inconnus)))
    total = sum(tarifs.values())
    licencies = sum(tarifs[t] for t in TARIFS_LICENCIES)
    print("Adhésions {} : {}, dont licenciés : {}".format(SAISON, total, licencies))
    if total == 0:
        sys.exit("Aucune adhésion comptée : page laissée telle quelle.")
    with open(PAGE, encoding="utf-8", newline="") as f:
        html = f.read()
    html = mettre_a_jour(html, total, licencies, datetime.datetime.now(ZoneInfo("Europe/Paris")).date())
    if os.environ.get("PUBLIER") != "true":
        print("Essai : la page serait mise à jour, rien n'est modifié.")
        return
    with open(PAGE, "w", encoding="utf-8", newline="") as f:
        f.write(html)
    print("Page mise à jour.")


if __name__ == "__main__":
    main()
