import csv
import json
import os
import sys
import urllib.error
import urllib.request

FICHIER = "nba_2008-2026.csv"
URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
CLE = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()


def nombre(texte):
    return float(texte) if texte not in ("", None) else None


def convertir(r):
    ecart = nombre(r["spread"])
    if ecart is not None and r["whos_favored"] == "away":
        ecart = -ecart
    return {
        "game_date": r["date"],
        "season": int(r["season"]),
        "home": r["home"],
        "away": r["away"],
        "score_home": int(r["score_home"]),
        "score_away": int(r["score_away"]),
        "playoffs": r["playoffs"] == "True",
        "line_margin": ecart,
        "line_total": nombre(r["total"]),
        "ml_home": nombre(r["moneyline_home"]),
        "ml_away": nombre(r["moneyline_away"]),
    }


def appel(chemin, corps=None, extra=None):
    entetes = {"apikey": CLE, "Content-Type": "application/json"}
    if CLE.startswith("eyJ"):
        entetes["Authorization"] = "Bearer " + CLE
    entetes.update(extra or {})
    donnees = json.dumps(corps).encode() if corps is not None else None
    requete = urllib.request.Request(URL + "/rest/v1/" + chemin, data=donnees, headers=entetes)
    try:
        with urllib.request.urlopen(requete, timeout=60) as reponse:
            return reponse.headers
    except urllib.error.HTTPError as erreur:
        sys.exit("Erreur Supabase %s : %s" % (erreur.code, erreur.read().decode()[:500]))


def main():
    if not URL or not CLE:
        sys.exit("Secrets manquants : SUPABASE_URL ou SUPABASE_SERVICE_ROLE_KEY")
    with open(FICHIER, newline="", encoding="utf-8") as f:
        lignes = [convertir(r) for r in csv.DictReader(f)]
    print("Matchs lus :", len(lignes))
    for i in range(0, len(lignes), 1000):
        appel(
            "nba_matches?on_conflict=game_date,home,away",
            lignes[i:i + 1000],
            {"Prefer": "resolution=merge-duplicates,return=minimal"},
        )
        print("Envoyés :", min(i + 1000, len(lignes)))
    entetes = appel("nba_matches?select=game_date&limit=1", extra={"Prefer": "count=exact"})
    total = entetes.get("Content-Range", "?/?").split("/")[-1]
    print("Dans Supabase :", total)


if __name__ == "__main__":
    main()
