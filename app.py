import os
import math
import sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string
import africastalking

app = Flask(__name__)

# Africa's Talking Sandbox Configuration
africastalking.initialize(
    username="sandbox",
    api_key="atsk_aefecd41566c1cac83ebd6796eb8fdeb20fcdeaaf0d12d22abebace9a156ff654323aa9f"
)
sms = africastalking.SMS

# Kitui Pasture Center & 150m Geofence Boundary
PASTURE_CENTER = (-1.364000, 38.011500)
RADIUS_METERS = 150
DEFAULT_PHONE = "+254721143910"
DB_FILE = "cattle_telemetry.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            cattle_id TEXT,
            lat REAL,
            lon REAL,
            distance REAL,
            status TEXT,
            message TEXT,
            sms_status TEXT
        )
    """)
    c.execute("SELECT COUNT(*) FROM logs")
    if c.fetchone()[0] == 0:
        c.execute("""
            INSERT INTO logs (timestamp, cattle_id, lat, lon, distance, status, message, sms_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().strftime("%B %d, %Y %I:%M %p"),
            "CAT-001",
            -1.364100,
            38.011600,
            15.7,
            "SAFE",
            "Cattle (CAT-001) grazing safely inside Kitui pasture (15.7m from center).",
            "Not Triggered (Safe)"
        ))
    conn.commit()
    conn.close()

init_db()

def calculate_distance(coord1, coord2):
    R = 6371000
    lat1, lon1 = math.radians(coord1[0]), math.radians(coord1[1])
    lat2, lon2 = math.radians(coord2[0]), math.radians(coord2[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return round(R * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))), 1)

@app.route("/")
def dashboard():
    return render_template_string(HTML_TEMPLATE)

@app.route("/api/telemetry", methods=["POST"])
def receive_telemetry():
    data = request.json
    lat = float(data["lat"])
    lon = float(data["lon"])
    cattle_id = data.get("cattle_id", "CAT-001").strip() or "CAT-001"
    phone = data.get("phone", DEFAULT_PHONE).strip() or DEFAULT_PHONE

    distance = calculate_distance(PASTURE_CENTER, (lat, lon))
    is_breach = distance > RADIUS_METERS

    if is_breach:
        status = "BREACH"
        maps_link = f"https://google.com{lat:.6f},{lon:.6f}"
        msg = (
            f"SECURITY ALERT: Cattle ({cattle_id}) exited {RADIUS_METERS}m Kitui pasture boundary "
            f"({distance}m from center)! Lat: {lat:.6f}, Lon: {lon:.6f}. Location: {maps_link}"
        )
        sms_status = "Failed"
        for attempt in range(2):
            try:
                sms.send(msg, [phone])
                sms_status = f"Sent to {phone} (KES 0.8000)"
                break
            except Exception as e:
                sms_status = f"Timeout/Retry Error: {str(e)}"
    else:
        status = "SAFE"
        msg = f"Cattle ({cattle_id}) grazing safely inside Kitui pasture ({distance}m from center)."
        sms_status = "Not Triggered (Safe)"

    ts = datetime.now().strftime("%B %d, %Y %I:%M %p")
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        INSERT INTO logs (timestamp, cattle_id, lat, lon, distance, status, message, sms_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (ts, cattle_id, lat, lon, distance, status, msg, sms_status))
    conn.commit()
    conn.close()

    return jsonify({
        "timestamp": ts,
        "cattle_id": cattle_id,
        "lat": lat,
        "lon": lon,
        "distance": distance,
        "status": status,
        "message": msg,
        "sms_status": sms_status
    })

@app.route("/api/logs", methods=["GET"])
def get_logs():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT timestamp, cattle_id, lat, lon, distance, status, message, sms_status FROM logs ORDER BY id DESC LIMIT 50")
    rows = c.fetchall()
    conn.close()
    logs = [
        {
            "timestamp": r[0],
            "cattle_id": r[1],
            "lat": r[2],
            "lon": r[3],
            "distance": r[4],
            "status": r[5],
            "message": r[6],
            "sms_status": r[7]
        }
        for r in rows
    ]
    return jsonify(logs)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Kitui Cattle Geofence Monitor</title>
    <link rel="stylesheet" href="https://unpkg.com" />
    <script src="https://unpkg.com"></script>
    <style>
        body { font-family: 'Segoe UI', Arial, sans-serif; margin: 20px; background: #f4f6f8; color: #222; }
        .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; }
        .stats { display: flex; gap: 15px; margin-bottom: 15px; }
        .card { background: white; padding: 14px 20px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.08); flex: 1; }
        .card h4 { margin: 0 0 5px 0; color: #666; font-size: 13px; text-transform: uppercase; }
        .card p { margin: 0; font-size: 20px; font-weight: bold; }
        #map { height: 420px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 6px rgba(0,0,0,0.15); }
        .controls { margin-bottom: 15px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: white; padding: 12px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.08); }
        input { padding: 9px 12px; border: 1px solid #ccc; border-radius: 5px; font-size: 14px; }
        button { padding: 10px 16px; border: none; border-radius: 5px; cursor: pointer; font-weight: bold; color: white; }
        button:disabled { opacity: 0.6; cursor: not-allowed; }
        .btn-safe { background: #2e7d32; }
        .btn-safe:hover { background: #1b5e20; }
        .btn-breach { background: #c62828; }
        .btn-breach:hover { background: #8e0000; }
        table { width: 100%; border-collapse: collapse; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 5px rgba(0,0,0,0.08); }
        th, td { padding: 12px; border-bottom: 1px solid #ddd; text-align: left; font-size: 14px; }
        th { background: #ef6c00; color: white; }
        .badge-breach { background: #ffebee; color: #c62828; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
        .badge-safe { background: #e8f5e9; color: #2e7d32; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
    </style>
</head>
<body>
    <div class="header">
        <h2>Kitui Cattle Security & Geofence Monitoring System</h2>
        <span><strong>Geofence Radius:</strong> 150 Meters | <strong>Gateway:</strong> Africa's Talking API</span>
    </div>

    <div class="stats">
        <div class="card"><h4>Monitored Cattle</h4><p id="herdStat">CAT-001 (Kitui Zone A)</p></div>
        <div class="card"><h4>Distance from Center</h4><p id="distStat">15.7 m</p></div>
        <div class="card"><h4>Current Status</h4><p id="statusStat" style="color:#2e7d32;">SAFE</p></div>
    </div>

    <div class="controls">
        <input type="text" id="cattleId" value="CAT-001" placeholder="Cattle Tag ID" style="width: 110px;">
        <input type="text" id="phoneInput" value="+254721143910" placeholder="Alert Phone (+254...)" style="width: 150px;">
        <button id="btnSafe" class="btn-safe" onclick="simulate(-1.364100, 38.011600)">Simulate Cattle Inside Pasture (Safe)</button>
        <button id="btnBreach" class="btn-breach" onclick="simulate(-1.365500, 38.012400)">Simulate Cattle Boundary Breach (Send SMS)</button>
    </div>

    <div id="map"></div>

    <table>
        <thead>
            <tr>
                <th>Timestamp</th>
                <th>Cattle ID</th>
                <th>Coordinates</th>
                <th>Distance</th>
                <th>Status</th>
                <th>Alert Message</th>
                <th>Africa's Talking SMS</th>
            </tr>
        </thead>
        <tbody id="logTable"></tbody>
    </table>

    <script>
        const center = [-1.364000, 38.011500];
        const map = L.map('map').setView(center, 17);

        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; OpenStreetMap contributors'
        }).addTo(map);

        L.circle(center, {
            radius: 150,
            color: '#2e7d32',
            fillColor: '#4caf50',
            fillOpacity: 0.15
        }).addTo(map);

        let marker = L.marker([-1.364100, 38.011600]).addTo(map).bindPopup("Cattle: CAT-001 (SAFE)").openPopup();

        async function loadLogs() {
            const res = await fetch('/api/logs');
            const logs = await res.json();
            const tbody = document.getElementById('logTable');

            tbody.innerHTML = logs.map(l => `
                <tr>
                    <td>${l.timestamp}</td>
                    <td><strong>${l.cattle_id}</strong></td>
                    <td>${l.lat.toFixed(6)}, ${l.lon.toFixed(6)}</td>
                    <td>${l.distance} m</td>
                    <td><span class="${l.status === 'BREACH' ? 'badge-breach' : 'badge-safe'}">${l.status}</span></td>
                    <td>${l.message}</td>
                    <td>${l.sms_status}</td>
                </tr>
            `).join('');

            if (logs.length > 0) {
                const latest = logs[0];
                marker.setLatLng([latest.lat, latest.lon])
                      .setPopupContent(`Cattle: ${latest.cattle_id} (${latest.status} - ${latest.distance}m)`)
                      .openPopup();
                document.getElementById('herdStat').innerText = `${latest.cattle_id} (Kitui Zone A)`;

