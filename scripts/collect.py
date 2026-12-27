import datetime as dt
import json
import sys
import time
import urllib.request

from load_history import CLE, URL, appel

ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
SAISON = 2027
DEBUT = dt.date(2026, 10, 1)
EQUIPES = set("atl bkn bos cha chi cle dal den det gs hou ind lac lal mem mia mil min no ny okc orl phi phx por sa sac tor utah wsh".split())


def lire(adresse):
    for essai in range(3):
        try:
            requete = urllib.request.Request(adresse, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(requete, timeout=30) as reponse:
                return json.load(reponse)
        except Exception as erreur:
            if essai == 2:
                sys.exit("ESPN inaccessible : %s" % erreur)
            time.sleep(5)


def deja_en_base():
    entetes = appel("nba_matches?select=game_date&season=eq.%d&limit=1" % SAISON, extra={"Prefer": "count=exact"})
    return int(entetes.get("Content-Range", "0/0").split("/")[-1])


def matchs_du_jour(jour):
    finis = []
    for ev in lire(ESPN + "scoreboard?dates=" + jour.strftime("%Y%m%d")).get("events", []):
        genre = ev.get("season", {}).get("type")
        comp = ev["competitions"][0]
        if genre not in (2, 3, 5) or not comp["status"]["type"].get("completed"):
            continue
        cotes = {c["homeAway"]: c for c in comp["competitors"]}
        home = cotes["home"]["team"]["abbreviation"].lower()
        away = cotes["away"]["team"]["abbreviation"].lower()
        if home not in EQUIPES or away not in EQUIPES:
            print("Ignoré :", away, "-", home)
            continue
        finis.append({
            "id": ev["id"],
            "game_date": jour.isoformat(),
            "season": SAISON,
            "home": home,
            "away": away,
            "score_home": int(cotes["home"]["score"]),
            "score_away": int(cotes["away"]["score"]),
            "playoffs": genre == 3,
        })
    return finis


def main():
    if not URL or not CLE:
        sys.exit("Secrets manquants")
    aujourd_hui = dt.datetime.now(dt.timezone.utc).date()
    jour = DEBUT if deja_en_base() == 0 else aujourd_hui - dt.timedelta(days=5)
    matchs = []
    while jour <= aujourd_hui:
        matchs += matchs_du_jour(jour)
        jour += dt.timedelta(days=1)
        time.sleep(0.3)
    print("Matchs terminés trouvés :", len(matchs))
    if not matchs:
        return
    dernier = matchs[-1]["id"]
    for m in matchs:
        del m["id"]
    appel(
        "nba_matches?on_conflict=game_date,home,away",
        matchs,
        {"Prefer": "resolution=merge-duplicates,return=minimal"},
    )
    print("Saison en cours dans Supabase :", deja_en_base())
    for m in matchs[-3:]:
        print(m["game_date"], m["away"], m["score_away"], "-", m["score_home"], m["home"])
    fiche = lire(ESPN + "summary?event=" + dernier)
    print("TEST COTES :", json.dumps((fiche.get("pickcenter") or [])[:1])[:1500])


if __name__ == "__main__":
    main()
