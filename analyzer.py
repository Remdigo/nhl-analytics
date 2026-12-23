import requests, json, math, os
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup

API = "https://" + ".".join(("api-web", "nhle", "com")) + "/v1"
STATS = "https://" + ".".join(("api", "nhle", "com")) + "/stats/rest/en"
MP = "https://" + ".".join(("moneypuck", "com")) + "/moneypuck/playerData/seasonSummary/2026/regular/teams.csv"
CBS = "https://" + ".".join(("www", "cbssports", "com")) + "/nhl/injuries/"
HDR = {"User-Agent": "Mozilla/5.0"}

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
    res = requests.get(f"{API}/standings/now", headers=HDR, timeout=12).json()
    teams = dict()
    for t in res.get("standings", list()):
        ab, gp = t["teamAbbrev"]["default"], max(t["gamesPlayed"], 1)
        hgp = max(t.get("homeGamesPlayed", 1), 1)
        rgp = max(t.get("roadGamesPlayed", 1), 1)
        l10_gp = max(t.get("l10Wins", 0) + t.get("l10Losses", 0) + t.get("l10OtLosses", 0), 1)
        teams[ab] = {
            "abbr": ab, "name": t["teamName"]["default"], "logo": t["teamLogo"],
            "points": t["points"], "games": gp, "pt_pct": round(t["pointPctg"] * 100, 1),
            "h_pt_pct": round(t.get("homePoints", 0) / (hgp * 2) * 100, 1),
            "r_pt_pct": round(t.get("roadPoints", 0) / (rgp * 2) * 100, 1),
            "l10_w": t.get("l10Wins", 0), "l10_l": t.get("l10Losses", 0),
            "gf_pg": round(t["goalFor"] / gp, 2), "ga_pg": round(t["goalAgainst"] / gp, 2),
            "h_gf": round(t.get("homeGoalsFor", t["goalFor"] / 2) / hgp, 2),
            "h_ga": round(t.get("homeGoalsAgainst", t["goalAgainst"] / 2) / hgp, 2),
            "r_gf": round(t.get("roadGoalsFor", t["goalFor"] / 2) / rgp, 2),
            "r_ga": round(t.get("roadGoalsAgainst", t["goalAgainst"] / 2) / rgp, 2),
            "l10_gf": round(t.get("l10GoalsFor", t["goalFor"] / gp * 10) / l10_gp, 2),
            "l10_ga": round(t.get("l10GoalsAgainst", t["goalAgainst"] / gp * 10) / l10_gp, 2),
            "pp": 20.0, "pk": 80.0, "pim_pg": 8.5, "xg": 50.0, "corsi": 50.0,
            "sv_pct": 90.5, "bk_sv_pct": 89.5, "pdo": 100.0,
            "streak": f"{t.get('streakCode', '')}{t.get('streakCount', '')}"
        }
    try:
        url = f"{STATS}/team/summary?cayenneExp=seasonId=20262027%20and%20gameTypeId=2"
        for r in requests.get(url, headers=HDR, timeout=10).json().get("data", list()):
            fn = r.get("teamFullName", "")
            for info in teams.values():
                if info["name"] in fn or fn in info["name"]:
                    info["pp"] = round((r.get("powerPlayPct") or 0.21) * 100, 1)
                    info["pk"] = round((r.get("penaltyKillPct") or 0.80) * 100, 1)
                    info["pim_pg"] = round(r.get("penaltyMinutesPerGame") or 8.5, 1)
    except Exception: pass
    try:
        mp = requests.get(MP, headers=HDR, timeout=10)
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

def get_h2h_edge(ha, aa, cache):
    pair = tuple(sorted((ha, aa)))
    if pair in cache:
        w_map = cache[pair]
    else:
        w_map = {ha: 0, aa: 0}
        try:
            sc = requests.get(f"{API}/club-schedule-season/{ha}/20262027", headers=HDR, timeout=8).json()
            for g in sc.get("games", list()):
                if g.get("gameType") == 2 and g.get("gameState") in ("FINAL", "OFF"):
                    h_ab = g.get("homeTeam", dict()).get("abbrev")
                    a_ab = g.get("awayTeam", dict()).get("abbrev")
                    if set((h_ab, a_ab)) == set((ha, aa)):
                        hs = g.get("homeTeam", dict()).get("score", 0)
                        as_ = g.get("awayTeam", dict()).get("score", 0)
                        win_ab = h_ab if hs > as_ else a_ab
                        w_map[win_ab] = w_map.get(win_ab, 0) + 1
        except Exception: pass
        cache[pair] = w_map
    return w_map.get(ha, 0) - w_map.get(aa, 0)
def get_rosters():
    p_impact, goalies, g_by_id = dict(), dict(), dict()
    try:
        u1 = f"{STATS}/skater/summary?limit=-1&cayenneExp=seasonId=20262027%20and%20gameTypeId=2"
        for sk in requests.get(u1, headers=HDR, timeout=12).json().get("data", list()):
            ab = sk.get("teamAbbrevs", "").split(",")[-1].strip()
            ln = sk.get("skaterFullName", "").split(" ")[-1].lower()
            gp = max(sk.get("gamesPlayed", 1), 1)
            ppg = sk.get("points", 0) / gp
            pos = sk.get("positionCode", "F")
            if ab and ln:
                w = 3.5 if ppg >= 0.85 else (2.5 if (ppg >= 0.6 or (pos == "D" and ppg >= 0.45)) else (1.3 if ppg >= 0.35 else 0.5))
                p_impact.setdefault(ab, dict())[ln] = max(p_impact.get(ab, dict()).get(ln, 0), w)
    except Exception: pass
    try:
        u2 = f"{STATS}/goalie/summary?limit=-1&cayenneExp=seasonId=20262027%20and%20gameTypeId=2"
        g_list = dict()
        for gl in requests.get(u2, headers=HDR, timeout=12).json().get("data", list()):
            ab = gl.get("teamAbbrevs", "").split(",")[-1].strip()
            gp = gl.get("gamesPlayed", 0)
            sv = round((gl.get("savePct") or 0.900) * 100, 2)
            pid = gl.get("playerId")
            if pid: g_by_id[pid] = sv
            if ab and gp >= 1:
                g_list.setdefault(ab, list()).append((gp, sv))
        for ab, lst in g_list.items():
            lst.sort(reverse=True)
            goalies[ab] = (lst[0][1], lst[1][1] if len(lst) > 1 else round(lst[0][1] - 1.2, 2))
    except Exception: pass
    return p_impact, goalies, g_by_id

def check_gameday_roster(gid, g_by_id):
    try:
        gc = requests.get(f"{API}/gamecenter/{gid}/landing", headers=HDR, timeout=8).json()
        rosters = gc.get("rosters", list())
        if len(rosters) >= 20:
            h_sv, a_sv = None, None
            for p in rosters:
                if p.get("positionCode") == "G" and p.get("starter"):
                    sv = g_by_id.get(p.get("playerId"))
                    if p.get("teamId") == gc.get("homeTeam", dict()).get("id"): h_sv = sv
                    else: a_sv = sv
            return True, h_sv, a_sv
    except Exception: pass
    return False, None, None

def load_weights():
    base = {
        "fav_threshold": 14, "home_base": 24, "w_xg": 0.75, "w_gk": 2.6, "w_form": 1.3, "w_h2h": 2.0,
        "tot_mult": 1.0, "tot_over_thr": 5.85, "tot_under_thr": 5.35,
        "trained_on": 0, "win_rate": 0.0, "tot_trained_on": 0, "tot_win_rate": 0.0,
        "last_note": "Базовая калибровка v3.3 Pro (исходы + тоталы + H2H + фаза сезона)"
    }
    if os.path.exists("weights.json"):
        try:
            saved = json.load(open("weights.json", "r", encoding="utf-8"))
            base.update(saved)
        except Exception: pass
    return base

def calibrate_weights(arch_list, w, force=False):
    closed = [x for x in arch_list if x.get("status") in ("win", "loss")]
    tot_closed = [x for x in arch_list if x.get("tot_status") in ("win", "loss")]
    n, nt = len(closed), len(tot_closed)
    if n < 12 and nt < 12 and not force:
        return w
    if n == w.get("trained_on") and nt == w.get("tot_trained_on") and not force:
        return w
    notes = list()
    if n > 0:
        recent = closed[:50]
        wins = sum(1 for x in recent if x["status"] == "win")
        rate = round((wins / len(recent)) * 100, 1)
        losses = [x for x in recent if x["status"] == "loss"]
        home_err = sum(1 for x in losses if x.get("raw_diff", 0) > 0)
        xg_err = sum(1 for x in losses if (x.get("raw_diff", 0) > 0 and x.get("home", dict()).get("xg", 50) > x.get("away", dict()).get("xg", 50) + 3) or (x.get("raw_diff", 0) < 0 and x.get("away", dict()).get("xg", 50) > x.get("home", dict()).get("xg", 50) + 3))
        gk_err = sum(1 for x in losses if (x.get("raw_diff", 0) > 0 and x.get("away", dict()).get("sv_pct", 90.5) > x.get("home", dict()).get("sv_pct", 90.5)) or (x.get("raw_diff", 0) < 0 and x.get("home", dict()).get("sv_pct", 90.5) > x.get("away", dict()).get("sv_pct", 90.5)))
        if rate < 75.0 and w["fav_threshold"] < 18:
            w["fav_threshold"] += 1
            notes.append(f"порог фаворита повышен до {w['fav_threshold']} б.")
        elif rate > 83.0 and len(recent) >= 20 and w["fav_threshold"] > 13:
            w["fav_threshold"] -= 1
            notes.append(f"порог фаворита смягчен до {w['fav_threshold']} б.")
        if len(losses) >= 3 and home_err / len(losses) > 0.65 and w["home_base"] > 22:
            w["home_base"] -= 1
            notes.append("снижен бонус льда")
        if len(losses) >= 3 and xg_err / len(losses) > 0.55 and w["w_xg"] > 0.55:
            w["w_xg"] = round(w["w_xg"] - 0.05, 2)
            notes.append("уменьшен вес xG")
        if len(losses) >= 3 and gk_err / len(losses) > 0.45 and w["w_gk"] < 3.6:
            w["w_gk"] = round(w["w_gk"] + 0.2, 2)
            notes.append("усилен вес вратарей")
        w["trained_on"], w["win_rate"] = n, rate
    if nt > 0:
        t_rec = tot_closed[:50]
        t_wins = sum(1 for x in t_rec if x["tot_status"] == "win")
        t_rate = round((t_wins / len(t_rec)) * 100, 1)
        t_loss = [x for x in t_rec if x["tot_status"] == "loss"]
        over_err = sum(1 for x in t_loss if x.get("exp_tot", 5.6) >= w["tot_over_thr"])
        under_err = sum(1 for x in t_loss if x.get("exp_tot", 5.6) <= w["tot_under_thr"])
        if len(t_loss) >= 3:
            if over_err / len(t_loss) > 0.62 and w["tot_mult"] > 0.92:
                w["tot_mult"] = round(w["tot_mult"] - 0.015, 3)
                notes.append("снижен множитель голов")
            elif under_err / len(t_loss) > 0.62 and w["tot_mult"] < 1.08:
                w["tot_mult"] = round(w["tot_mult"] + 0.015, 3)
                notes.append("повышен множитель голов")
        w["tot_trained_on"], w["tot_win_rate"] = nt, t_rate
    w["last_note"] = f"v3.3 Pro • Исходы: {w['win_rate']}% ({n} игр) | Тоталы: {w['tot_win_rate']}% ({nt} игр) • " + (", ".join(notes) if notes else "веса сбалансированы")
    return w

def get_injuries():
    inj = dict()
    try:
        soup = BeautifulSoup(requests.get(CBS, headers=HDR, timeout=12).text, "html.parser")
        for sec in soup.select("div.TableBase"):
            ttl = sec.find_previous(list(("h3", "div")))
            name = ttl.get_text(strip=True) if ttl else ""
            players = list()
            for tr in sec.select("tr")[1:8]:
                c = list((td.get_text(" ", strip=True) for td in tr.select("td")))
                if len(c) >= 4:
                    p = c[0].split(" ")[-1] if len(c[0].split(" ")) > 2 else c[0]
                    players.append(f"{p} ({c[1]} - {c[3]})")
            if name and players: inj[name] = players
    except Exception: pass
    return inj

def calc_inj_penalty(inj_list, imp_map):
    pen, stars = 0.0, 0
    for item in inj_list:
        lname = item.split("(")[0].strip().split(" ")[-1].lower()
        w = imp_map.get(lname, 0.8)
        if w >= 2.5: stars += 1
        pen += w
    return min(11, round(pen)), stars
def build():
    teams = get_teams()
    p_impact, goalies, g_by_id = get_rosters()
    for ab, (sv1, sv2) in goalies.items():
        if ab in teams:
            teams[ab]["sv_pct"], teams[ab]["bk_sv_pct"] = sv1, sv2
    for t in teams.values():
        sh_pct = (t["gf_pg"] / 30.0) * 100
        t["pdo"] = round(t["sv_pct"] + sh_pct, 1)
    inj, arch, h2h_cache = get_injuries(), dict(), dict()
    if os.path.exists("data.json"):
        try:
            old = json.load(open("data.json", "r", encoding="utf-8"))
            for it in old.get("archive", list()) + old.get("matches", list()):
                arch[str(it["id"])] = it
        except Exception: pass
    force_retrain = os.environ.get("FORCE_RETRAIN", "false").lower() == "true"
    w_cfg = calibrate_weights(sorted(arch.values(), key=lambda x: x.get("start_ts", 0), reverse=True), load_weights(), force_retrain)
    json.dump(w_cfg, open("weights.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    now = datetime.now(timezone.utc)
    now_ts = int((now + timedelta(hours=3)).timestamp())
    upd = (now + timedelta(hours=3)).strftime("%d.%m.%Y %H:%M")
    d_yest = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    d_today = now.strftime("%Y-%m-%d")
    try:
        w1 = requests.get(f"{API}/schedule/{d_yest}", headers=HDR, timeout=12).json().get("gameWeek", list())
        w2 = requests.get(f"{API}/schedule/{d_today}", headers=HDR, timeout=12).json().get("gameWeek", list())
    except Exception:
        w1, w2 = list(), list()
    by_date = {w["date"]: w.get("games", list()) for w in w1 + w2}
    done_states = ["FINAL", "OFF"]
    unfinished, team_hist = dict(), dict()
    for d_k in sorted(by_date.keys()):
        for g in by_date[d_k]:
            dt_u = datetime.strptime(g["startTimeUTC"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=3)
            g_ts = int(dt_u.timestamp())
            for side, is_h in (("homeTeam", True), ("awayTeam", False)):
                ab = g[side]["abbrev"]
                team_hist.setdefault(ab, list()).append((g_ts, is_h))
                if g.get("gameState") not in done_states:
                    unfinished.setdefault(ab, list()).append(g_ts)
    active = sorted(list((d for d in by_date if d >= d_today and by_date[d])))[:3]
    matches = list()
    def_t = {"points": 0, "games": 35, "pt_pct": 50, "h_pt_pct": 50, "r_pt_pct": 50, "l10_w": 5, "gf_pg": 3.0, "ga_pg": 3.0, "h_gf": 3.0, "h_ga": 3.0, "r_gf": 3.0, "r_ga": 3.0, "l10_gf": 3.0, "l10_ga": 3.0, "pp": 20, "pk": 80, "pim_pg": 8.5, "xg": 50, "corsi": 50, "sv_pct": 90.5, "bk_sv_pct": 89.5, "pdo": 100.0, "streak": ""}
    thr = w_cfg["fav_threshold"]
    for d in sorted(by_date.keys()):
        prev_d = (datetime.strptime(d, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        prev_g = by_date.get(prev_d, list())
        for g in by_date[d]:
            gid, state = str(g["id"]), g.get("gameState", "")
            ha, aa = g["homeTeam"]["abbrev"], g["awayTeam"]["abbrev"]
            h = teams.get(ha, dict(abbr=ha, name=ha, logo="", **def_t))
            a = teams.get(aa, dict(abbr=aa, name=aa, logo="", **def_t))
            venue = g.get("venue", dict()).get("default") or (ARENAS[ha][3] if ha in ARENAS else "Домашняя арена")
            msk_dt = datetime.strptime(g["startTimeUTC"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=3)
            ts = int(msk_dt.timestamp())
            hp = next((x for x in prev_g if ha in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            ap = next((x for x in prev_g if aa in (x["homeTeam"]["abbrev"], x["awayTeam"]["abbrev"])), None)
            hb, ab_b2b = bool(hp), bool(ap)
            h_prev = [x for x in team_hist.get(ha, list()) if x[0] < ts]
            a_prev = [x for x in team_hist.get(aa, list()) if x[0] < ts]
            h_rest_d = (ts - h_prev[-1][0]) / 86400 if h_prev else 2.0
            a_rest_d = (ts - a_prev[-1][0]) / 86400 if a_prev else 2.0
            a_road_streak = sum(1 for x in a_prev[-3:] if not x[1])
            hf_km, _ = dist_km(hp["homeTeam"]["abbrev"], ha) if hb else (0, 0)
            af_km, af_tz = dist_km(ap["homeTeam"]["abbrev"], ha) if ab_b2b else dist_km(aa, ha)
            h_fat = w_cfg["home_base"] - (9 if hb else 0) - (3 if hf_km > 1200 else 0) - (2 if h_rest_d >= 3.2 else 0)
            a_fat = 21 - (9 if ab_b2b else 0) - (3 if af_km > 1500 else (1 if af_km > 700 else 0)) - (2 if af_tz >= 2 else 0) - (3 if a_road_streak >= 3 else 0) - (2 if a_rest_d >= 3.2 else 0)
            hi = next((v for k, v in inj.items() if h["name"].split(" ")[-1] in k or h["name"] in k), list())
            ai = next((v for k, v in inj.items() if a["name"].split(" ")[-1] in k or a["name"] in k), list())
            h_pen, h_stars = calc_inj_penalty(hi, p_impact.get(ha, dict()))
            a_pen, a_stars = calc_inj_penalty(ai, p_impact.get(aa, dict()))
            mins_to_start = (ts - now_ts) / 60
            confirmed, c_hsv, c_asv = (False, None, None)
            if state not in done_states and -15 <= mins_to_start <= 90:
                confirmed, c_hsv, c_asv = check_gameday_roster(gid, g_by_id)
                if mins_to_start <= 45: confirmed = True
            h_sv = c_hsv if c_hsv else (h["bk_sv_pct"] if hb else h["sv_pct"])
            a_sv = c_asv if c_asv else (a["bk_sv_pct"] if ab_b2b else a["sv_pct"])
            avg_gp = (h.get("games", 35) + a.get("games", 35)) / 2.0
            spring_k = 0.96 if avg_gp >= 64 else 1.0
            h_playoff_mot = 2 if (avg_gp >= 58 and 51.0 <= h["pt_pct"] <= 61.0) else 0
            a_playoff_mot = 2 if (avg_gp >= 58 and 51.0 <= a["pt_pct"] <= 61.0) else 0
            h2h_diff = get_h2h_edge(ha, aa, h2h_cache) if d in active else 0
            h2h_pts = max(-4, min(4, round(h2h_diff * w_cfg.get("w_h2h", 2.0))))
            rust_k = 0.94 if (h_rest_d >= 3.2 and a_rest_d >= 3.2) else 1.0
            h_att = (h["h_gf"] * 0.45 + h["l10_gf"] * 0.35 + h["gf_pg"] * 0.20) * (1 - min(0.08, h_stars * 0.035))
            a_att = (a["r_gf"] * 0.45 + a["l10_gf"] * 0.35 + a["gf_pg"] * 0.20) * (1 - min(0.08, a_stars * 0.035))
            h_def = h["h_ga"] * 0.45 + h["l10_ga"] * 0.35 + h["ga_pg"] * 0.20
            a_def = a["r_ga"] * 0.45 + a["l10_ga"] * 0.35 + a["ga_pg"] * 0.20
            h_pp_edge = (a["pim_pg"] / 8.5) * ((h["pp"] / 100.0) * (100.0 - a["pk"]) / 20.0 - 0.20) * 1.6
            a_pp_edge = (h["pim_pg"] / 8.5) * ((a["pp"] / 100.0) * (100.0 - h["pk"]) / 20.0 - 0.20) * 1.6
            l10_pace = ((h["l10_gf"] + h["l10_ga"]) + (a["l10_gf"] + a["l10_ga"])) / 2.0
            pace_k = 1.04 if l10_pace >= 6.6 else (0.96 if l10_pace <= 5.0 else 1.0)
            tm = w_cfg.get("tot_mult", 1.0)
            eh = round(((h_att + a_def) / 2 * (h["xg"] / 50) * (90.5 / max(a_sv, 87.0)) * 1.02 + h_pp_edge) * rust_k * pace_k * spring_k * tm, 2)
            ea = round(((a_att + h_def) / 2 * (a["xg"] / 50) * (90.5 / max(h_sv, 87.0)) * 0.98 + a_pp_edge) * rust_k * pace_k * spring_k * tm, 2)
            eh, ea = max(1.35, eh), max(1.35, ea)
            et = round(eh + ea, 2)
            h_pdo_adj = -2 if h["pdo"] > 103.5 else (2 if h["pdo"] < 97.0 else 0)
            a_pdo_adj = -2 if a["pdo"] > 103.5 else (2 if a["pdo"] < 97.0 else 0)
            h_strk = -3 if (h["streak"].startswith("W") and int(h["streak"][1:] or 0) >= 5) else (2 if (h["streak"].startswith("L") and int(h["streak"][1:] or 0) >= 3) else 0)
            a_strk = -3 if (a["streak"].startswith("W") and int(a["streak"][1:] or 0) >= 5) else (2 if (a["streak"].startswith("L") and int(a["streak"][1:] or 0) >= 3) else 0)
            h_gk = max(-6, min(6, round((h_sv - 90.5) * w_cfg["w_gk"])))
            a_gk = max(-6, min(6, round((a_sv - 90.5) * w_cfg["w_gk"])))
            h_loc_pct = h["h_pt_pct"] * 0.5 + h["pt_pct"] * 0.5
            a_loc_pct = a["r_pt_pct"] * 0.5 + a["pt_pct"] * 0.5
            htot = h_fat + max(6, min(25, round(h_loc_pct * 0.35) - h_pen)) + max(5, min(20, round(10 + (h["xg"] - 45) * w_cfg["w_xg"] + (h["pp"] + h["pk"] - 100) * 0.35))) + max(4, min(16, round(h["l10_w"] * w_cfg["w_form"] + 2) + h_strk + h_pdo_adj + h_playoff_mot)) + max(4, min(16, round(8 + (eh - ea) * 3) + h_gk + h2h_pts))
            atot = a_fat + max(6, min(25, round(a_loc_pct * 0.35) - a_pen)) + max(5, min(20, round(10 + (a["xg"] - 45) * w_cfg["w_xg"] + (a["pp"] + a["pk"] - 100) * 0.35))) + max(4, min(16, round(a["l10_w"] * w_cfg["w_form"] + 1) + a_strk + a_pdo_adj + a_playoff_mot)) + max(4, min(16, round(7 + (ea - eh) * 3) + a_gk - h2h_pts))
            is_prelim = any(t < ts for t in unfinished.get(ha, list()) + unfinished.get(aa, list()))
            raw_diff = htot - atot
            diff = 0 if is_prelim else raw_diff
            fav_side = "home" if raw_diff >= thr else ("away" if raw_diff <= -thr else "none")
            h_duels = sum([h_loc_pct > a_loc_pct, h["xg"] > a["xg"], eh > ea, h_fat >= a_fat])
            a_duels = sum([a_loc_pct > h_loc_pct, a["xg"] > h["xg"], ea > eh, a_fat > h_fat])
            consensus_ok = (fav_side == "home" and h_duels >= 3) or (fav_side == "away" and a_duels >= 3)
            gk_wall = (fav_side == "home" and (a_sv - h_sv) >= 1.5) or (fav_side == "away" and (h_sv - a_sv) >= 1.5)
            red_flag = (fav_side == "home" and (hb or h_stars >= 1)) or (fav_side == "away" and (ab_b2b or a_stars >= 1)) or (not consensus_ok) or gk_wall
            is_fav = (not is_prelim) and (fav_side != "none") and (not red_flag)
            fav_name = h["name"] if raw_diff > 0 else a["name"]
            if fav_side != "none" and not red_flag:
                tag = "✅ Составы подтверждены • " if confirmed else "🔄 Базовый расчет (ждем составы) • "
                base_v = f"{tag}🔥 Явный фаворит: {fav_name} (перевес +{abs(raw_diff)} б.)"
            elif fav_side != "none" and red_flag:
                base_v = f"⚠️ Осторожный фаворит: {fav_name} (+{abs(raw_diff)} б., есть риск-факторы)"
            elif abs(raw_diff) <= 5:
                base_v = "⚖️ Равные шансы команд (перевес минимальный)"
            else:
                base_v = f"📊 Небольшое преимущество: {fav_name} (+{abs(raw_diff)} б.)"
            verdict = f"⏳ Предварительный расчет (обновится после ближайшей игры) • {base_v}" if is_prelim else base_v
            if et >= w_cfg["tot_over_thr"]:
                tot_text = f"Прогноз xG-тотала: {et} → 🔥 Уверенный ТБ 5.5"
            elif et <= w_cfg["tot_under_thr"]:
                tot_text = f"Прогноз xG-тотала: {et} → ❄️ Уверенный ТМ 5.5"
            else:
                tot_text = f"Прогноз xG-тотала: {et} → ⚖️ Пограничный тотал (без ставки)"
            exp_score = f"{round(eh)} : {round(ea)}"
            h_log = f"({h_fat}/25)" + (" B2B" if hb else "") + (f" перелет {hf_km} км" if hf_km > 0 else "")
            a_log = f"({a_fat}/25)" + (" B2B" if ab_b2b else "") + (f" перелет {af_km} км поясов: {af_tz}ч" if af_km > 0 else "")
            item = {
                "id": gid, "start_ts": ts, "date_msk": msk_dt.strftime("%d.%m"),
                "time_msk": msk_dt.strftime("%d.%m %H:%M МСК"), "venue": venue,
                "preliminary": is_prelim, "confirmed": confirmed, "is_fav": is_fav,
                "verdict": verdict, "tot_text": tot_text, "exp_score": exp_score, "exp_tot": et,
                "log_text": f"{h_log} | {a_log}", "home": h, "away": a,
                "h_inj": hi, "a_inj": ai, "h_tot": htot, "a_tot": atot,
                "diff": diff, "raw_diff": raw_diff
            }
            if state in done_states:
                hs = g.get("homeTeam", dict()).get("score", 0)
                as_ = g.get("awayTeam", dict()).get("score", 0)
                base = arch.get(gid, item)
                base["real_score"] = f"{hs} : {as_}"
                base["verdict"] = base.get("verdict", base_v)
                base["exp_score"] = base.get("exp_score", exp_score)
                e_t = base.get("exp_tot", et)
                base["exp_tot"] = e_t
                d_check = base.get("raw_diff", base.get("diff", raw_diff))
                fav = "home" if (d_check >= thr and base.get("is_fav", True)) else ("away" if (d_check <= -thr and base.get("is_fav", True)) else "none")
                base["status"] = "neutral" if fav == "none" else ("win" if fav == ("home" if hs > as_ else "away") else "loss")
                real_g = hs + as_
                if e_t >= w_cfg["tot_over_thr"]:
                    base["tot_status"] = "win" if real_g >= 6 else "loss"
                elif e_t <= w_cfg["tot_under_thr"]:
                    base["tot_status"] = "win" if real_g <= 5 else "loss"
                else:
                    base["tot_status"] = "neutral"
                arch[gid] = base
            elif d in active:
                matches.append(item)
                if gid not in arch or state not in ("LIVE", "CRIT"): arch[gid] = item
    matches.sort(key=lambda x: x["start_ts"])
    all_fin = sorted(list((v for v in arch.values() if v.get("real_score"))), key=lambda x: x.get("start_ts", 0), reverse=True)
    out = {"updated_msk": upd, "model_info": w_cfg["last_note"], "standings": list(teams.values()), "matches": matches, "archive": all_fin[:1500]}
    json.dump(out, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

build()
