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
    if t1 not in ARENAS or t2 not in ARENAS or t1 == t2: return 0, 0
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
        ab, gp = t["teamAbbrev"]["default"], max(t["gamesPlayed"], 1)
        teams[ab] = {"abbr": ab, "name": t["teamName"]["default"], "logo": t["teamLogo"], "points": t["points"], "games": gp, "pt_pct": round(t["pointPctg"] * 100, 1), "l10_w": t.get("l10Wins", 0), "l10_l": t.get("l10Losses", 0), "gf_pg": round(t["goalFor"] / gp, 2), "ga_pg": round(t["goalAgainst"] / gp, 2), "streak": f"{t.get('streakCode', '')}{t.get('streakCount', '')}", "pp": 21.0, "pk": 80.0, "xg": 50.0, "corsi": 50.0}
    try:
        for r in requests.get(f"{STATS}/team/summary?cayenneExp=seasonId=20262027%20and%20gameTypeId=2", timeout=10).json().get("data", []):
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
            it, isit, ixg, ic = hd.index("team"), hd.index("situation"), hd.index("xGoalsPercentage"), hd.index("corsiPercentage")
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
    inj = {}
    try:
        soup = BeautifulSoup(requests.get(CBS, headers={"User-Agent": "Mozilla/5.0"}, timeout=12).text, "html.parser")
        for sec in soup.select("div.TableBase"):
            ttl = sec.find_previous(["h3", "div"])
            name = ttl.get_text(strip=True) if ttl else ""
            players = [f"{(c[0].split(' ')[-1] if len(c[0].split(' ')) > 2 else c[0])} ({c[1]} — {c[3]})" for tr in sec.select("tr")[1:7] if len(c := [td.get_text(" ", strip=True) for td in tr.select("td")]) >= 4]
            if name and players: inj[name] = players
    except Exception: pass
    return inj

def make_news(matches, fin, upd):
    news = []
    favs = [m for m in matches if m["is_fav"]][:4]
    if favs:
        lines = [f"• {m['home']['name']} — {m['away']['name']} ({m['time_msk']}): {m['verdict']}." for m in favs]
        news.append({"tag": "🔥 СВОДКА ДНЯ", "date": upd, "title": f"Главные фавориты ближайших матчей НХЛ: математический разбор ({len(favs)} игр)", "text": "Алгоритм IceMetric проанализировал календарь, усталость B2B и продвинутую статистику xG. Наибольший предматчевый перевес зафиксирован в следующих встречах:\n" + "\n".join(lines)})
    inj_lines = []
    for m in matches[:8]:
        if m["h_inj"]: inj_lines.append(f"• {m['home']['name']}: {', '.join(m['h_inj'][:3])}")
        if m["a_inj"]: inj_lines.append(f"• {m['away']['name']}: {', '.join(m['a_inj'][:3])}")
    if inj_lines:
        news.append({"tag": "🚑 ЛАЗАРЕТ НХЛ", "date": upd, "title": "Актуальные потери и травмы игроков НХЛ перед стартом игровой ночи", "text": "Сводка кадровых потерь команд-участниц ближайшего игрового дня по данным медицинских отчётов лиги:\n" + "\n".join(list(dict.fromkeys(inj_lines))[:10])})
    high = [m for m in matches if "Верховой" in m["tot_text"]][:4]
    if high:
        h_lines = [f"• {m['home']['name']} — {m['away']['name']} ({m['time_msk']}): ожидаемый счёт {m['exp_score']}." for m in high]
        news.append({"tag": "⚡ ОЖИДАЕМЫЕ ГОЛЫ (xG)", "date": upd, "title": "Самые результативные матчи дня НХЛ по модели ожидаемых шайб", "text": "По совокупности бросковой активности (Corsi%) и игры спецбригад большинства наиболее открытый хоккей ожидается в матчах:\n" + "\n".join(h_lines)})
    if fin:
        r_lines = [f"• {x['home']['name']} {x['real_score']} {x['away']['name']} ({x['time_msk']}) — {x['verdict']}." for x in fin[:5]]
        news.append({"tag": "📊 ИТОГИ НОЧИ", "date": upd, "title": "Результаты прошедших матчей НХЛ и проверка предматчевых раскладов", "text": "Сводка завершившихся встреч регулярного чемпионата НХЛ с итоговым счётом и проверкой индекса силы:\n" + "\n".join(r_lines)})
    return news

def build():
    teams, inj, arch = get_teams(), get_injuries(), {}
    if os.path.exists("data.json"):
        try:
            old = json.load(open("data.json", "r", encoding="utf-8"))
            for it in old.get("archive", []) + old.get("matches", []): arch[str(it["id"])] = it
        except Exception: pass
    now = datetime.now(timezone.utc)
    upd = (now + timedelta(hours=3)).strftime("%d.%m.%Y %H:%M")
    d_yest, d_today = (now - timedelta(days=1)).strftime("%Y-%m-%d"), now.strftime("%Y-%m-%d")
    by_date = {w["date"]: w.get("games", []) for w in requests.get(f"{API}/schedule/{d_yest}", timeout=12).json().get("gameWeek", []) + requests.get(f"{API}/schedule/{d_today}", timeout=12).json().get("gameWeek", [])}
    active, matches = sorted([d for d in by_date if d >= d_today and by_date[d]])[:3], []
    for d in sorted(by_date.keys()):
        prev_g = by_date.get((datetime.strptime(d, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d"), [])
        for g in by_date[d]:
            gid, ha, aa = str(g["id"]), g["homeTeam"]["abbrev"], g["awayTeam"]["abbrev"]
            h = teams.get(ha, {"abbr": ha, "name": ha, "logo": "", "points": 0, "pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "pp": 20, "pk": 80, "xg": 50, "corsi": 50, "streak": ""})
            a = teams.get(aa, {"abbr": aa, "name": aa, "logo": "", "points": 0, "pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "pp": 20, "pk": 80, "xg": 50, "corsi": 50, "streak": ""})
            venue = g.get("venue", {}).get("default") or (ARENAS[ha][3] if ha in ARENAS else "Домашняя арена")
            hp = next((x for x in prev_g if ha in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            ap = next((x for x in prev_g if aa in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            hb, ab = bool(hp), bool(ap)
            hf_km, _ = dist_km(hp["homeTeam"]["abbrev"], ha) if hb else (0, 0)
            af_km, af_tz = dist_km(ap["homeTeam"]["abbrev"], ha) if ab else dist_km(aa, ha)
            h_fat, a_fat = 24 - (9 if hb else 0) - (3 if hf_km > 1200 else 0), 21 - (9 if ab else 0) - (3 if af_km > 1500 else (1 if af_km > 700 else 0)) - (2 if af_tz >= 2 else 0)
            hi = next((v for k, v in inj.items() if h["name"].split(" ")[-1] in k or h["name"] in k), [])
            ai = next((v for k, v in inj.items() if a["name"].split(" ")[-1] in k or a["name"] in k), [])
            eh = round((h["gf_pg"] + a["ga_pg"]) / 2 * (h["xg"] / 50) * 1.03, 2)
            ea = round((a["gf_pg"] + h["ga_pg"]) / 2 * (a["xg"] / 50) * 0.97, 2)
            et = round(eh + ea, 2)
            htot = h_fat + max(8, min(25, round(h["pt_pct"] * 0.36) - len(hi))) + max(5, min(20, round(10 + (h["xg"] - 45) * 0.8 + (h["pp"] + h["pk"] - 100) * 0.35))) + max(4, min(15, round(h["l10_w"] * 1.3 + 2))) + max(5, min(15, round(eh * 3.8)))
