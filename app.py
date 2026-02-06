from flask import Flask, render_template, request, redirect, url_for
import json
import os
import requests
import ftc_stats  # Make sure your updated ftc_stats.py is in the same folder

app = Flask(__name__)

try:
    import config
    USERNAME = config.USERNAME
    PASSWORD = config.PASSWORD
    SEASON_YEAR = config.SEASON_YEAR
except ImportError:
    # Fallback values (not recommended for public repos)
    USERNAME = "..."
    PASSWORD = "..."
    SEASON_YEAR = "2025"
    
DATA_DIR = "data"

if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# --- HELPER FUNCTIONS ---

def get_file_path(event_id, file_type):
    safe_name = file_type.replace("/", "_").replace("?", "_").replace("=", "_")
    return os.path.join(DATA_DIR, f"data_{event_id}_{safe_name}.json")

def load_json_safe(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r') as f:
                return json.load(f)
        except Exception:
            return None
    return None

def save_json(filepath, data):
    try:
        with open(filepath, 'w') as f:
            json.dump(data, f)
    except Exception as e:
        print(f"[ERROR] Error saving JSON to {filepath}: {e}")

def get_auth_headers():
    import base64
    credentials = f"{USERNAME}:{PASSWORD}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()
    return {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/json"
    }

def fetch_api_data(event_id, endpoint):
    url = f"http://ftc-api.firstinspires.org/v2.0/{SEASON_YEAR}/{endpoint}"
    cache_file = get_file_path(event_id, endpoint)
    
    data = load_json_safe(cache_file)
    if data:
        return data

    try:
        print(f"[API] Fetching: {url}")
        response = requests.get(url, headers=get_auth_headers(), timeout=10)
        if response.status_code == 200:
            data = response.json()
            save_json(cache_file, data)
            return data
        else:
            print(f"[API] Error {response.status_code}: {response.text[:100]}")
    except Exception as e:
        print(f"[API] Request Exception: {e}")
    
    return None

def get_notes_file(event_id):
    return os.path.join(DATA_DIR, f"notes_{event_id}.json")

def load_notes(event_id):
    filename = get_notes_file(event_id)
    if os.path.exists(filename):
        try:
            with open(filename, 'r') as f: return json.load(f)
        except: return {}
    return {}

def save_notes(event_id, notes):
    filename = get_notes_file(event_id)
    with open(filename, 'w') as f:
        json.dump(notes, f)

# --- ADVANCEMENT LOGIC ---

def calculate_advancement_points(event_id, teams_stats):
    print(f"\n--- CALC ADVANCEMENT: {event_id} ---")
    
    awards_data = fetch_api_data(event_id, f"awards/{event_id}")
    alliances_data = fetch_api_data(event_id, f"alliances/{event_id}")
    playoff_data = fetch_api_data(event_id, f"matches/{event_id}?tournamentLevel=PLAYOFF")
    
    # Init Map
    sorted_teams = sorted([t for t in teams_stats.values() if t['rank'] > 0], key=lambda x: x['rank'])
    N = len(sorted_teams)
    
    team_ap_map = {}
    for team_num, data in teams_stats.items():
        team_ap_map[team_num] = {
            "team_num": team_num,
            "name": data.get('name', ''),
            "rank": data.get('rank', 0),
            "qual_pts": 0.0,
            "alliance_pts": 0,
            "playoff_pts": 0,
            "award_pts": 0,
            "total_ap": 0.0,
            "highest_award": "-",
            "alliance_num": None 
        }
        
        # A. Qual Points
        rank = data.get('rank', 0)
        if rank > 0:
            if N > 1:
                team_ap_map[team_num]["qual_pts"] = round(16 - (14 * ((rank - 1) / (N - 1))), 2)
            else:
                team_ap_map[team_num]["qual_pts"] = 16.0

    # B. Alliance Points
    active_alliance_nums = []
    alliance_seeds = {} 

    if alliances_data and "alliances" in alliances_data:
        for alliance in alliances_data["alliances"]:
            num = alliance.get("number")
            if num is None: continue
            active_alliance_nums.append(num)
            
            members = []
            if alliance.get("captain"): members.append(alliance.get("captain"))
            for key in ['round1', 'round2', 'round3']:
                if alliance.get(key): members.append(alliance.get(key))
            if alliance.get("backup"): members.append(alliance.get("backup"))
            
            rounds_list = alliance.get("rounds")
            if rounds_list and isinstance(rounds_list, list):
                for r in rounds_list:
                    if r not in members: members.append(r)

            pts = 21 - num
            for m in members:
                t_id = m.get("teamNumber") if isinstance(m, dict) else m
                t_str = str(t_id)
                if t_str in team_ap_map:
                    team_ap_map[t_str]["alliance_pts"] = pts
                    team_ap_map[t_str]["alliance_num"] = num
                    alliance_seeds[t_str] = num

    # C. Playoff Points
    winner_seed = None
    finalist_seed = None
    
    if awards_data and "awards" in awards_data:
        for award in awards_data["awards"]:
            a_name = award.get("name", "")
            t_ids = []
            direct_id = award.get("teamNumber")
            if direct_id: t_ids.append(direct_id)
            
            recipients = award.get("recipients", [])
            if recipients:
                for r in recipients:
                    rid = r.get("teamNumber") or r.get("teamId")
                    if rid: t_ids.append(rid)
            
            if "Winning Alliance" in a_name:
                for tid in t_ids:
                    t_str = str(tid)
                    if t_str in team_ap_map:
                        team_ap_map[t_str]["playoff_pts"] = 40
                        winner_seed = team_ap_map[t_str]["alliance_num"]
            elif "Finalist Alliance" in a_name:
                for tid in t_ids:
                    t_str = str(tid)
                    if t_str in team_ap_map:
                        team_ap_map[t_str]["playoff_pts"] = 20
                        finalist_seed = team_ap_map[t_str]["alliance_num"]

    if (winner_seed is None or finalist_seed is None) and playoff_data and "matches" in playoff_data:
        progress = {num: {"wins": 0, "losses": 0, "played": 0} for num in active_alliance_nums}
        
        for m in playoff_data["matches"]:
            red_num = m.get("redAlliance", {}).get("number")
            blue_num = m.get("blueAlliance", {}).get("number")
            
            if red_num is None or blue_num is None:
                for t in m.get("teams", []):
                    t_str = str(t.get("teamNumber"))
                    if t_str in alliance_seeds:
                        seed = alliance_seeds[t_str]
                        if "Red" in t.get("station", "") and red_num is None: red_num = seed
                        if "Blue" in t.get("station", "") and blue_num is None: blue_num = seed

            winner = m.get("winningAlliance")
            if not winner:
                r = m.get("scoreRedFinal", 0)
                b = m.get("scoreBlueFinal", 0)
                if r > b: winner = "red"
                elif b > r: winner = "blue"

            if red_num in progress: progress[red_num]["played"] += 1
            if blue_num in progress: progress[blue_num]["played"] += 1

            if winner == "red" and red_num in progress:
                progress[red_num]["wins"] += 1
                if blue_num in progress: progress[blue_num]["losses"] += 1
            elif winner == "blue" and blue_num in progress:
                progress[blue_num]["wins"] += 1
                if red_num in progress: progress[red_num]["losses"] += 1

        ranked = []
        for num, stats in progress.items():
            if stats["played"] > 0:
                ranked.append((num, stats["wins"], stats["losses"]))
        
        ranked.sort(key=lambda x: (-x[1], x[2]))

        if len(ranked) >= 1 and winner_seed is None:
            winner_seed = ranked[0][0]
            for t_str, s in alliance_seeds.items():
                if s == winner_seed: team_ap_map[t_str]["playoff_pts"] = 40
        
        if len(ranked) >= 2 and finalist_seed is None:
            finalist_seed = ranked[1][0]
            for t_str, s in alliance_seeds.items():
                if s == finalist_seed: team_ap_map[t_str]["playoff_pts"] = 20

    remaining = [s for s in active_alliance_nums if s != winner_seed and s != finalist_seed]
    remaining.sort()
    
    if len(remaining) > 0:
        seed_3rd = remaining[0]
        for t_str, data in team_ap_map.items():
            if data["alliance_num"] == seed_3rd: 
                if data["playoff_pts"] < 10: data["playoff_pts"] = 10
    if len(remaining) > 1:
        seed_4th = remaining[1]
        for t_str, data in team_ap_map.items():
            if data["alliance_num"] == seed_4th: 
                if data["playoff_pts"] < 5: data["playoff_pts"] = 5

    # D. Award Points
    award_found_count = 0
    award_table = {
        "Inspire": {1:60, 2:30, 3:15},
        "Think": {1:12, 2:6, 3:3}, "Connect": {1:12, 2:6, 3:3},
        "Innovate": {1:12, 2:6, 3:3}, "Control": {1:12, 2:6, 3:3},
        "Motivate": {1:12, 2:6, 3:3}, "Design": {1:12, 2:6, 3:3},
        "Judges": {1:12, 2:6, 3:3}, "Compass": {1:12, 2:6, 3:3},
        "Reach": {1:12, 2:6, 3:3},
        "Sustain": {1:12, 2:6, 3:3},
        "Dean": {1:100}
    }
    
    if awards_data and "awards" in awards_data:
        for award in awards_data["awards"]:
            a_name = award.get("name", "")
            t_ids = []
            direct_id = award.get("teamNumber")
            if direct_id: t_ids.append(direct_id)
            
            recipients = award.get("recipients", [])
            if recipients:
                for r in recipients:
                    rid = r.get("teamNumber") or r.get("teamId")
                    if rid: t_ids.append(rid)
            
            if not t_ids: continue 
            
            award_found_count += 1
            if "Alliance" in a_name: continue
            
            atype = None
            for k in award_table:
                if k.lower() in a_name.lower():
                    atype = k
                    break
            
            if atype:
                place = 1
                if "2" in a_name or "Finalist" in a_name or "2nd" in a_name: place = 2
                if "3" in a_name or "3rd" in a_name: place = 3
                
                pts = award_table[atype].get(place, 0)
                
                for tid in t_ids:
                    t_str = str(tid)
                    if t_str in team_ap_map:
                        if pts > team_ap_map[t_str]["award_pts"]:
                            team_ap_map[t_str]["award_pts"] = pts
                            team_ap_map[t_str]["highest_award"] = a_name

    # E. Totals
    results = []
    for t in team_ap_map.values():
        t["total_ap"] = t["qual_pts"] + t["alliance_pts"] + t["playoff_pts"] + t["award_pts"]
        results.append(t)
    
    awards_posted = (award_found_count > 0)
    return sorted(results, key=lambda x: x["total_ap"], reverse=True), awards_posted

# --- ROUTES ---

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        event_code = request.form.get('event_code').strip().upper()
        if event_code:
            return redirect(url_for('view_event', event_id=event_code))
    return render_template('home.html')

@app.route('/event/<event_id>')
def view_event(event_id):
    stats_dict = ftc_stats.get_event_data(event_id, SEASON_YEAR, USERNAME, PASSWORD, DATA_DIR)
    notes = load_notes(event_id)
    team_list = []
    if stats_dict:
        for t_id, data in stats_dict.items():
            data['note'] = notes.get(t_id, "")
            team_list.append(data)
    return render_template('event.html', teams=team_list, event=event_id)

@app.route('/event/<event_id>/advancement')
def view_advancement(event_id):
    stats_dict = ftc_stats.get_event_data(event_id, SEASON_YEAR, USERNAME, PASSWORD, DATA_DIR)
    
    if not stats_dict:
        return render_template('advancement.html', teams=[], event=event_id, error="No stats data found.")

    advancement_list, awards_posted = calculate_advancement_points(event_id, stats_dict)
    
    return render_template('advancement.html', 
                           teams=advancement_list, 
                           event=event_id, 
                           awards_posted=awards_posted)

@app.route('/event/<event_id>/update_note', methods=['POST'])
def update_note(event_id):
    team_num = request.form.get('team_num')
    new_note = request.form.get('note_text')
    notes = load_notes(event_id)
    notes[team_num] = new_note
    save_notes(event_id, notes)
    return redirect(url_for('view_event', event_id=event_id))

@app.route('/event/<event_id>/refresh')
def refresh_data(event_id):
    for f in os.listdir(DATA_DIR):
        if f.startswith(f"data_{event_id}"):
            try: os.remove(os.path.join(DATA_DIR, f))
            except: pass
    return redirect(url_for('view_event', event_id=event_id))

if __name__ == '__main__':
    app.run(debug=True, port=5000)