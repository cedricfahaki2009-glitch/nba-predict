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


def telecharger(adresse, entetes):
    for essai in range(3):
        try:
            requete = urllib.request.Request(adresse, headers=entetes)
            with urllib.request.urlopen(requete, timeout=30) as reponse:
                return json.load(reponse)
        except Exception as erreur:
            if essai == 2:
                print("Echec :", adresse, erreur)
                return None
            time.sleep(5)


def lire(chemin):
    return telecharger(ESPN + chemin, {"User-Agent": "Mozilla/5.0"})


def lignes_en_base():
    entetes = {"apikey": CLE}
    if CLE.startswith("eyJ"):
        entetes["Authorization"] = "Bearer " + CLE
    lignes = []
    while True:
        adresse = (URL + "/rest/v1/nba_matches?select=game_date,home,away,line_margin,line_total"
                   "&season=eq.%d&order=game_date,home&limit=1000&offset=%d" % (SAISON, len(lignes)))
        page = telecharger(adresse, entetes)
        if page is None:
            sys.exit("Lecture Supabase impossible")
        lignes += page
        if len(page) < 1000:
            return lignes


def matchs_du_jour(jour):
    fiche = lire("scoreboard?dates=" + jour.strftime("%Y%m%d"))
    if fiche is None:
        sys.exit("ESPN inaccessible")
    finis = []
    for ev in fiche.get("events", []):
        genre = ev.get("season", {}).get("type")
        comp = ev["competitions"][0]
        if genre not in (2, 3, 5) or not comp["status"]["type"].get("completed"):
            continue
        camps = {c["homeAway"]: c for c in comp["competitors"]}
        home = camps["home"]["team"]["abbreviation"].lower()
        away = camps["away"]["team"]["abbreviation"].lower()
        if home not in EQUIPES or away not in EQUIPES:
            continue
        match = {
            "game_date": jour.isoformat(),
            "season": SAISON,
            "home": home,
            "away": away,
            "score_home": int(camps["home"]["score"]),
            "score_away": int(camps["away"]["score"]),
            "playoffs": genre == 3,
        }
        finis.append((ev["id"], match))
    return finis


def cotes(numero):
    fiche = lire("summary?event=" + numero) or {}
    for c in fiche.get("pickcenter") or []:
        if c.get("spread") is None or c.get("overUnder") is None:
            continue
        return {
            "line_margin": 0.0 - float(c["spread"]),
            "line_total": float(c["overUnder"]),
            "ml_home": (c.get("homeTeamOdds") or {}).get("moneyLine"),
            "ml_away": (c.get("awayTeamOdds") or {}).get("moneyLine"),
        }
    return None


def envoyer(lot):
    if lot:
        appel(
            "nba_matches?on_conflict=game_date,home,away",
            lot,
            {"Prefer": "resolution=merge-duplicates,return=minimal"},
        )


def main():
    if not URL or not CLE:
        sys.exit("Secrets manquants")
    complets = {(l["game_date"], l["home"], l["away"]) for l in lignes_en_base() if l["line_total"] is not None}
    sans, avec = [], []
    jour = DEBUT
    while jour <= dt.datetime.now(dt.timezone.utc).date():
        for numero, match in matchs_du_jour(jour):
            trouve = None
            if (match["game_date"], match["home"], match["away"]) not in complets:
                trouve = cotes(numero)
                time.sleep(0.3)
            if trouve:
                match.update(trouve)
                avec.append(match)
                if len(avec) % 50 == 0:
                    envoyer(avec[-50:])
                    print("Cotes récupérées :", len(avec), flush=True)
            else:
                sans.append(match)
        jour += dt.timedelta(days=1)
        time.sleep(0.2)
    envoyer(avec[len(avec) - len(avec) % 50:])
    envoyer(sans)
    base = lignes_en_base()
    print("Saison en cours dans Supabase :", len(base))
    print("Avec cotes :", sum(l["line_total"] is not None for l in base))
    ecarts, totaux = [], []
    for m in avec:
        ecarts.append(abs(m["score_home"] - m["score_away"] - m["line_margin"]))
        totaux.append(abs(m["score_home"] + m["score_away"] - m["line_total"]))
    if avec:
        print("Contrôle, erreur moyenne écart : %.1f" % (sum(ecarts) / len(ecarts)))
        print("Contrôle, erreur moyenne total : %.1f" % (sum(totaux) / len(totaux)))


if __name__ == "__main__":
    main()
