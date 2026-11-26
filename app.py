
from flask import Flask, jsonify, request
from flask_cors import CORS
from urllib.parse import urlparse

app = Flask(__name__)
CORS(app)

@app.route("/")
def home():
    return jsonify({
        "name": "Nokia S60 Video Server",
        "status": "online",
        "version": "0.2"
    })

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/api/video", methods=["POST"])
def video():
    data = request.get_json(silent=True) or {}

    url = data.get("url", "")
    quality = str(data.get("quality", "240"))

    if not url:
        return jsonify({
            "status": "error",
            "message": "Missing video URL"
        }), 400

    parsed = urlparse(url)

    if parsed.scheme != "https" or parsed.hostname not in [
        "youtube.com",
        "www.youtube.com",
        "youtu.be",
        "m.youtube.com"
    ]:
        return jsonify({
            "status": "error",
            "message": "Invalid YouTube URL"
        }), 400

    if quality not in ["240", "360"]:
        return jsonify({
            "status": "error",
            "message": "Unsupported quality"
        }), 400

    return jsonify({
        "status": "accepted",
        "message": "Video request received",
        "quality": quality,
        "processing": False
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
    
