import os
import math
import sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, render_template
import africastalking

app = Flask(__name__)

africastalking.initialize(
    username="sandbox",
    api_key="atsk_aefecd41566c1cac83ebd6796eb8fdeb20fcdeaaf0d12d22abebace9a156ff654323aa9f"
)
sms = africastalking.SMS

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
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return round(R * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))), 1)

@app.route("/")
def dashboard():
    return render_template("index.html")

@app.route("/api/telemetry", methods=["POST"])
def receive_telemetry():
    data = request.json
    lat, lon = float(data["lat"]), float(data["lon"])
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
        "timestamp": ts, "cattle_id": cattle_id, "lat": lat, "lon": lon,
        "distance": distance, "status": status, "message": msg, "sms_status": sms_status
    })

@app.route("/api/logs", methods=["GET"])
def get_logs():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT timestamp, cattle_id, lat, lon, distance, status, message, sms_status FROM logs ORDER BY id DESC LIMIT 50")
    rows = c.fetchall()
    conn.close()
    return jsonify([
        {"timestamp": r[0], "cattle_id": r[1], "lat": r[2], "lon": r[3],
         "distance": r[4], "status": r[5], "message": r[6], "sms_status": r[7]}
        for r in rows
    ])

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
