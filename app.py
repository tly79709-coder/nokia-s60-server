
from flask import Flask, jsonify, request
from flask_cors import CORS
from urllib.parse import urlparse
import yt_dlp

app = Flask(__name__)
CORS(app)


def valid_url(url):
    try:
        parsed = urlparse(url)

        return (
            parsed.scheme == "https"
            and parsed.hostname in [
                "youtube.com",
                "www.youtube.com",
                "youtu.be",
                "m.youtube.com"
            ]
        )
    except Exception:
        return False


@app.route("/")
def home():
    return jsonify({
        "name": "Nokia S60 Video Server",
        "status": "online",
        "version": "0.3.1"
    })


@app.route("/health")
def health():
    return jsonify({
        "status": "ok"
    })


@app.route("/api/video", methods=["POST"])
def video():
    data = request.get_json(silent=True) or {}

    url = data.get("url", "")
    quality = str(data.get("quality", "240"))

    if not valid_url(url):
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


@app.route("/api/info", methods=["POST"])
def video_info():
    data = request.get_json(silent=True) or {}

    url = data.get("url", "")

    if not valid_url(url):
        return jsonify({
            "status": "error",
            "message": "Invalid YouTube URL"
        }), 400

    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "extract_flat": False
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(
                url,
                download=False
            )

        return jsonify({
            "status": "success",
            "title": info.get("title"),
            "duration": info.get("duration"),
            "duration_seconds": info.get("duration"),
            "message": "Video information retrieved"
        })

    except Exception as e:
        app.logger.exception("YT-DLP ERROR")

        return jsonify({
            "status": "error",
            "message": "Could not retrieve video information",
            "debug": str(e)
        }), 502


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=10000
    )
    
