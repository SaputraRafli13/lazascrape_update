from flask import Flask, render_template, request, jsonify, send_file
from scraper.toko_scraper import ScraperManager
import threading
import uuid
import os  # noqa: F401 (dipakai untuk PORT env var)

app = Flask(__name__)
app.secret_key = "lazascrape-secret-2025"

# In-memory job store (bisa diganti Redis nanti)
jobs = {}

# =====================
# ROUTES
# =====================

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/scrape/start", methods=["POST"])
def start_scrape():
    body = request.get_json()
    keywords = [k.strip() for k in body.get("keywords", "").split(",") if k.strip()]
    target = int(body.get("target_toko", 50))
    location_code = body.get("location_code", "R80010424")
    headless = body.get("headless", True)

    if not keywords:
        return jsonify({"error": "Keyword tidak boleh kosong"}), 400

    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "status": "running",
        "progress": 0,
        "total": target,
        "logs": [],
        "data": [],
        "error": None,
    }

    def run():
        try:
            manager = ScraperManager(
                job_id=job_id,
                jobs=jobs,
                keywords=keywords,
                target_toko=target,
                location_code=location_code,
                headless=headless,
            )
            manager.run()
        except Exception as e:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = str(e)
            jobs[job_id]["logs"].append(f"❌ Error fatal: {str(e)}")

    thread = threading.Thread(target=run, daemon=True)
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/scrape/status/<job_id>")
def scrape_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan"}), 404
    return jsonify(job)


@app.route("/api/scrape/results/<job_id>")
def scrape_results(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan"}), 404
    return jsonify({"data": job.get("data", [])})


@app.route("/api/export/<job_id>/<fmt>")
def export_results(job_id, fmt):
    import pandas as pd
    from io import BytesIO

    job = jobs.get(job_id)
    if not job or not job.get("data"):
        return jsonify({"error": "Tidak ada data"}), 404

    df = pd.DataFrame(job["data"])
    df = df[["nama_toko", "username_penjual", "link_toko", "keyword", "wilayah", "tanggal_pengambilan"]]
    df.drop_duplicates(subset="link_toko", inplace=True)

    if fmt == "excel":
        buf = BytesIO()
        df.to_excel(buf, index=False)
        buf.seek(0)
        return send_file(buf, download_name="toko_lazada.xlsx",
                         as_attachment=True,
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    else:
        buf = BytesIO()
        df.to_csv(buf, index=False, encoding="utf-8-sig")
        buf.seek(0)
        return send_file(buf, download_name="toko_lazada.csv",
                         as_attachment=True, mimetype="text/csv")


@app.route("/api/jobs")
def list_jobs():
    result = []
    for jid, job in jobs.items():
        result.append({
            "job_id": jid,
            "status": job["status"],
            "total_toko": len(job.get("data", [])),
            "progress": job.get("progress", 0),
        })
    return jsonify(result[::-1])  # terbaru di atas


if __name__ == "__main__":
    # Untuk deploy production (Render dsb), gunakan gunicorn lewat Dockerfile,
    # bukan lewat blok ini. Blok ini hanya untuk development lokal.
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port, use_reloader=False)
