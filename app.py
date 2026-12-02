<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Kitui Cattle Geofence Monitor</title>
    <link rel="stylesheet" href="https://cloudflare.com" />
    <script src="https://cloudflare.com"></script>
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
        .btn-breach { background: #c62828; }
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
        <input type="text" id="cattleId" value="CAT-001" style="width: 110px;">
        <input type="text" id="phoneInput" value="+254721143910" style="width: 150px;">
        <button id="btnSafe" class="btn-safe" onclick="simulate(-1.364100, 38.011600)">Simulate Cattle Inside Pasture (Safe)</button>
        <button id="btnBreach" class="btn-breach" onclick="simulate(-1.365500, 38.012400)">Simulate Cattle Boundary Breach (Send SMS)</button>
    </div>
    <div id="map"></div>
    <table>
        <thead>
            <tr><th>Timestamp</th><th>Cattle ID</th><th>Coordinates</th><th>Distance</th><th>Status</th><th>Alert Message</th><th>Africa's Talking SMS</th></tr>
        </thead>
        <tbody id="logTable"></tbody>
    </table>
    <script>
        const center = [-1.364000, 38.011500];
        const map = L.map('map').setView(center, 17);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(map);
        L.circle(center, { radius: 150, color: '#2e7d32', fillColor: '#4caf50', fillOpacity: 0.15 }).addTo(map);
        let marker = L.marker([-1.364100, 38.011600]).addTo(map).bindPopup("Cattle: CAT-001 (SAFE)").openPopup();

        async function loadLogs() {
            const res = await fetch('/api/logs');
            const logs = await res.json();
            document.getElementById('logTable').innerHTML = logs.map(l => `
                <tr>
                    <td>${l.timestamp}</td><td><strong>${l.cattle_id}</strong></td>
                    <td>${l.lat.toFixed(6)}, ${l.lon.toFixed(6)}</td><td>${l.distance} m</td>
                    <td><span class="${l.status === 'BREACH' ? 'badge-breach' : 'badge-safe'}">${l.status}</span></td>
                    <td>${l.message}</td><td>${l.sms_status}</td>
                </tr>
            `).join('');
            if (logs.length > 0) {
                const latest = logs[0];
                marker.setLatLng([latest.lat, latest.lon]).setPopupContent(`Cattle: ${latest.cattle_id} (${latest.status} - ${latest.distance}m)`).openPopup();
                document.getElementById('herdStat').innerText = `${latest.cattle_id} (Kitui Zone A)`;
                document.getElementById('distStat').innerText = `${latest.distance} m`;
                const s = document.getElementById('statusStat');
                s.innerText = latest.status;
                s.style.color = latest.status === 'BREACH' ? '#c62828' : '#2e7d32';
            }
        }

        async function simulate(lat, lon) {
            const btnSafe = document.getElementById('btnSafe');
            const btnBreach = document.getElementById('btnBreach');
            btnSafe.disabled = true; btnBreach.disabled = true;
            btnBreach.innerText = "Processing & Sending SMS...";
            try {
                await fetch('/api/telemetry', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ lat, lon, cattle_id: document.getElementById('cattleId').value, phone: document.getElementById('phoneInput').value })
                });
                await loadLogs();
            } finally {
                btnSafe.disabled = false; btnBreach.disabled = false;
                btnBreach.innerText = "Simulate Cattle Boundary Breach (Send SMS)";
            }
        }
        loadLogs();
    </script>
</body>
</html>
