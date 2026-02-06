import numpy
import json
import requests
import os
import traceback
from requests.auth import HTTPBasicAuth

# --- DATA FETCHING & PARSING ---

def call_api(url, username, password):
    print(f"[DEBUG] Requesting URL: {url}")
    try:
        response = requests.get(url, auth=HTTPBasicAuth(username, password))
        if response.status_code == 200:
            return response.json()
        else:
            print(f"[DEBUG] API Error Response: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"[DEBUG] Connection Exception: {e}")
    return None

def get_event_data(event_id, season_year, username, password, data_dir="data"):
    print(f"\n[DEBUG] --- STARTING STATS FOR {event_id} ({season_year}) ---")
    
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)

    match_file = os.path.join(data_dir, f"data_{event_id}_matches.json")
    score_file = os.path.join(data_dir, f"data_{event_id}_scores.json")
    teams_file = os.path.join(data_dir, f"data_{event_id}_teams.json")
    rank_file  = os.path.join(data_dir, f"data_{event_id}_rankings.json")

    # 1. FETCH DATA
    if not os.path.exists(match_file):
        print("[DEBUG] Downloading Matches...")
        data = call_api(f"https://ftc-api.firstinspires.org/v2.0/{season_year}/matches/{event_id}/", username, password)
        if data:
            with open(match_file, 'w') as f:
                json.dump(data, f)
            
    if not os.path.exists(score_file):
        print("[DEBUG] Downloading Scores...")
        data = call_api(f"https://ftc-api.firstinspires.org/v2.0/{season_year}/scores/{event_id}/QUALIFICATION", username, password)
        if data:
            with open(score_file, 'w') as f:
                json.dump(data, f)

    if not os.path.exists(teams_file):
        print("[DEBUG] Downloading Team List...")
        data = call_api(f"https://ftc-api.firstinspires.org/v2.0/{season_year}/teams?eventCode={event_id}", username, password)
        if data:
            with open(teams_file, 'w') as f:
                json.dump(data, f)
        
    if not os.path.exists(rank_file):
        print("[DEBUG] Downloading Rankings...")
        data = call_api(f"https://ftc-api.firstinspires.org/v2.0/{season_year}/rankings/{event_id}", username, password)
        if data:
            with open(rank_file, 'w') as f:
                json.dump(data, f)

    # 2. LOAD DATA
    try:
        with open(match_file, 'r') as f: match_data = json.load(f)
        with open(score_file, 'r') as f: score_data = json.load(f)
    except FileNotFoundError:
        print("[DEBUG] Critical: Match or Score file missing.")
        return []

    team_name_map = {}
    if os.path.exists(teams_file):
        with open(teams_file, 'r') as f:
            t_data = json.load(f)
            if "teams" in t_data:
                for t in t_data["teams"]:
                    team_name_map[str(t["teamNumber"])] = t["nameShort"]

    team_rank_map = {}
    if os.path.exists(rank_file):
        with open(rank_file, 'r') as f:
            try:
                r_data = json.load(f)
                rank_list = r_data.get("Rankings") or r_data.get("rankings")
                if rank_list:
                    for r in rank_list:
                        team_rank_map[str(r["teamNumber"])] = {
                            "rank": r["rank"],
                            "rp": r.get("sortOrder1", 0)
                        }
            except Exception as e:
                print(f"[DEBUG] Error reading rank file: {e}")

    # 3. PARSE MATCHES
    matches = []
    teams = {} 
    
    raw_matches = match_data.get("matches", [])
    match_num = 1
    
    for m in raw_matches:
        if m["tournamentLevel"] == "QUALIFICATION":
            r1, r2, b1, b2 = 0,0,0,0
            try:
                for t in m["teams"]:
                    if t["station"] == "Red1": r1 = t["teamNumber"]
                    elif t["station"] == "Red2": r2 = t["teamNumber"]
                    elif t["station"] == "Blue1": b1 = t["teamNumber"]
                    elif t["station"] == "Blue2": b2 = t["teamNumber"]
                    teams[t["teamNumber"]] = True 
                
                matches.append({
                    "num": match_num,
                    "red": {"teams": [r1, r2], "score": 0, "auto": 0, "teleop": 0, "ascent": 0, "auto_pat": 0, "tele_pat": 0, "cnt_auto": 0, "cnt_tele": 0, "rp": [0,0,0]},
                    "blue": {"teams": [b1, b2], "score": 0, "auto": 0, "teleop": 0, "ascent": 0, "auto_pat": 0, "tele_pat": 0, "cnt_auto": 0, "cnt_tele": 0, "rp": [0,0,0]}
                })
                match_num += 1
            except KeyError:
                pass

    if len(matches) == 0:
        return []

    # 4. ADD DETAILED SCORES
    match_map = {m["num"]: m for m in matches}
    
    keys_printed = False
    
    if "matchScores" in score_data:
        for i, entry in enumerate(score_data["matchScores"]):
            mn = entry["matchNumber"]
            if mn in match_map:
                cur = match_map[mn]
                for all_dat in entry["alliances"]:
                    
                    # --- DEBUGGING BLOCK: PRINT KEYS ONCE ---
                    if not keys_printed:
                        print("\n[DEBUG] --- AVAILABLE SCORE KEYS ---")
                        print(json.dumps(list(all_dat.keys()), indent=4))
                        print("[DEBUG] ------------------------------\n")
                        keys_printed = True
                    # ----------------------------------------

                    target = cur["blue"] if all_dat["alliance"] == "Blue" else cur["red"]
                    
                    auto_pts = all_dat.get("autoPoints", 0)
                    tele_pts = all_dat.get("teleopPoints", 0)
                    
                    target["auto"] = auto_pts
                    target["teleop"] = tele_pts
                    target["score"] = auto_pts + tele_pts
                    target["ascent"] = all_dat.get("teleopBasePoints", 0)
                    
                    # --- TRYING TO FIND PATTERNS ---
                    target["auto_pat"] = all_dat.get("autoPatternPoints", 0) 
                    if target["auto_pat"] == 0: 
                        target["auto_pat"] = all_dat.get("autoPatternScore", 0)

                    target["tele_pat"] = all_dat.get("teleopPatternPoints", 0)
                    if target["tele_pat"] == 0:
                        target["tele_pat"] = all_dat.get("teleopPatternScore", 0)

                    target["cnt_auto"] = all_dat.get("autoClassifiedArtifacts", 0) + all_dat.get("autoOverflowArtifacts", 0)
                    target["cnt_tele"] = (all_dat.get("teleopClassifiedArtifacts", 0) + all_dat.get("teleopOverflowArtifacts", 0) + all_dat.get("teleopDepotArtifacts", 0))
                    
                    target["rp"][0] = 1.0 if all_dat.get("movementRP", False) else 0.0
                    target["rp"][1] = 1.0 if all_dat.get("goalRP", False) else 0.0
                    target["rp"][2] = 1.0 if all_dat.get("patternRP", False) else 0.0

    # 5. OPR CALCULATION
    teams_list = sorted(list(teams.keys()))
    
    M = []
    Stats = {k: [] for k in ["Score", "Auto", "Teleop", "Ascent", "AutoPat", "TelePat", "AutoCnt", "TeleCnt", "RP_M", "RP_G", "RP_P"]}

    for m in matches:
        for side in ["red", "blue"]:
            alliance = m[side]
            row = [1 if t in alliance["teams"] else 0 for t in teams_list]
            M.append(row)
            Stats["Score"].append(alliance["score"])
            Stats["Auto"].append(alliance["auto"])
            Stats["Teleop"].append(alliance["teleop"])
            Stats["Ascent"].append(alliance["ascent"])
            Stats["AutoPat"].append(alliance["auto_pat"])
            Stats["TelePat"].append(alliance["tele_pat"])
            Stats["AutoCnt"].append(alliance["cnt_auto"])
            Stats["TeleCnt"].append(alliance["cnt_tele"])
            Stats["RP_M"].append(alliance["rp"][0])
            Stats["RP_G"].append(alliance["rp"][1])
            Stats["RP_P"].append(alliance["rp"][2])

    results = {}
    try:
        M_np = numpy.matrix(M)
        if M_np.shape[0] == 0: return []
            
        pinv = numpy.linalg.pinv(M_np)
        def solve(vec): return numpy.matmul(pinv, numpy.matrix(vec).T)

        oprs = solve(Stats["Score"])
        autos = solve(Stats["Auto"])
        teles = solve(Stats["Teleop"])
        ascents = solve(Stats["Ascent"])
        apats = solve(Stats["AutoPat"])
        tpats = solve(Stats["TelePat"])
        a_cnts = solve(Stats["AutoCnt"])
        t_cnts = solve(Stats["TeleCnt"])
        rp_m = solve(Stats["RP_M"])
        rp_g = solve(Stats["RP_G"])
        rp_p = solve(Stats["RP_P"])

        for i, team in enumerate(teams_list):
            t_str = str(team)
            rank_data = team_rank_map.get(t_str, {"rank": 0, "rp": 0})
            
            results[t_str] = {
                "team_num": team,
                "name": team_name_map.get(t_str, f"Team {team}"),
                "rank": rank_data["rank"], 
                "official_rp": rank_data["rp"],
                "opr": round(float(oprs[i]), 2),
                "auto_opr": round(float(autos[i]), 2),
                "tele_opr": round(float(teles[i]), 2),
                "ascent": round(float(ascents[i]), 2),
                "auto_pat": round(float(apats[i]), 2),
                "tele_pat": round(float(tpats[i]), 2),
                "auto_cnt": round(float(a_cnts[i]), 2),
                "tele_cnt": round(float(t_cnts[i]), 2),
                "rp_move": round(float(rp_m[i]), 2),
                "rp_goal": round(float(rp_g[i]), 2),
                "rp_patt": round(float(rp_p[i]), 2),
            }
    except Exception as e:
        print(f"[DEBUG] Math Error: {e}")
        traceback.print_exc()
        return []

    return results