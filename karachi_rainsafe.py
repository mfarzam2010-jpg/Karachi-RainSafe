import os
import json
import threading
import time
import requests
from flask import Flask, render_template_string, request, jsonify, session, redirect
from datetime import datetime
from urllib.parse import quote
import xml.etree.ElementTree as ET

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "rainsafe_karachi_2026_secret")

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "karachi2026")

AREAS = [
    {"name":"Saddar","zone":"South","threshold":80,"issue":"Drain overflow","risk":"HIGH RISK"},
    {"name":"Lyari","zone":"South","threshold":90,"issue":"River flooding","risk":"HIGH RISK"},
    {"name":"Kharadar","zone":"South","threshold":75,"issue":"Sea water","risk":"MEDIUM RISK"},
    {"name":"Jamshed Town","zone":"South","threshold":70,"issue":"Poor drainage","risk":"MEDIUM RISK"},
    {"name":"Garden","zone":"South","threshold":65,"issue":"Low lying","risk":"LOW RISK"},
    {"name":"Clifton","zone":"South","threshold":50,"issue":"Coastal surge","risk":"NO RISK"},
    {"name":"DHA Phase 1-8","zone":"South","threshold":45,"issue":"Pump failure","risk":"NO RISK"},
    {"name":"Clifton Block 1-9","zone":"South","threshold":40,"issue":"Beach erosion","risk":"NO RISK"},
    {"name":"Gulshan-e-Iqbal","zone":"East","threshold":70,"issue":"Storm drain","risk":"MEDIUM RISK"},
    {"name":"Gulistan-e-Johar","zone":"East","threshold":75,"issue":"Nullah overflow","risk":"MEDIUM RISK"},
    {"name":"PECHS","zone":"East","threshold":60,"issue":"Waterlogging","risk":"LOW RISK"},
    {"name":"Tariq Road","zone":"East","threshold":55,"issue":"Commercial flood","risk":"LOW RISK"},
    {"name":"North Karachi","zone":"East","threshold":65,"issue":"Industrial waste","risk":"LOW RISK"},
    {"name":"Model Colony","zone":"East","threshold":50,"issue":"Road damage","risk":"NO RISK"},
    {"name":"F.B. Area","zone":"East","threshold":55,"issue":"Sewer backup","risk":"LOW RISK"},
    {"name":"Gulberg","zone":"East","threshold":45,"issue":"Urban runoff","risk":"NO RISK"},
    {"name":"Orangi Town","zone":"West","threshold":85,"issue":"Nullah burst","risk":"HIGH RISK"},
    {"name":"Baldia Town","zone":"West","threshold":80,"issue":"Industrial zone","risk":"HIGH RISK"},
    {"name":"SITE Area","zone":"West","threshold":70,"issue":"Factory drain","risk":"MEDIUM RISK"},
    {"name":"New Karachi","zone":"West","threshold":60,"issue":"Military area","risk":"LOW RISK"},
    {"name":"Gulshan-e-Maymar","zone":"West","threshold":75,"issue":"Remote flood","risk":"MEDIUM RISK"},
    {"name":"Korangi","zone":"West","threshold":65,"issue":"Airport path","risk":"LOW RISK"},
    {"name":"Landhi","zone":"West","threshold":70,"issue":"Industrial waste","risk":"MEDIUM RISK"},
    {"name":"Malir","zone":"West","threshold":60,"issue":"Rural flooding","risk":"LOW RISK"},
    {"name":"Shah Faisal","zone":"West","threshold":55,"issue":"Colony drain","risk":"LOW RISK"},
    {"name":"Saddar Central","zone":"Central","threshold":85,"issue":"Business district","risk":"HIGH RISK"},
    {"name":"Bohri Bazar","zone":"Central","threshold":80,"issue":"Market flood","risk":"HIGH RISK"},
    {"name":"Akhtarabad","zone":"Central","threshold":75,"issue":"Old city drain","risk":"MEDIUM RISK"},
    {"name":"Johar Bazaar","zone":"Central","threshold":70,"issue":"Heritage area","risk":"MEDIUM RISK"},
    {"name":"Sakhi Hasan","zone":"Central","threshold":65,"issue":"Residential","risk":"LOW RISK"},
    {"name":"Karimabad","zone":"Central","threshold":60,"issue":"Narrow streets","risk":"LOW RISK"},
    {"name":"Nazimabad","zone":"Central","threshold":55,"issue":"Community drain","risk":"LOW RISK"},
    {"name":"Liaquatabad","zone":"Central","threshold":60,"issue":"Dense area","risk":"LOW RISK"},
    {"name":"Federal B Area","zone":"Central","threshold":50,"issue":"Govt offices","risk":"NO RISK"},
    {"name":"Gulshan-e-Hadeed","zone":"Central","threshold":45,"issue":"Suburban","risk":"NO RISK"},
    {"name":"Asghar Mall","zone":"Central","threshold":55,"issue":"Housing scheme","risk":"LOW RISK"},
]


# Illustrative demo conditions (not verified live incidents).
AREA_CONDITIONS = {
    "Saddar": "Manhole cover missing",
    "Lyari": "Damaged road, drainage blockage",
    "Kharadar": "Sewerage overflow",
    "Jamshed Town": "Road damage",
    "Garden": "Blocked storm drain",
    "Clifton": "All OK, no problem",
    "DHA Phase 1-8": "Waterlogging near roadside",
    "Clifton Block 1-9": "All OK, no problem",
    "Gulshan-e-Iqbal": "Manhole cover missing",
    "Gulistan-e-Johar": "Drainage blockage",
    "PECHS": "Road damage, sewerage issue",
    "Tariq Road": "Traffic congestion",
    "North Karachi": "Blocked sewer line",
    "Model Colony": "Damaged road",
    "F.B. Area": "Manhole cover missing",
    "Gulberg": "All OK, no problem",
    "Orangi Town": "Open manhole, damaged road",
    "Baldia Town": "Drainage blockage",
    "SITE Area": "Road damage, sewerage overflow",
    "New Karachi": "Waterlogging",
    "Gulshan-e-Maymar": "Blocked storm drain",
    "Korangi": "Traffic congestion, road damage",
    "Landhi": "Sewerage overflow",
    "Malir": "All OK, no problem",
    "Shah Faisal": "Manhole cover missing",
    "Saddar Central": "Damaged footpath, open manhole",
    "Bohri Bazar": "Drainage blockage",
    "Akhtarabad": "Road damage",
    "Johar Bazaar": "Sewerage issue",
    "Sakhi Hasan": "All OK, no problem",
    "Karimabad": "Manhole cover missing",
    "Nazimabad": "Blocked drain",
    "Liaquatabad": "Road damage, sewerage overflow",
    "Federal B Area": "Waterlogging",
    "Gulshan-e-Hadeed": "All OK, no problem",
    "Asghar Mall": "Damaged road",
}
for _area in AREAS:
    _area["condition"] = AREA_CONDITIONS.get(_area["name"], "All OK, no problem")
    _area["live_status"] = ""
    _area["news_title"] = ""
    _area["news_link"] = ""
    _area["news_time"] = ""


REPORTS = []
ALERTS = []
ALERT_COUNTER = 0
WEATHER_DATA = {"rain": 0, "time": "N/A"}
LAST_UPDATE = "Loading..."
SIMULATED_RAIN = None
NEWS_LAST_UPDATE = "Not checked yet"

def get_risk_color(risk):
    colors = {"NO RISK": "#22c55e", "LOW RISK": "#eab308", "MEDIUM RISK": "#f97316", "HIGH RISK": "#ef4444"}
    return colors.get(risk, "#22c55e")

def fetch_weather():
    global WEATHER_DATA, LAST_UPDATE
    try:
        url = "https://api.open-meteo.com/v1/forecast?latitude=24.8607&longitude=67.0011&hourly=precipitation&current=precipitation"
        res = requests.get(url, timeout=10)
        data = res.json()
        rain_val = data.get("current", {}).get("precipitation", 0)
        WEATHER_DATA = {"rain": rain_val, "time": datetime.now().strftime("%I:%M %p")}
        LAST_UPDATE = datetime.now().strftime("%I:%M %p")
    except Exception as e:
        WEATHER_DATA = {"rain": 0, "time": "N/A"}
        LAST_UPDATE = "API Error"

def effective_rain():
    """Use simulator rainfall when enabled; otherwise use live weather."""
    return SIMULATED_RAIN if SIMULATED_RAIN is not None else WEATHER_DATA.get("rain", 0)


def fetch_area_news():
    """Kept as a no-op: this prototype doesn't poll any external news source.
    Importantly, this must NOT touch area['live_status'], otherwise it would
    silently wipe out admin-approved status messages every 15 minutes."""
    global NEWS_LAST_UPDATE
    NEWS_LAST_UPDATE = "Demo data"

# Educational susceptibility tiers based on published Karachi flood-hotspot studies.
# These are NOT street-level engineering capacities or official warning thresholds.
VERY_HIGH_RISK_AREAS = {
    "Saddar", "Lyari", "Kharadar", "Saddar Central", "Bohri Bazar",
    "Gulshan-e-Iqbal", "Gulistan-e-Johar", "Orangi Town", "Liaquatabad",
    "SITE Area"
}
HIGH_RISK_AREAS = {
    "Jamshed Town", "Garden", "PECHS", "Tariq Road", "F.B. Area",
    "Baldia Town", "Korangi", "Landhi", "Malir", "Shah Faisal",
    "Akhtarabad", "Johar Bazaar", "Karimabad", "Nazimabad", "New Karachi"
}


def get_area_vulnerability(area):
    name = area["name"]
    if name in VERY_HIGH_RISK_AREAS:
        return "VERY HIGH"
    if name in HIGH_RISK_AREAS:
        return "HIGH"
    if area.get("threshold", 0) >= 55:
        return "MEDIUM"
    return "LOW"


def rainfall_band(rain):
    # PMD Flood Forecasting Division 24-hour rainfall intensity categories.
    if rain <= 2.4: return "Very light"
    if rain <= 7.5: return "Light"
    if rain <= 35.5: return "Moderate"
    if rain <= 64.4: return "Rather heavy"
    if rain <= 124.4: return "Heavy"
    return "Very heavy"


def compute_area_risk(area, rain):
    """Risk for ONE area at a given rainfall. Kept separate from update_risks()
    so a single area's risk can be recomputed (e.g. after a report approval)
    without touching every other area's current risk."""
    rain = max(0.0, float(rain or 0))
    vulnerability = get_area_vulnerability(area)
    if rain <= 7.5:
        return "NO RISK"
    elif vulnerability == "VERY HIGH":
        return "LOW RISK" if rain <= 35.5 else ("MEDIUM RISK" if rain <= 64.4 else "HIGH RISK")
    elif vulnerability == "HIGH":
        return "NO RISK" if rain <= 7.5 else ("LOW RISK" if rain <= 35.5 else ("MEDIUM RISK" if rain <= 124.4 else "HIGH RISK"))
    elif vulnerability == "MEDIUM":
        return "NO RISK" if rain <= 35.5 else ("LOW RISK" if rain <= 64.4 else ("MEDIUM RISK" if rain <= 124.4 else "HIGH RISK"))
    else:
        return "NO RISK" if rain <= 64.4 else ("LOW RISK" if rain <= 124.4 else "MEDIUM RISK")


def update_risks(rain=None):
    if rain is None:
        rain = effective_rain()
    rain = max(0.0, float(rain or 0))
    for area in AREAS:
        area["vulnerability"] = get_area_vulnerability(area)
        area["risk"] = compute_area_risk(area, rain)
        area["rainfall_band"] = rainfall_band(rain)

def start_weather_loop():
    while True:
        fetch_weather()
        update_risks()
        time.sleep(3600)


def start_news_loop():
    while True:
        fetch_area_news()
        time.sleep(900)

@app.route("/")
def index():
    return render_template_string(
        HTML_PAGE,
        areas=AREAS,
        reports=REPORTS,
        simulated_rain=SIMULATED_RAIN,
        news_last_update=NEWS_LAST_UPDATE,
        alerts=ALERTS,
        weather=WEATHER_DATA,
        last_update=LAST_UPDATE,
        get_risk_color=get_risk_color,
        admin_logged_in=session.get("admin", False)
    )

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    entered_password = str(data.get("password", ""))
    if entered_password.strip() == ADMIN_PASSWORD.strip():
        session["admin"] = True
        session.permanent = True
        return jsonify({"success": True})
    return jsonify({"success": False, "message": "Wrong password. For the local demo, use the configured ADMIN_PASSWORD (default: karachi2026)."})

@app.route("/api/logout")
def logout():
    session.pop("admin", None)
    return redirect("/")

@app.route("/api/alerts", methods=["POST"])
def add_alert():
    global ALERT_COUNTER
    if not session.get("admin"):
        return jsonify({"error": "Unauthorized"}), 401
    msg = request.json.get("message", "")
    if msg:
        ALERT_COUNTER += 1
        ALERTS.insert(0, {"id": ALERT_COUNTER, "msg": msg, "time": datetime.now().strftime("%I:%M %p")})
    return jsonify({"success": True})

@app.route("/api/alerts/<int:aid>", methods=["DELETE"])
def del_alert(aid):
    if not session.get("admin"):
        return jsonify({"error": "Unauthorized"}), 401
    ALERTS[:] = [a for a in ALERTS if a.get("id") != aid]
    return jsonify({"success": True})

@app.route("/api/report", methods=["POST"])
def submit_report():
    data = request.json or {}
    area_name = str(data.get("area", "")).strip()
    issue = str(data.get("issue_type", "")).strip()
    if not area_name or not issue or len(issue) > 1000:
        return jsonify({"success": False, "message": "Please select an area and describe the problem (max 1000 characters)."}), 400
    REPORTS.append({
        "id": len(REPORTS) + 1,
        "area": area_name,
        "issue": issue,
        "issue_type": issue,
        "status": "pending",
        "time": datetime.now().strftime("%d %b %Y, %I:%M %p")
    })
    return jsonify({"success": True})

@app.route("/api/simulate-rain", methods=["POST"])
def simulate_rain():
    global SIMULATED_RAIN
    try:
        value = float((request.json or {}).get("rain", 0))
        if not 0 <= value <= 150:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Rainfall must be between 0 and 150 mm."}), 400
    SIMULATED_RAIN = value
    update_risks(value)
    return jsonify({"success": True, "rain": value, "risks": {a["name"]: a["risk"] for a in AREAS}})


@app.route("/api/simulate-rain/reset", methods=["POST"])
def reset_simulation():
    global SIMULATED_RAIN
    SIMULATED_RAIN = None
    update_risks()
    return jsonify({"success": True, "rain": WEATHER_DATA.get("rain", 0)})


@app.route("/api/news/refresh", methods=["POST"])
def refresh_news():
    fetch_area_news()
    return jsonify({"success": True, "updated": NEWS_LAST_UPDATE})


@app.route("/api/area-status")
def area_status():
    return jsonify([{"name": a["name"], "status": a.get("live_status", ""),
                     "title": a.get("news_title", ""), "link": a.get("news_link", "")}
                    for a in AREAS])


@app.route("/api/admin/reports")
def admin_reports():
    if not session.get("admin"):
        return jsonify({"error": "Unauthorized"}), 401
    return jsonify(REPORTS)

@app.route("/api/admin/approve/<int:rid>", methods=["POST"])
def approve_report(rid):
    if not session.get("admin"):
        return jsonify({"error": "Unauthorized"}), 401
    for r in REPORTS:
        if r["id"] == rid:
            r["status"] = "approved"
            issue_lower = r.get("issue", "").strip().lower()
            for a in AREAS:
                if a["name"] == r["area"]:
                    if issue_lower == "all ok, no problem":
                        # Fully clear: no local problem AND no rain-driven risk either.
                        a["condition"] = "All OK, no problem"
                        a["live_status"] = "Confirmed by local people and marked as clear."
                        a["news_title"] = ""
                        a["news_link"] = ""
                        a["risk"] = "NO RISK"
                    elif issue_lower == "all ok, no problem but still raining":
                        # Local problems are cleared, but rain is still happening,
                        # so the risk must stay driven by current rainfall, not wiped to NO RISK.
                        a["condition"] = "All OK, no problem"
                        a["live_status"] = "Confirmed by local people and marked as clear, but rain is still ongoing."
                        a["news_title"] = ""
                        a["news_link"] = ""
                        rain = effective_rain()
                        a["risk"] = compute_area_risk(a, rain)
                        a["rainfall_band"] = rainfall_band(max(0.0, float(rain or 0)))
                    else:
                        current = a.get("condition", "All OK, no problem")
                        if current.lower() == "all ok, no problem":
                            a["condition"] = r["issue"]
                        elif r["issue"].lower() not in current.lower():
                            a["condition"] = current + ", " + r["issue"]
                        a["live_status"] = "Local people have confirmed this problem. Our team has been notified and is working on it."

    return jsonify({"success": True})

@app.route("/api/admin/reject/<int:rid>", methods=["POST"])
def reject_report(rid):
    if not session.get("admin"):
        return jsonify({"error": "Unauthorized"}), 401
    for r in REPORTS:
        if r["id"] == rid:
            r["status"] = "rejected"
    return jsonify({"success": True})

@app.route("/api/change-password", methods=["POST"])
def change_password():
    global ADMIN_PASSWORD
    if not session.get("admin"):
        return jsonify({"error": "Unauthorized"}), 401
    new_pass = request.json.get("new_password", "")
    if new_pass:
        ADMIN_PASSWORD = new_pass
    return jsonify({"success": True})

HTML_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Karachi RainSafe - Monsoon Alert Dashboard</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #0a0f1a; color: #e2e8f0; font-family: 'Segoe UI', system-ui, sans-serif; min-height: 100vh; overflow-x: hidden; }

.rain-container { position: fixed; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; z-index: 0; overflow: hidden; }
.raindrop { position: absolute; top: -20px; width: 2px; background: linear-gradient(transparent, rgba(59,130,246,0.6)); animation: fall linear infinite; }
@keyframes fall { 0% { transform: translateY(-20px); opacity: 0; } 10% { opacity: 1; } 90% { opacity: 1; } 100% { transform: translateY(100vh); opacity: 0; } }

.topbar { position: sticky; top: 0; z-index: 100; background: rgba(10,15,26,0.95); backdrop-filter: blur(12px); border-bottom: 1px solid rgba(59,130,246,0.2); padding: 12px 24px; display: flex; align-items: center; justify-content: space-between; }
.logo { display: flex; align-items: center; gap: 10px; font-size: 1.3rem; font-weight: 700; color: #3b82f6; }
.logo-icon { width: 32px; height: 32px; background: linear-gradient(135deg, #3b82f6, #1d4ed8); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 1rem; }
.live-dot { width: 8px; height: 8px; background: #22c55e; border-radius: 50%; animation: pulse 2s infinite; }
@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.4; } }
.topbar-right { display: flex; align-items: center; gap: 16px; font-size: 0.85rem; color: #94a3b8; }
.btn-admin { background: rgba(59,130,246,0.15); border: 1px solid rgba(59,130,246,0.3); color: #3b82f6; padding: 6px 16px; border-radius: 8px; cursor: pointer; font-size: 0.85rem; transition: all 0.2s; }
.btn-admin:hover { background: rgba(59,130,246,0.3); }

.container { position: relative; z-index: 1; max-width: 1200px; margin: 0 auto; padding: 20px; }

.alert-banner { margin-bottom: 20px; }
.alert-item { background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.3); border-radius: 10px; padding: 12px 16px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }
.alert-item .alert-msg { color: #fca5a5; font-weight: 600; }
.alert-item .alert-time { color: #64748b; font-size: 0.8rem; }
.alert-del-btn { background: rgba(239,68,68,0.2); border: none; color: #ef4444; padding: 4px 10px; border-radius: 6px; cursor: pointer; font-size: 0.75rem; }

.stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }
.stat-card { background: rgba(15,23,42,0.8); border: 1px solid rgba(51,65,85,0.5); border-radius: 12px; padding: 16px; text-align: center; }
.stat-card .stat-label { font-size: 0.75rem; color: #64748b; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 4px; }
.stat-card .stat-value { font-size: 1.8rem; font-weight: 700; }
.stat-card .stat-icon { font-size: 1.5rem; margin-bottom: 8px; }

.filter-row { display: flex; gap: 12px; margin-bottom: 20px; flex-wrap: wrap; }
.filter-row select, .filter-row input { background: rgba(15,23,42,0.8); border: 1px solid rgba(51,65,85,0.5); color: #e2e8f0; padding: 8px 14px; border-radius: 8px; font-size: 0.9rem; }
.filter-row select:focus, .filter-row input:focus { outline: none; border-color: #3b82f6; }

.zone-section { margin-bottom: 24px; }
.zone-title { font-size: 1.1rem; font-weight: 700; color: #94a3b8; margin-bottom: 12px; padding-bottom: 8px; border-bottom: 1px solid rgba(51,65,85,0.3); }
.areas-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.area-card { background: rgba(15,23,42,0.8); border: 1px solid rgba(51,65,85,0.5); border-radius: 12px; padding: 14px; transition: transform 0.2s, border-color 0.2s; cursor: pointer; }
.area-card:hover { transform: translateY(-2px); }
.area-card-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.area-name { font-weight: 600; font-size: 0.95rem; }
.risk-badge { padding: 3px 10px; border-radius: 20px; font-size: 0.7rem; font-weight: 700; text-transform: uppercase; }
.area-issue { font-size: 0.8rem; color: #64748b; margin-bottom: 6px; }
.area-bar { height: 4px; background: rgba(51,65,85,0.5); border-radius: 2px; overflow: hidden; }
.area-bar-fill { height: 100%; border-radius: 2px; transition: width 0.5s; }

.report-section { background: rgba(15,23,42,0.8); border: 1px solid rgba(51,65,85,0.5); border-radius: 12px; padding: 20px; margin-bottom: 24px; }
.report-section h3 { margin-bottom: 12px; color: #3b82f6; }
.report-form { display: flex; gap: 10px; flex-wrap: wrap; }
.report-form select, .report-form input, .report-form textarea { background: rgba(10,15,26,0.8); border: 1px solid rgba(51,65,85,0.5); color: #e2e8f0; padding: 8px 12px; border-radius: 8px; font-size: 0.9rem; flex: 1; min-width: 150px; }
.report-form textarea { min-height: 60px; resize: vertical; }
.btn-submit { background: linear-gradient(135deg, #3b82f6, #1d4ed8); border: none; color: white; padding: 8px 20px; border-radius: 8px; cursor: pointer; font-weight: 600; }
.btn-submit:hover { opacity: 0.9; }

.admin-panel { background: rgba(15,23,42,0.98); border: 1px solid rgba(59,130,246,0.3); border-radius: 16px; padding: 24px; margin-bottom: 24px; }
.admin-panel h2 { color: #3b82f6; margin-bottom: 16px; }

.modal-overlay { display:none; position:fixed; inset:0; z-index:1000; background:rgba(2,6,23,.82); backdrop-filter:blur(8px); padding:24px; overflow-y:auto; align-items:center; justify-content:center; }
.modal-overlay.open { display:flex; }
.modal-card { width:min(100%, 1050px); max-height:calc(100vh - 48px); overflow-y:auto; position:relative; box-shadow:0 25px 80px rgba(0,0,0,.55); }
.modal-close { position:sticky; top:0; float:right; z-index:5; background:#1e293b; color:#e2e8f0; border:1px solid #475569; border-radius:8px; padding:7px 12px; cursor:pointer; }
.simulator { background:rgba(15,23,42,.9); border:1px solid rgba(59,130,246,.35); border-radius:12px; padding:18px; margin-bottom:22px; }
.simulator input[type=range] { width:100%; accent-color:#3b82f6; }
.simulator-head { display:flex; justify-content:space-between; gap:12px; align-items:center; flex-wrap:wrap; }
.simulator-value { font-size:1.5rem; font-weight:800; color:#60a5fa; }
.area-live { font-size:.78rem; color:#cbd5e1; margin:8px 0; line-height:1.45; }
.area-live a { color:#60a5fa; }
.report-form select { background:rgba(10,15,26,.8); border:1px solid rgba(51,65,85,.5); color:#e2e8f0; padding:8px 12px; border-radius:8px; flex:1; min-width:180px; }
.modal-hint { color:#94a3b8; font-size:.8rem; margin-bottom:12px; }
@media(max-width:650px){.stats-row{grid-template-columns:repeat(2,1fr)}.topbar{padding:10px 12px}.container{padding:12px}.modal-overlay{padding:10px}.modal-card{max-height:calc(100vh - 20px)}}
.admin-section { margin-bottom: 20px; }
.admin-section h4 { color: #94a3b8; margin-bottom: 10px; font-size: 0.9rem; }
.admin-input-row { display: flex; gap: 10px; margin-bottom: 10px; }
.admin-input-row input { flex: 1; background: rgba(10,15,26,0.8); border: 1px solid rgba(51,65,85,0.5); color: #e2e8f0; padding: 8px 12px; border-radius: 8px; }
.admin-btn { background: rgba(59,130,246,0.2); border: 1px solid rgba(59,130,246,0.3); color: #3b82f6; padding: 8px 16px; border-radius: 8px; cursor: pointer; font-size: 0.85rem; }
.admin-btn:hover { background: rgba(59,130,246,0.3); }
.admin-btn-danger { background: rgba(239,68,68,0.2); border: 1px solid rgba(239,68,68,0.3); color: #ef4444; }
.admin-btn-success { background: rgba(34,197,94,0.2); border: 1px solid rgba(34,197,94,0.3); color: #22c55e; }

.login-box { max-width: 350px; margin: 0 auto; background: rgba(15,23,42,0.9); border: 1px solid rgba(59,130,246,0.3); border-radius: 16px; padding: 30px; text-align: center; }
.login-box h2 { color: #3b82f6; margin-bottom: 20px; }
.login-box input { width: 100%; background: rgba(10,15,26,0.8); border: 1px solid rgba(51,65,85,0.5); color: #e2e8f0; padding: 10px 14px; border-radius: 8px; margin-bottom: 12px; font-size: 0.95rem; }
.login-box button { width: 100%; background: linear-gradient(135deg, #3b82f6, #1d4ed8); border: none; color: white; padding: 10px; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 0.95rem; }
.pw-wrapper { position: relative; width:100%; }
.pw-wrapper input { display:block; width:100%; padding-right:48px; }
.login-box .pw-wrapper .pw-toggle { position:absolute; right:8px; top:40%; transform:translateY(-50%); width:34px !important; height:34px; padding:0; margin:0; background:transparent !important; border:0; color:#cbd5e1; cursor:pointer; font-size:1.1rem; z-index:2; box-shadow:none; }
.login-box .pw-wrapper .pw-toggle:hover { background:rgba(255,255,255,.08) !important; }

.report-item { background: rgba(10,15,26,0.6); border: 1px solid rgba(51,65,85,0.3); border-radius: 8px; padding: 10px 14px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }
.report-item .report-info { flex: 1; }
.report-item .report-area { font-weight: 600; font-size: 0.9rem; }
.report-item .report-detail { font-size: 0.8rem; color: #64748b; }
.report-item .report-status { padding: 2px 8px; border-radius: 12px; font-size: 0.7rem; font-weight: 600; }
.status-pending { background: rgba(234,179,8,0.2); color: #eab308; }
.status-approved { background: rgba(34,197,94,0.2); color: #22c55e; }
.status-rejected { background: rgba(239,68,68,0.2); color: #ef4444; }
.report-actions { display: flex; gap: 6px; }
.report-actions button { padding: 4px 10px; border-radius: 6px; border: none; cursor: pointer; font-size: 0.75rem; }

.footer { text-align: center; padding: 20px; color: #475569; font-size: 0.8rem; border-top: 1px solid rgba(51,65,85,0.3); margin-top: 20px; }
</style>
</head>
<body>

<div class="rain-container" id="rainContainer"></div>

<div class="topbar">
    <div class="logo">
        <div class="logo-icon">RS</div>
        Karachi RainSafe
    </div>
    <div class="topbar-right">
        <div style="display:flex;align-items:center;gap:6px;"><div class="live-dot"></div> LIVE</div>
        <span>Last update: {{ last_update }}</span>
        {% if admin_logged_in %}
            <button class="btn-admin" onclick="openAdmin()">Admin Dashboard</button>
            <a href="/api/logout" class="btn-admin" style="text-decoration:none;">Logout</a>
        {% else %}
            <button class="btn-admin" onclick="showLogin()">Admin</button>
        {% endif %}
    </div>
</div>

<div class="container">

    {% if alerts %}
    <div class="alert-banner">
        {% for alert in alerts %}
        <div class="alert-item">
            <div>
                <span class="alert-msg">{{ alert.msg }}</span>
                <span class="alert-time" style="margin-left:10px;">{{ alert.time }}</span>
            </div>
            {% if admin_logged_in %}
            <button class="alert-del-btn" onclick="deleteAlert({{ alert.id }})">Delete</button>
            {% endif %}
        </div>
        {% endfor %}
    </div>
    {% endif %}

    <div class="stats-row">
        <div class="stat-card">
            <div class="stat-icon" style="color:#22c55e;">&#9660;</div>
            <div class="stat-label">No Risk</div>
            <div class="stat-value" style="color:#22c55e;">{{ areas | selectattr("risk","equalto","NO RISK") | list | length }}</div>
        </div>
        <div class="stat-card">
            <div class="stat-icon" style="color:#eab308;">&#9650;</div>
            <div class="stat-label">Low Risk</div>
            <div class="stat-value" style="color:#eab308;">{{ areas | selectattr("risk","equalto","LOW RISK") | list | length }}</div>
        </div>
        <div class="stat-card">
            <div class="stat-icon" style="color:#f97316;">&#9650;&#9650;</div>
            <div class="stat-label">Medium Risk</div>
            <div class="stat-value" style="color:#f97316;">{{ areas | selectattr("risk","equalto","MEDIUM RISK") | list | length }}</div>
        </div>
        <div class="stat-card">
            <div class="stat-icon" style="color:#ef4444;">&#9760;</div>
            <div class="stat-label">High Risk</div>
            <div class="stat-value" style="color:#ef4444;">{{ areas | selectattr("risk","equalto","HIGH RISK") | list | length }}</div>
        </div>
    </div>

    <div class="simulator">
        <div class="simulator-head">
            <div><h3 style="color:#60a5fa;margin-bottom:5px;">Monsoon Rain Simulator</h3><p class="modal-hint">Slide to simulate rainfall and see how area risk levels may change. This is a scenario, not a weather forecast.</p></div>
            <div class="simulator-value"><span id="rainValue">{{ '%.1f'|format(simulated_rain if simulated_rain is not none else weather.rain) }}</span> mm</div>
        </div>
        <input id="rainSlider" type="range" min="0" max="150" step="1" value="{{ simulated_rain if simulated_rain is not none else weather.rain }}" oninput="previewRain(this.value)" onchange="applyRain(this.value)">
        <div class="simulator-head"><small>0 mm</small><small>75 mm</small><small>150 mm</small></div>
        <div class="simulator-head" style="margin-top:10px;"><small id="simMode">{% if simulated_rain is not none %}Simulation active{% else %}Using live Karachi rainfall{% endif %}</small><button class="admin-btn" onclick="resetRain()">Reset to live weather</button></div>
    </div>

    <div class="filter-row">
        <select id="riskFilter" onchange="filterAreas()">
            <option value="ALL">All Risk Levels</option>
            <option value="NO RISK">No Risk</option>
            <option value="LOW RISK">Low Risk</option>
            <option value="MEDIUM RISK">Medium Risk</option>
            <option value="HIGH RISK">High Risk</option>
        </select>
        <select id="zoneFilter" onchange="filterAreas()">
            <option value="ALL">All Zones</option>
            <option value="South">South</option>
            <option value="East">East</option>
            <option value="West">West</option>
            <option value="Central">Central</option>
        </select>
        <input type="text" id="searchBox" placeholder="Search area..." oninput="filterAreas()">
    </div>

    <div id="areasContainer">
    {% for zone in ["South","East","West","Central"] %}
        <div class="zone-section" data-zone="{{ zone }}">
            <div class="zone-title">{{ zone }} Zone</div>
            <div class="areas-grid">
                {% for area in areas if area.zone == zone %}
                <div class="area-card" data-risk="{{ area.risk }}" data-zone="{{ area.zone }}" data-name="{{ area.name | lower }}" style="border-left: 3px solid {{ get_risk_color(area.risk) }};">
                    <div class="area-card-header">
                        <span class="area-name">{{ area.name }}</span>
                        <span class="risk-badge" style="background: {{ get_risk_color(area.risk) }}22; color: {{ get_risk_color(area.risk) }};">{{ area.risk }}</span>
                    </div>
                    <div class="area-live"><strong>Area condition:</strong> {{ area.condition }}{% if area.live_status %}<br>{{ area.live_status }}{% endif %}</div>
                    <div class="area-bar">
                        <div class="area-bar-fill" style="width: {{ area.threshold }}%; background: {{ get_risk_color(area.risk) }};"></div>
                    </div>
                </div>
                {% endfor %}
            </div>
        </div>
    {% endfor %}
    </div>

    <div class="report-section">
        <h3>Report a Problem</h3>
        <div class="report-form">
            <select id="reportArea">
                <option value="">Select Area</option>
                {% for area in areas %}
                <option value="{{ area.name }}">{{ area.name }}</option>
                {% endfor %}
            </select>
            <select id="reportIssueType">
                <option value="All OK, no problem">All OK, no problem</option>
                <option value="">Select Problem</option>
                <option>Flooding / Waterlogging</option>
                <option>Traffic Jam / Road Block</option>
                <option>Sewerage Overflow</option>
                <option>Blocked Drain / Nullah</option>
                <option>Road Damage / Potholes</option>
                <option>Manhole Cover Missing</option>
                <option>Garbage Blocking Drain</option>
                <option>Electricity Pole / Wire Hazard</option>
                <option>Drinking Water Issue</option>
                <option>All OK, no problem but still raining</option>
            </select>
            <button class="btn-submit" onclick="submitReport()">Submit Report</button>
        </div>
    </div>

    {% if admin_logged_in %}
    <div class="modal-overlay" id="adminOverlay" onclick="if(event.target===this) closeAdmin()">
      <div class="admin-panel modal-card" id="adminPanel">
        <button class="modal-close" onclick="closeAdmin()">Close ✕</button>
        <h2>Admin Panel</h2>

        <div class="admin-section">
            <h4>Send Alert</h4>
            <div class="admin-input-row">
                <input type="text" id="alertMsg" placeholder="Alert message...">
                <button class="admin-btn" onclick="sendAlert()">Send Alert</button>
            </div>
        </div>

        <div class="admin-section">
            <h4>User Reports</h4>
            <div id="reportsList">Loading reports...</div>
        </div>

        <div class="admin-section">
            <h4>Change Password</h4>
            <div class="admin-input-row">
                <input type="password" id="newPassword" placeholder="New password...">
                <button class="admin-btn admin-btn-success" onclick="changePassword()">Update Password</button>
            </div>
        </div>
      </div>
    </div>
    {% endif %}

    {% if not admin_logged_in %}
    <div class="modal-overlay" id="loginOverlay" onclick="if(event.target===this) closeLogin()">
      <div class="login-box modal-card" id="loginBox">
        <button class="modal-close" onclick="closeLogin()">Close ✕</button>
        <h2>Admin Login</h2>
        <p class="modal-hint">Local demo default password: <strong>karachi2026</strong> (unless ADMIN_PASSWORD is set in your environment).</p>
        <div class="pw-wrapper">
            <input type="password" id="loginPassword" placeholder="Enter password...">
            <button class="pw-toggle" onclick="togglePw()">&#128065;</button>
        </div>
        <button onclick="doLogin()">Login</button>
        <p id="loginError" style="color:#ef4444;font-size:0.8rem;margin-top:8px;display:none;">Wrong password!</p>
      </div>
    </div>
    {% endif %}

    <div class="footer">
        Karachi RainSafe &copy; 2026 | Auto-refresh every hour | Data: Open-Meteo API
    </div>
</div>

<script>
// Rain animation
function createRain() {
    var container = document.getElementById('rainContainer');
    if (!container) return;
    for (var i = 0; i < 60; i++) {
        var drop = document.createElement('div');
        drop.className = 'raindrop';
        drop.style.left = Math.random() * 100 + '%';
        drop.style.height = (Math.random() * 15 + 8) + 'px';
        drop.style.animationDuration = (Math.random() * 1 + 0.5) + 's';
        drop.style.animationDelay = Math.random() * 3 + 's';
        drop.style.opacity = Math.random() * 0.5 + 0.2;
        container.appendChild(drop);
    }
}
createRain();

// Refresh area news status in the open dashboard without reloading the page.
function refreshAreaStatus() {
    fetch('/api/area-status').then(r => r.json()).then(items => {
        items.forEach(function(item) {
            var card = document.querySelector('.area-card[data-name="' + CSS.escape(item.name.toLowerCase()) + '"]');
            if (!card) return;
            var box = card.querySelector('.area-live');
            if (!box) return;
            box.textContent = item.status;
            if (item.title && item.link) {
                var br = document.createElement('br');
                var a = document.createElement('a');
                a.href = item.link; a.target = '_blank'; a.rel = 'noopener';
                a.textContent = 'Source: ' + item.title;
                box.appendChild(br); box.appendChild(a);
            }
        });
    }).catch(function() {});
}
// Demo area conditions are local sample data; no external news feed is polled.

function showLogin() {
    var overlay = document.getElementById('loginOverlay');
    if (overlay) overlay.classList.add('open');
}
function closeLogin() { var el = document.getElementById('loginOverlay'); if (el) el.classList.remove('open'); }
function openAdmin() { var el = document.getElementById('adminOverlay'); if (el) { el.classList.add('open'); loadReports(); } }
function closeAdmin() { var el = document.getElementById('adminOverlay'); if (el) el.classList.remove('open'); }

function togglePw() {
    var inp = document.getElementById('loginPassword');
    inp.type = inp.type === 'password' ? 'text' : 'password';
}

function doLogin() {
    var input = document.getElementById('loginPassword');
    var error = document.getElementById('loginError');
    var pw = input ? input.value : '';
    if (!pw.trim()) { error.textContent = 'Please enter the admin password.'; error.style.display = 'block'; return; }
    fetch('/api/login', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({password: pw}) })
    .then(r => r.json())
    .then(d => {
        if (d.success) { location.reload(); }
        else { error.textContent = d.message || 'Wrong password!'; error.style.display = 'block'; }
    }).catch(() => { error.textContent = 'Could not connect to the server. Restart the Python app and try again.'; error.style.display = 'block'; });
}
var loginInput = document.getElementById('loginPassword');
if (loginInput) loginInput.addEventListener('keydown', function(event) { if (event.key === 'Enter') doLogin(); });

function filterAreas() {
    var risk = document.getElementById('riskFilter').value;
    var zone = document.getElementById('zoneFilter').value;
    var search = document.getElementById('searchBox').value.toLowerCase();
    var cards = document.querySelectorAll('.area-card');
    cards.forEach(function(card) {
        var show = true;
        if (risk !== 'ALL' && card.dataset.risk !== risk) show = false;
        if (zone !== 'ALL' && card.dataset.zone !== zone) show = false;
        if (search && card.dataset.name.indexOf(search) === -1) show = false;
        card.style.display = show ? 'block' : 'none';
    });
}

function submitReport() {
    var area = document.getElementById('reportArea').value;
    var issueType = document.getElementById('reportIssueType').value;
    if (!area || !issueType) { alert('Please select an area and problem.'); return; }
    fetch('/api/report', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({area: area, issue_type: issueType}) })
    .then(r => r.json())
    .then(d => { if (d.success) { alert('Report submitted! It is now visible in the admin panel.'); document.getElementById('reportIssueType').value = ''; } else { alert(d.message || 'Could not submit report.'); } });
}
function previewRain(value) { document.getElementById('rainValue').textContent = Number(value).toFixed(1); }
function applyRain(value) {
    fetch('/api/simulate-rain', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({rain:Number(value)})})
    .then(r=>r.json()).then(d=>{ if(d.success){ document.getElementById('simMode').textContent='Simulation active — scenario only'; location.reload(); } else alert(d.message || 'Simulator error'); });
}
function resetRain() { fetch('/api/simulate-rain/reset',{method:'POST'}).then(r=>r.json()).then(d=>{if(d.success) location.reload();}); }

function sendAlert() {
    var msg = document.getElementById('alertMsg').value;
    if (!msg) return;
    fetch('/api/alerts', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({message: msg}) })
    .then(r => r.json())
    .then(d => { if (d.success) { location.reload(); } });
}

function deleteAlert(id) {
    fetch('/api/alerts/' + id, { method: 'DELETE' })
    .then(r => r.json())
    .then(d => { if (d.success) location.reload(); });
}

function changePassword() {
    var np = document.getElementById('newPassword').value;
    if (!np) return;
    fetch('/api/change-password', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({new_password: np}) })
    .then(r => r.json())
    .then(d => { if (d.success) alert('Password changed!'); });
}

// Load admin reports
{% if admin_logged_in %}
function escapeHtml(value) { return String(value).replace(/[&<>"']/g, function(ch) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]; }); }
function loadReports() {
    fetch('/api/admin/reports')
    .then(r => r.json())
    .then(data => {
        var container = document.getElementById('reportsList');
        if (!container) return;
        if (data.length === 0) { container.innerHTML = '<p style="color:#64748b;">No reports yet.</p>'; return; }
        var html = '';
        data.forEach(function(r) {
            html += '<div class="report-item"><div class="report-info"><div class="report-area">' + escapeHtml(r.area) + '</div><div class="report-detail">' + escapeHtml(r.issue) + ' - ' + escapeHtml(r.time) + '</div></div>'; 
            html += '<span class="report-status status-' + r.status + '">' + r.status + '</span>';
            if (r.status === 'pending') {
                html += '<div class="report-actions"><button class="admin-btn admin-btn-success" onclick="approveReport(' + r.id + ')">Approve</button><button class="admin-btn admin-btn-danger" onclick="rejectReport(' + r.id + ')">Reject</button></div>';
            }
            html += '</div>';
        });
        container.innerHTML = html;
    });
}
loadReports();

function approveReport(id) {
    fetch('/api/admin/approve/' + id, { method: 'POST' }).then(r => r.json()).then(d => { if (d.success) { alert('Report approved'); location.reload(); } });
}

function rejectReport(id) {
    fetch('/api/admin/reject/' + id, { method: 'POST' }).then(r => r.json()).then(d => { if (d.success) location.reload(); });
}
{% endif %}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    # Guard against the Werkzeug auto-reloader (debug=True) starting these
    # background threads twice in two separate processes.
    if not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        t = threading.Thread(target=start_weather_loop, daemon=True)
        t.start()
        news_thread = threading.Thread(target=start_news_loop, daemon=True)
        news_thread.start()
        fetch_weather()
        update_risks()
    app.run(debug=True, port=5000)
