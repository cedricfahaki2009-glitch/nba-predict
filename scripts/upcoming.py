import datetime as dt
import sys
import time

from collect import CLE, EQUIPES, URL, appel, cotes, lire


def main():
    if not URL or not CLE:
        sys.exit("Secrets manquants")
    maintenant = dt.datetime.now(dt.timezone.utc)
    lignes = {}
    for decalage in (-1, 0, 1, 2):
        jour = maintenant.date() + dt.timedelta(days=decalage)
        fiche = lire("scoreboard?dates=" + jour.strftime("%Y%m%d"))
        if fiche is None:
            sys.exit("ESPN inaccessible")
        for ev in fiche.get("events", []):
            comp = ev["competitions"][0]
            if comp["status"]["type"].get("state") != "pre":
                continue
            camps = {c["homeAway"]: c["team"]["abbreviation"].lower() for c in comp["competitors"]}
            home, away = camps["home"], camps["away"]
            if home not in EQUIPES or away not in EQUIPES:
                continue
            ligne = {
                "game_date": jour.isoformat(),
                "home": home,
                "away": away,
                "tipoff": ev["date"],
                "line_margin": None,
                "line_total": None,
                "ml_home": None,
                "ml_away": None,
                "updated_at": maintenant.isoformat(),
            }
            ligne.update(cotes(ev["id"]) or {})
            lignes[(jour, home, away)] = ligne
            time.sleep(0.3)
    lot = list(lignes.values())
    if lot:
        appel(
            "nba_upcoming?on_conflict=game_date,home,away",
            lot,
            {"Prefer": "resolution=merge-duplicates,return=minimal"},
        )
    print("Matchs à venir :", len(lot))
    print("Avec cotes :", sum(l["line_total"] is not None for l in lot))
    for l in lot[:5]:
        print(l["tipoff"], l["away"], "@", l["home"], "écart", l["line_margin"], "total", l["line_total"])


if __name__ == "__main__":
    main()
