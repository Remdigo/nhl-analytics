import requests, json, math, os
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup

API = "https://" + ".".join(["api-web", "nhle", "com"]) + "/v1"
STATS = "https://" + ".".join(["api", "nhle", "com"]) + "/stats/rest/en"
MP = "https://" + ".".join(["moneypuck", "com"]) + "/moneypuck/playerData/seasonSummary/2026/regular/teams.csv"
CBS = "https://" + ".".join(["www", "cbssports", "com"]) + "/nhl/injuries/"

ARENAS = {
    "ANA": (33.81, -117.88, -8, "Honda Center"), "BOS": (42.37, -71.06, -5, "TD Garden"),
    "BUF": (42.88, -78.88, -5, "KeyBank Center"), "CGY": (51.04, -114.05, -7, "Scotiabank Saddledome"),
    "CAR": (35.80, -78.72, -5, "Lenovo Center"), "CHI": (41.88, -87.67, -6, "United Center"),
    "COL": (39.75, -105.01, -7, "Ball Arena"), "CBJ": (39.97, -83.01, -5, "Nationwide Arena"),
    "DAL": (32.79, -96.81, -6, "American Airlines Center"), "DET": (42.34, -83.06, -5, "Little Caesars Arena"),
    "EDM": (53.55, -113.50, -7, "Rogers Place"), "FLA": (26.16, -80.33, -5, "Amerant Bank Arena"),
    "LAK": (34.04, -118.27, -8, "Crypto.com Arena"), "MIN": (44.94, -93.10, -6, "Grand Casino Arena"),
    "MTL": (45.50, -73.57, -5, "Bell Centre"), "NSH": (36.16, -86.78, -6, "Bridgestone Arena"),
    "NJD": (40.73, -74.17, -5, "Prudential Center"), "NYI": (40.72, -73.59, -5, "UBS Arena"),
    "NYR": (40.75, -73.99, -5, "Madison Square Garden"), "OTT": (45.30, -75.93, -5, "Canadian Tire Centre"),
    "PHI": (39.90, -75.17, -5, "Xfinity Mobile Arena"), "PIT": (40.44, -79.99, -5, "PPG Paints Arena"),
    "SJS": (37.33, -121.90, -8, "SAP Center"), "SEA": (47.62, -122.35, -8, "Climate Pledge Arena"),
    "STL": (38.63, -90.20, -6, "Enterprise Center"), "TBL": (27.94, -82.45, -5, "Amalie Arena"),
    "TOR": (43.64, -79.38, -5, "Scotiabank Arena"), "UTA": (40.77, -111.90, -7, "Delta Center"),
    "VAN": (49.28, -123.11, -8, "Rogers Arena"), "VGK": (36.10, -115.18, -8, "T-Mobile Arena"),
    "WSH": (38.90, -77.02, -5, "Capital One Arena"), "WPG": (49.89, -97.14, -6, "Canada Life Centre")
}

def dist_km(t1, t2):
    if t1 not in ARENAS or t2 not in ARENAS or t1 == t2:
        return 0, 0
    la1, lo1, z1, _ = ARENAS[t1]
    la2, lo2, z2, _ = ARENAS[t2]
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = math.radians(la2 - la1), math.radians(lo2 - lo1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(12742 * math.atan2(math.sqrt(a), math.sqrt(1 - a))), abs(z1 - z2)

def get_teams():
    res = requests.get(f"{API}/standings/now", timeout=12).json()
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
        st = requests.get(f"{STATS}/team/summary?cayenneExp=seasonId=20262027%20and%20gameTypeId=2", timeout=10).json().get("data", [])
        for r in st:
            fn = r.get("teamFullName", "")
            for ab, info in teams.items():
                if info["name"] in fn or fn in info["name"]:
                    info["pp"] = round((r.get("powerPlayPct") or 0.21) * 100, 1)
                    info["pk"] = round((r.get("penaltyKillPct") or 0.80) * 100, 1)
    except Exception:
        pass
    try:
        mp = requests.get(MP, timeout=10)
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
        r = requests.get(CBS, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
        soup = BeautifulSoup(r.text, "html.parser")
        for sec in soup.select("div.TableBase"):
            ttl = sec.find_previous(["h3", "div"])
            name = ttl.get_text(strip=True) if ttl else ""
            players = []
            for tr in sec.select("tr")[1:7]:
                cols = [td.get_text(" ", strip=True) for td in tr.select("td")]
                if len(cols) >= 4:
                    pn = cols[0].split(" ")[-1] if len(cols[0].split(" ")) > 2 else cols[0]
                    players.append(f"{pn} ({cols[1]} — {cols[3]})")
            if name and players:
                inj[name] = players
    except Exception:
        pass
    return inj

def save_archive(by_date, matches):
    arch = {}
    if os.path.exists("archive.json"):
        try:
            with open("archive.json", "r", encoding="utf-8") as f:
                for it in json.load(f).get("history", []):
                    arch[str(it["id"])] = it
        except Exception:
            pass
    for m in matches:
        gid = str(m["id"])
        if gid not in arch:
            arch[gid] = {
                "id": gid, "date_msk": m["date_msk"], "time_msk": m["time_msk"],
                "home": m["home"]["name"], "home_logo": m["home"].get("logo", ""),
                "away": m["away"]["name"], "away_logo": m["away"].get("logo", ""),
                "h_tot": m["h_tot"], "a_tot": m["a_tot"],
                "fav_side": "home" if m["diff"] >= 9 else ("away" if m["diff"] <= -9 else "none"),
                "verdict": m["verdict"], "exp_score": m["exp_score"],
                "real_score": None, "status": "pending"
            }
    for games in by_date.values():
        for g in games:
            gid = str(g["id"])
            if g.get("gameState") in ("FINAL", "OFF") and gid in arch:
                hs = g.get("homeTeam", {}).get("score", 0)
                as_ = g.get("awayTeam", {}).get("score", 0)
                arch[gid]["real_score"] = f"{hs} : {as_}"
                win = "home" if hs > as_ else "away"
                fav = arch[gid]["fav_side"]
                arch[gid]["status"] = "neutral" if fav == "none" else ("win" if fav == win else "loss")
    hist = sorted(arch.values(), key=lambda x: x["time_msk"], reverse=True)[:120]
    fin = [x for x in hist if x["status"] in ("win", "loss")]
    wins = sum(1 for x in fin if x["status"] == "win")
    acc = round((wins / len(fin)) * 100, 1) if fin else 0
    with open("archive.json", "w", encoding="utf-8") as f:
        json.dump({"stats": {"total_fav": len(fin), "wins": wins, "accuracy": acc}, "history": hist}, f, ensure_ascii=False, indent=2)

def build():
    teams, inj = get_teams(), get_injuries()
    now = datetime.now(timezone.utc)
    d_yest, d_today = (now - timedelta(days=1)).strftime("%Y-%m-%d"), now.strftime("%Y-%m-%d")
    s_yest = requests.get(f"{API}/schedule/{d_yest}", timeout=12).json()
    s_week = requests.get(f"{API}/schedule/{d_today}", timeout=12).json()
    by_date = {w["date"]: w.get("games", []) for w in s_yest.get("gameWeek", []) + s_week.get("gameWeek", [])}
    active = sorted([d for d in by_date if d >= d_today and by_date[d]])[:3]
    matches = []
    for d in active:
        prev_d = (datetime.strptime(d, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        prev_g = by_date.get(prev_d, [])
        for g in by_date[d]:
            if g.get("gameState") in ("FINAL", "OFF"):
                continue
            ha, aa = g["homeTeam"]["abbrev"], g["awayTeam"]["abbrev"]
            h = teams.get(ha, {"abbr": ha, "name": ha, "logo": "", "points": 0, "pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "pp": 20, "pk": 80, "xg": 50, "corsi": 50, "streak": ""})
            a = teams.get(aa, {"abbr": aa, "name": aa, "logo": "", "points": 0, "pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "pp": 20, "pk": 80, "xg": 50, "corsi": 50, "streak": ""})
            venue = g.get("venue", {}).get("default") or (ARENAS[ha][3] if ha in ARENAS else "Домашняя арена")
            hp = next((x for x in prev_g if ha in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            ap = next((x for x in prev_g if aa in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            hb, ab = bool(hp), bool(ap)
            hf_km, _ = dist_km(hp["homeTeam"]["abbrev"], ha) if hb else (0, 0)
            af_km, af_tz = dist_km(ap["homeTeam"]["abbrev"], ha) if ab else dist_km(aa, ha)
            h_fat = 24 - (9 if hb else 0) - (3 if hf_km > 1200 else 0)
            a_fat = 21 - (9 if ab else 0) - (3 if af_km > 1500 else (1 if af_km > 700 else 0)) - (2 if af_tz >= 2 else 0)
            hi = next((v for k, v in inj.items() if h["name"].split(" ")[-1] in k or h["name"] in k), [])
            ai = next((v for k, v in inj.items() if a["name"].split(" ")[-1] in k or a["name"] in k), [])
            h_ros = max(8, min(25, round(h["pt_pct"] * 0.36) - len(hi)))
            a_ros = max(8, min(25, round(a["pt_pct"] * 0.36) - len(ai)))
            h_adv = max(5, min(20, round(10 + (h["xg"] - 45) * 0.8 + (h["pp"] + h["pk"] - 100) * 0.35)))
            a_adv = max(5, min(20, round(10 + (a["xg"] - 45) * 0.8 + (a["pp"] + a["pk"] - 100) * 0.35)))
            h_frm = max(4, min(15, round(h["l10_w"] * 1.3 + 2)))
            a_frm = max(4, min(15, round(a["l10_w"] * 1.3 + 1)))
