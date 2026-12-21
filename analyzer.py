import requests
import json
import math
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup

NHL_API = "https://" + ".".join(["api-web", "nhle", "com"]) + "/v1"
NHL_STATS = "https://" + ".".join(["api", "nhle", "com"]) + "/stats/rest/en"
MP_URL = "https://" + ".".join(["moneypuck", "com"]) + "/moneypuck/playerData/seasonSummary/2026/regular/teams.csv"
CBS_URL = "https://" + ".".join(["www", "cbssports", "com"]) + "/nhl/injuries/"

ARENAS = {
    "ANA": (33.81, -117.88, -8), "BOS": (42.37, -71.06, -5), "BUF": (42.88, -78.88, -5),
    "CGY": (51.04, -114.05, -7), "CAR": (35.80, -78.72, -5), "CHI": (41.88, -87.67, -6),
    "COL": (39.75, -105.01, -7), "CBJ": (39.97, -83.01, -5), "DAL": (32.79, -96.81, -6),
    "DET": (42.34, -83.06, -5), "EDM": (53.55, -113.50, -7), "FLA": (26.16, -80.33, -5),
    "LAK": (34.04, -118.27, -8), "MIN": (44.94, -93.10, -6), "MTL": (45.50, -73.57, -5),
    "NSH": (36.16, -86.78, -6), "NJD": (40.73, -74.17, -5), "NYI": (40.72, -73.59, -5),
    "NYR": (40.75, -73.99, -5), "OTT": (45.30, -75.93, -5), "PHI": (39.90, -75.17, -5),
    "PIT": (40.44, -79.99, -5), "SJS": (37.33, -121.90, -8), "SEA": (47.62, -122.35, -8),
    "STL": (38.63, -90.20, -6), "TBL": (27.94, -82.45, -5), "TOR": (43.64, -79.38, -5),
    "UTA": (40.77, -111.90, -7), "VAN": (49.28, -123.11, -8), "VGK": (36.10, -115.18, -8),
    "WSH": (38.90, -77.02, -5), "WPG": (49.89, -97.14, -6)
}

def dist_km(t1, t2):
    if t1 not in ARENAS or t2 not in ARENAS or t1 == t2:
        return 0, 0
    la1, lo1, z1 = ARENAS[t1]
    la2, lo2, z2 = ARENAS[t2]
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = math.radians(la2 - la1), math.radians(lo2 - lo1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return round(12742 * math.atan2(math.sqrt(a), math.sqrt(1 - a))), abs(z1 - z2)

def get_teams():
    res = requests.get(f"{NHL_API}/standings/now", timeout=12).json()
    teams = {}
    for t in res.get("standings", []):
        ab = t["teamAbbrev"]["default"]
        gp = max(t["gamesPlayed"], 1)
        teams[ab] = {
            "abbr": ab, "name": t["teamName"]["default"], "logo": t["teamLogo"],
            "points": t["points"], "games": gp, "pt_pct": round(t["pointPctg"] * 100, 1),
            "l10_w": t.get("l10Wins", 0), "l10_l": t.get("l10Losses", 0),
            "gf_pg": round(t["goalFor"] / gp, 2), "ga_pg": round(t["goalAgainst"] / gp, 2),
            "streak": f"{t.get('streakCode', '')}{t.get('streakCount', '')}",
            "pp": 21.0, "pk": 80.0, "xg": 50.0, "corsi": 50.0
        }
    try:
        st = requests.get(f"{NHL_STATS}/team/summary?cayenneExp=seasonId=20262027%20and%20gameTypeId=2", timeout=10).json().get("data", [])
        for r in st:
            fn = r.get("teamFullName", "")
            for ab, info in teams.items():
                if info["name"] in fn or fn in info["name"]:
                    info["pp"] = round((r.get("powerPlayPct") or 0.21) * 100, 1)
                    info["pk"] = round((r.get("penaltyKillPct") or 0.80) * 100, 1)
    except Exception:
        pass
    try:
        mp = requests.get(MP_URL, timeout=10)
        if mp.status_code == 200:
            lines = mp.text.splitlines()
            hd = lines[0].split(",")
            it, isit, ixg, ic = hd.index("team"), hd.index("situation"), hd.index("xGoalsPercentage"), hd.index("corsiPercentage")
            for ln in lines[1:]:
                c = ln.split(",")
                if len(c) > ic and c[isit] == "5on5":
                    tc = c[it].replace("L.A", "LAK").replace("N.J", "NJD").replace("S.J", "SJS").replace("T.B", "TBL")
                    if tc in teams:
                        teams[tc]["xg"] = round(float(c[ixg]) * 100, 1)
                        teams[tc]["corsi"] = round(float(c[ic]) * 100, 1)
    except Exception:
        pass
    return teams

def get_injuries():
    inj = {}
    try:
        r = requests.get(CBS_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
        for sec in soup.select("div.TableBase"):
            ttl = sec.find_previous(["h3", "div"])
            name = ttl.get_text(strip=True) if ttl else ""
            rows = [tr.get_text(" ", strip=True) for tr in sec.select("tr")[1:5]]
            if name and rows:
                inj[name] = len(rows)
    except Exception:
        pass
    return inj

def build():
    teams = get_teams()
    inj = get_injuries()
    now = datetime.now(timezone.utc)
    d_yest = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    d_today = now.strftime("%Y-%m-%d")

    s_yest = requests.get(f"{NHL_API}/schedule/{d_yest}", timeout=12).json()
    s_week = requests.get(f"{NHL_API}/schedule/{d_today}", timeout=12).json()

    by_date = {}
    for w in s_yest.get("gameWeek", []) + s_week.get("gameWeek", []):
        by_date[w["date"]] = w.get("games", [])

    active_dates = sorted([d for d in by_date if d >= d_today and len(by_date[d]) > 0])[:2]
    matches = []

    for d in active_dates:
        prev_d = (datetime.strptime(d, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        prev_games = by_date.get(prev_d, [])
        for g in by_date[d]:
            ha, aa = g["homeTeam"]["abbrev"], g["awayTeam"]["abbrev"]
            h = teams.get(ha, {"name": ha, "logo": "", "points": 0, "pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "pp": 20, "pk": 80, "xg": 50, "corsi": 50, "streak": ""})
            a = teams.get(aa, {"name": aa, "logo": "", "points": 0, "pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "pp": 20, "pk": 80, "xg": 50, "corsi": 50, "streak": ""})

            hp = next((x for x in prev_games if ha in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            ap = next((x for x in prev_games if aa in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            hb, ab = bool(hp), bool(ap)
            hf_km, _ = dist_km(hp["homeTeam"]["abbrev"], ha) if hb else (0, 0)
            af_km, af_tz = dist_km(ap["homeTeam"]["abbrev"], ha) if ab else dist_km(aa, ha)

            h_fat = 24 - (9 if hb else 0) - (3 if hf_km > 1200 else 0)
            a_fat = 21 - (9 if ab else 0) - (3 if af_km > 1500 else (1 if af_km > 700 else 0)) - (2 if af_tz >= 2 else 0)

            h_inj = next((v for k, v in inj.items() if h["name"] in k), 0)
            a_inj = next((v for k, v in inj.items() if a["name"] in k), 0)
            h_ros = max(8, min(25, round(h["pt_pct"] * 0.36) - h_inj))
            a_ros = max(8, min(25, round(a["pt_pct"] * 0.36) - a_inj))

            h_adv = max(5, min(20, round(10 + (h["xg"] - 45) * 0.8 + (h["pp"] + h["pk"] - 100) * 0.35)))
            a_adv = max(5, min(20, round(10 + (a["xg"] - 45) * 0.8 + (a["pp"] + a["pk"] - 100) * 0.35)))

            h_frm = max(4, min(15, round(h["l10_w"] * 1.3 + 2)))
            a_frm = max(4, min(15, round(a["l10_w"] * 1.3 + 1)))

            eh = round((h["gf_pg"] + a["ga_pg"]) / 2 * (h["xg"] / 50) * 1.03, 2)
            ea = round((a["gf_pg"] + h["ga_pg"]) / 2 * (a["xg"] / 50) * 0.97, 2)
            et = round(eh + ea, 2)
            h_sc = max(5, min(15, round(eh * 3.8)))
            a_sc = max(5, min(15, round(ea * 3.8)))

            htot = h_fat + h_ros + h_adv + h_frm + h_sc
            atot = a_fat + a_ros + a_adv + a_frm + a_sc
            diff = htot - atot

            start_utc = datetime.strptime(g["startTimeUTC"], "%Y-%m-%dT%H:%M:%SZ")
            msk = (start_utc + timedelta(hours=3)).strftime("%d.%m %H:%M МСК")

            matches.append({
                "time_msk": msk, "home": h, "away": a,
                "h_tot": htot, "a_tot": atot, "diff": diff,
                "is_fav": abs(diff) >= 9,
                "verdict": f"ЯВНЫЙ ФАВОРИТ: {h['name']} (+{diff} б.)" if diff >= 9 else (f"ЯВНЫЙ ФАВОРИТ: {a['name']} (+{abs(diff)} б.)" if diff <= -9 else f"Равный матч (перевес {abs(diff)} б.)"),
                "tot_text": f"Верховой темп (Прогноз xG-тотала: {et} → ТБ 5.5)" if et >= 6.2 else (f"Низовой темп (Прогноз xG-тотала: {et} → ТМ 5.5)" if et <= 5.4 else f"Средний темп (Прогноз xG-тотала: {et})"),
                "exp_score": f"{eh} : {ea}",
                "log_text": f"Дом ({h_fat}/25): {'B2B (играли вчера)' if hb else 'отдых'} | Гости ({a_fat}/25): {'B2B + перелет ' + str(af_km) + ' км' if ab else 'отдых, перелет ' + str(af_km) + ' км (смена поясов: ' + str(af_tz) + 'ч)'}",
                "adv_text": f"xG%: {h['xg']}% vs {a['xg']}% | Corsi%: {h['corsi']}% vs {a['corsi']}% | PP/PK: {h['pp']}%/{h['pk']}% vs {a['pp']}%/{a['pk']}% | Травмы: {h_inj} vs {a_inj}",
                "form_text": f"Посл. 10 игр: {h['l10_w']} побед против {a['l10_w']} (Серии: {h['streak']} / {a['streak']}) | Средние голы: {h['gf_pg']}/{h['ga_pg']} vs {a['gf_pg']}/{a['ga_pg']}"
            })

    matches.sort(key=lambda x: abs(x["diff"]), reverse=True)
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump({
            "updated_msk": (now + timedelta(hours=3)).strftime("%d.%m.%Y %H:%M"),
            "standings": list(teams.values()),
            "matches": matches
        }, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    build()
