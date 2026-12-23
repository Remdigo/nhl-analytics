import requests, json, math, os
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup

API = "https://" + ".".join(("api-web", "nhle", "com")) + "/v1"
STATS = "https://" + ".".join(("api", "nhle", "com")) + "/stats/rest/en"
MP = "https://" + ".".join(("moneypuck", "com")) + "/moneypuck/playerData/seasonSummary/2026/regular/teams.csv"
CBS = "https://" + ".".join(("www", "cbssports", "com")) + "/nhl/injuries/"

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
    if t1 not in ARENAS or t2 not in ARENAS or t1 == t2: return 0, 0
    la1, lo1, z1, _ = ARENAS[t1]
    la2, lo2, z2, _ = ARENAS[t2]
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = math.radians(la2 - la1), math.radians(lo2 - lo1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(12742 * math.atan2(math.sqrt(a), math.sqrt(1 - a))), abs(z1 - z2)

def get_teams():
    res = requests.get(f"{API}/standings/now", timeout=12).json()
    teams = dict()
    for t in res.get("standings", list()):
        ab, gp = t["teamAbbrev"]["default"], max(t["gamesPlayed"], 1)
        teams[ab] = {
            "abbr": ab, "name": t["teamName"]["default"], "logo": t["teamLogo"],
            "points": t["points"], "games": gp, "pt_pct": round(t["pointPctg"] * 100, 1),
            "l10_w": t.get("l10Wins", 0), "l10_l": t.get("l10Losses", 0),
            "gf_pg": round(t["goalFor"] / gp, 2), "ga_pg": round(t["goalAgainst"] / gp, 2),
            "pp": 20.0, "pk": 80.0, "xg": 50.0, "corsi": 50.0,
            "streak": f"{t.get('streakCode', '')}{t.get('streakCount', '')}"
        }
    try:
        url = f"{STATS}/team/summary?cayenneExp=seasonId=20262027%20and%20gameTypeId=2"
        for r in requests.get(url, timeout=10).json().get("data", list()):
            fn = r.get("teamFullName", "")
            for info in teams.values():
                if info["name"] in fn or fn in info["name"]:
                    info["pp"] = round((r.get("powerPlayPct") or 0.21) * 100, 1)
                    info["pk"] = round((r.get("penaltyKillPct") or 0.80) * 100, 1)
    except Exception: pass
    try:
        mp = requests.get(MP, timeout=10)
        if mp.status_code == 200:
            lines = mp.text.splitlines()
            hd = lines[0].split(",")
            it, isit = hd.index("team"), hd.index("situation")
            ixg, ic = hd.index("xGoalsPercentage"), hd.index("corsiPercentage")
            for ln in lines[1:]:
                c = ln.split(",")
                if len(c) > ic and c[isit] == "5on5":
                    tc = c[it].replace("L.A", "LAK").replace("N.J", "NJD").replace("S.J", "SJS").replace("T.B", "TBL")
                    if tc in teams:
                        teams[tc]["xg"] = round(float(c[ixg]) * 100, 1)
                        teams[tc]["corsi"] = round(float(c[ic]) * 100, 1)
    except Exception: pass
    return teams
def get_injuries():
    inj = dict()
    try:
        soup = BeautifulSoup(requests.get(CBS, headers={"User-Agent": "Mozilla/5.0"}, timeout=12).text, "html.parser")
        for sec in soup.select("div.TableBase"):
            ttl = sec.find_previous(list(("h3", "div")))
            name = ttl.get_text(strip=True) if ttl else ""
            players = list()
            for tr in sec.select("tr")[1:7]:
                c = list((td.get_text(" ", strip=True) for td in tr.select("td")))
                if len(c) >= 4:
                    p = c[0].split(" ")[-1] if len(c[0].split(" ")) > 2 else c[0]
                    players.append(f"{p} ({c[1]} - {c[3]})")
            if name and players: inj[name] = players
    except Exception: pass
    return inj

def build():
    teams, inj, arch = get_teams(), get_injuries(), dict()
    if os.path.exists("data.json"):
        try:
            old = json.load(open("data.json", "r", encoding="utf-8"))
            for it in old.get("archive", list()) + old.get("matches", list()):
                arch[str(it["id"])] = it
        except Exception: pass
    now = datetime.now(timezone.utc)
    upd = (now + timedelta(hours=3)).strftime("%d.%m.%Y %H:%M")
    d_yest = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    d_today = now.strftime("%Y-%m-%d")
    w1 = requests.get(f"{API}/schedule/{d_yest}", timeout=12).json().get("gameWeek", list())
    w2 = requests.get(f"{API}/schedule/{d_today}", timeout=12).json().get("gameWeek", list())
    by_date = {w["date"]: w.get("games", list()) for w in w1 + w2}
    done_states = ["FINAL", "OFF"]
    unfinished = dict()
    for games_list in by_date.values():
        for g in games_list:
            if g.get("gameState") not in done_states:
                dt_u = datetime.strptime(g["startTimeUTC"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=3)
                g_ts = int(dt_u.timestamp())
                for side in ("homeTeam", "awayTeam"):
                    ab = g[side]["abbrev"]
                    unfinished.setdefault(ab, list()).append(g_ts)
    active = sorted(list((d for d in by_date if d >= d_today and by_date[d])))[:3]
    matches = list()
    def_t = {"points": 0, "pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "pp": 20, "pk": 80, "xg": 50, "corsi": 50, "streak": ""}
    for d in sorted(by_date.keys()):
        prev_d = (datetime.strptime(d, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        prev_g = by_date.get(prev_d, list())
        for g in by_date[d]:
            gid = str(g["id"])
            ha, aa = g["homeTeam"]["abbrev"], g["awayTeam"]["abbrev"]
            h = teams.get(ha, dict(abbr=ha, name=ha, logo="", **def_t))
            a = teams.get(aa, dict(abbr=aa, name=aa, logo="", **def_t))
            venue = g.get("venue", dict()).get("default") or (ARENAS[ha][3] if ha in ARENAS else "Домашняя арена")
            hp = next((x for x in prev_g if ha in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            ap = next((x for x in prev_g if aa in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            hb, ab_b2b = bool(hp), bool(ap)
            hf_km, _ = dist_km(hp["homeTeam"]["abbrev"], ha) if hb else (0, 0)
            af_km, af_tz = dist_km(ap["homeTeam"]["abbrev"], ha) if ab_b2b else dist_km(aa, ha)
            h_fat = 24 - (9 if hb else 0) - (3 if hf_km > 1200 else 0)
            a_fat = 21 - (9 if ab_b2b else 0) - (3 if af_km > 1500 else (1 if af_km > 700 else 0)) - (2 if af_tz >= 2 else 0)
            hi = next((v for k, v in inj.items() if h["name"].split(" ")[-1] in k or h["name"] in k), list())
            ai = next((v for k, v in inj.items() if a["name"].split(" ")[-1] in k or a["name"] in k), list())
            eh = round((h["gf_pg"] + a["ga_pg"]) / 2 * (h["xg"] / 50) * 1.03, 2)
            ea = round((a["gf_pg"] + h["ga_pg"]) / 2 * (a["xg"] / 50) * 0.97, 2)
            et = round(eh + ea, 2)
            h_p2 = max(8, min(25, round(h["pt_pct"] * 0.36) - len(hi)))
            h_p3 = max(5, min(20, round(10 + (h["xg"] - 45) * 0.8 + (h["pp"] + h["pk"] - 100) * 0.35)))
            h_p4 = max(4, min(15, round(h["l10_w"] * 1.3 + 2)))
            h_p5 = max(5, min(15, round(8 + (eh - ea) * 3)))
            htot = h_fat + h_p2 + h_p3 + h_p4 + h_p5
            a_p2 = max(8, min(25, round(a["pt_pct"] * 0.36) - len(ai)))
            a_p3 = max(5, min(20, round(10 + (a["xg"] - 45) * 0.8 + (a["pp"] + a["pk"] - 100) * 0.35)))
            a_p4 = max(4, min(15, round(a["l10_w"] * 1.3 + 1)))
            a_p5 = max(5, min(15, round(7 + (ea - eh) * 3)))
            atot = a_fat + a_p2 + a_p3 + a_p4 + a_p5
            msk_dt = datetime.strptime(g["startTimeUTC"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=3)
            ts = int(msk_dt.timestamp())
            is_prelim = any(t < ts for t in unfinished.get(ha, list()) + unfinished.get(aa, list()))
            raw_diff = htot - atot
            diff = 0 if is_prelim else raw_diff
            is_fav = (not is_prelim) and (abs(raw_diff) >= 9)
            fav_name = h["name"] if raw_diff >= 9 else a["name"]
            base_v = f"🔥 Явный фаворит: {fav_name} (перевес +{abs(raw_diff)} б.)" if abs(raw_diff) >= 9 else ("⚖️ Равные шансы команд (перевес минимальный)" if abs(raw_diff) <= 4 else f"📊 Небольшое преимущество: {fav_name} (+{abs(raw_diff)} б.)")
            verdict = f"⏳ Предварительный расчет (обновится после ближайшей игры) • {base_v}" if is_prelim else base_v
            tot_dir = "→ ТБ 5.5" if et >= 5.7 else "→ ТМ 5.5"
            tot_text = f"Прогноз xG-тотала: {et} {tot_dir}"
            exp_score = f"{round(eh)} : {round(ea)}"
            h_log = f"({h_fat}/25)" + (" B2B" if hb else "") + (f" перелет {hf_km} км" if hf_km > 0 else "")
            a_log = f"({a_fat}/25)" + (" B2B" if ab_b2b else "") + (f" перелет {af_km} км поясов: {af_tz}ч" if af_km > 0 else "")
            log_text = f"{h_log} | {a_log}"
            item = {
                "id": gid, "start_ts": ts, "date_msk": msk_dt.strftime("%d.%m"),
                "time_msk": msk_dt.strftime("%d.%m %H:%M МСК"), "venue": venue,
                "preliminary": is_prelim, "is_fav": is_fav, "verdict": verdict,
                "tot_text": tot_text, "exp_score": exp_score, "log_text": log_text,
                "home": h, "away": a, "h_inj": hi, "a_inj": ai,
                "h_tot": htot, "a_tot": atot, "diff": diff, "raw_diff": raw_diff
            }
            if g.get("gameState") in done_states:
                hs = g.get("homeTeam", dict()).get("score", 0)
                as_ = g.get("awayTeam", dict()).get("score", 0)
                base = arch.get(gid, item)
                base["real_score"] = f"{hs} : {as_}"
                base["verdict"] = base.get("verdict", base_v)
                base["exp_score"] = base.get("exp_score", exp_score)
                d_check = base.get("raw_diff", base.get("diff", raw_diff))
                fav = "home" if d_check >= 9 else ("away" if d_check <= -9 else "none")
                base["status"] = "neutral" if fav == "none" else ("win" if fav == ("home" if hs > as_ else "away") else "loss")
                arch[gid] = base
            elif d in active:
                matches.append(item)
                if gid not in arch: arch[gid] = item
    matches.sort(key=lambda x: x["start_ts"])
    all_fin = sorted(list((v for v in arch.values() if v.get("real_score"))), key=lambda x: x.get("start_ts", 0), reverse=True)
    out = {"updated_msk": upd, "standings": list(teams.values()), "matches": matches, "archive": all_fin[:1500]}
    json.dump(out, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

build()
