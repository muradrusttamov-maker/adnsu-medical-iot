import csv
import io
import os
import numpy as np
from flask import Flask, jsonify, render_template, request, Response

BASE_APP_DIR = os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(BASE_APP_DIR, "templates") if os.path.isdir(os.path.join(BASE_APP_DIR, "templates")) else BASE_APP_DIR
app = Flask(__name__, template_folder=TPL_DIR)

PATIENTS = {
    "P-101": {"name": "Əli Həsənov", "bpm": 74, "spo2": 98.2, "temp": 36.6},
    "P-102": {"name": "Leyla Məmmədova", "bpm": 82, "spo2": 97.4, "temp": 36.9},
    "P-103": {"name": "Rəşad Quliyev", "bpm": 108, "spo2": 93.8, "temp": 37.8},
    "P-104": {"name": "Nigar Əliyeva (Kritik)", "bpm": 144, "spo2": 88.5, "temp": 39.2},
}


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "medical-iot-monitor"})


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/monitor", methods=["POST"])
def api_monitor():
    data = request.get_json(force=True) or {}
    pid = data.get("patient_id", "P-104")
    base = PATIENTS.get(pid, PATIENTS["P-104"])

    bpm = float(data.get("bpm", base["bpm"]))
    spo2 = float(data.get("spo2", base["spo2"]))
    temp = float(data.get("temp", base["temp"]))

    bpm_lim = float(data.get("bpm_limit", 120.0))
    spo2_lim = float(data.get("spo2_limit", 90.0))
    temp_lim = float(data.get("temp_limit", 38.5))

    alerts = []
    if bpm > bpm_lim:
        alerts.append(f"Yüksək nəbz: {bpm:.0f} BPM (> {bpm_lim:.0f})")
    if spo2 < spo2_lim:
        alerts.append(f"Aşağı oksigen: {spo2:.1f}% (< {spo2_lim:.1f}%)")
    if temp > temp_lim:
        alerts.append(f"Yüksək hərarət: {temp:.1f}°C (> {temp_lim:.1f}°C)")

    t = np.linspace(0, 3.0, 240)
    freq = max(0.8, bpm / 60.0)
    phase = (t * freq) % 1.0
    ecg = (
        0.15 * np.exp(-((phase - 0.15) / 0.03) ** 2)
        - 0.15 * np.exp(-((phase - 0.36) / 0.012) ** 2)
        + 1.05 * np.exp(-((phase - 0.40) / 0.015) ** 2)
        - 0.25 * np.exp(-((phase - 0.44) / 0.012) ** 2)
        + 0.28 * np.exp(-((phase - 0.65) / 0.05) ** 2)
    )

    is_crit = len(alerts) > 0
    story_steps = [
        f"1. Sensor Oxunuşu: {base['name']} üçün {bpm:.0f} BPM, {spo2:.1f}% SpO2, {temp:.1f}°C qəbul edildi.",
        "2. EKQ Sintezi: Ürək döyüntüsü tezliyinə uyğun P-QRS-T dalğası quruldu.",
        f"3. Diaqnoz: {'KRİTİK! ' + ', '.join(alerts) if is_crit else 'Bütün vital göstəricilər normaldır.'}",
        f"4. Qərar: {'Növbətçi həkimə TƏCİLİ XƏBƏRDARLIQ göndərildi!' if is_crit else 'Məlumat adi rejimdə tibbi arxivə yazıldı.'}",
    ]

    return jsonify({
        "patient_id": pid,
        "patient_name": base["name"],
        "bpm": bpm,
        "spo2": spo2,
        "temp": temp,
        "is_critical": is_crit,
        "alerts": alerts,
        "ecg_t": [round(float(x), 3) for x in t],
        "ecg_v": [round(float(y), 3) for y in ecg],
        "story_steps": story_steps,
    })


@app.route("/api/export.csv", methods=["POST"])
def api_export():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Pasiyent_ID", "Ad_Soyad", "BPM", "SpO2_%", "Temp_C", "Status"])
    for pid, p in PATIENTS.items():
        st = "TECILI XEBERDARLIQ" if (p["bpm"] > 120 or p["spo2"] < 90 or p["temp"] > 38.5) else "NORMAL"
        w.writerow([pid, p["name"], p["bpm"], p["spo2"], p["temp"], st])
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=sehiyye_iot_pasiyentler.csv"},
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, debug=True)
