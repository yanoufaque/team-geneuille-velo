#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Met a jour le nombre d'adherents sur index.html depuis l'API HelloAsso."""
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

ORG = os.environ.get("HELLOASSO_ORG", "team-geneuille-velo-25")
FORM = os.environ.get("HELLOASSO_FORM", "adhesion-tgv-2027-1")
CLIENT_ID = os.environ["HELLOASSO_CLIENT_ID"]
CLIENT_SECRET = os.environ["HELLOASSO_CLIENT_SECRET"]
MARKER = "Adhérents et adhérentes"
CAPTION_RE = re.compile(r"Chiffres présentés à l’AG 2026\.?")


def post(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode("utf-8"),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def get_json(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_total():
    token_data = post("https://api.helloasso.com/oauth2/token", {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "client_credentials",
    })
    token = token_data["access_token"]
    url = "https://api.helloasso.com/v5/organizations/{}/forms/Membership/{}/stats".format(ORG, FORM)
    stats = get_json(url, token)
    total = stats.get("totalParticipant")
    if total is None:
        print("Stats inattendues: " + json.dumps(stats)[:2000])
        sys.exit(1)
    return int(total)


def update_html(total):
    with open("index.html", encoding="utf-8") as f:
        html = f.read()
    changed = False

    i = html.find(MARKER)
    if i == -1:
        print("Marqueur non trouve, aucune modification du nombre.")
    else:
        j = i
        while j > 0 and html[j - 1] in "></ \t\n\r\"'":
            j -= 1
        k = j
        while k > 0 and html[k - 1].isdigit():
            k -= 1
        old = html[k:j]
        if old.isdigit():
            if old != str(total):
                html = html[:k] + str(total) + html[j:]
                print("Nombre d'adherents: {} -> {}".format(old, total))
                changed = True
            else:
                print("Nombre d'adherents deja a jour: {}".format(total))
        else:
            print("Nombre actuel non trouve ('{}'), aucune modification.".format(old[:40]))

    caption = ("Nombre d’adhésions enregistrées sur HelloAsso (saison en cours)"
               " · mis à jour le {}".format(datetime.date.today().strftime("%d/%m/%Y")))
    html2, n = CAPTION_RE.subn(caption, html)
    if n:
        html = html2
        print("Mention mise a jour.")
        changed = True

    if changed:
        with open("index.html", "w", encoding="utf-8") as f:
            f.write(html)
    return changed


def commit_and_push():
    subprocess.run(["git", "config", "user.name", "helloasso-bot"], check=True)
    subprocess.run(["git", "config", "user.email", "actions@users.noreply.github.com"], check=True)
    subprocess.run(["git", "add", "index.html"], check=True)
    r = subprocess.run(["git", "commit", "-m", "Mise a jour automatique du nombre d'adherents (HelloAsso)"])
    if r.returncode != 0:
        print("Rien a committer.")
        return
    subprocess.run(["git", "push"], check=True)


def main():
    total = fetch_total()
    print("totalParticipant = {}".format(total))
    if update_html(total):
        commit_and_push()


if __name__ == "__main__":
    main()
