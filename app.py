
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



import os, re, subprocess, tempfile, shutil
from flask import send_file, after_this_request

KEY = os.environ.get("MSV_KEY", "")


@app.route("/v")
def convert():
    """/v?id=VIDEOID&k=KEY  -> 3GP 176x144 cho may Nokia (toi da 10 phut)."""
    if not KEY or request.args.get("k") != KEY:
        return jsonify({"status": "error", "message": "forbidden"}), 403
    vid = request.args.get("id", "")
    if not re.fullmatch(r"[\w-]{6,20}", vid):
        return jsonify({"status": "error", "message": "bad id"}), 400
    tmp = tempfile.mkdtemp()
    try:
        last = None
        for clients in (["android_vr"], ["tv_simply"], ["mweb"], ["web_safari"], ["tv"]):
            for f in os.listdir(tmp):
                os.remove(os.path.join(tmp, f))
            opts = {
                "quiet": True, "no_warnings": True, "noplaylist": True,
                "format": "worst[height>=144][ext=mp4]/worst[ext=mp4]/worst",
                "outtmpl": os.path.join(tmp, "src.%(ext)s"),
                "socket_timeout": 20, "max_filesize": 80 * 1024 * 1024,
                "extractor_args": {"youtube": {"player_client": clients}},
            }
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download(["https://www.youtube.com/watch?v=" + vid])
                last = None
                break
            except Exception as e:
                last = e
        if last is not None:
            raise last
        src = [os.path.join(tmp, f) for f in os.listdir(tmp)][0]
        out = os.path.join(tmp, "out.3gp")
        subprocess.run(
            ["ffmpeg", "-y", "-i", src, "-t", "600", "-s", "176x144",
             "-r", "12", "-c:v", "mpeg4", "-b:v", "150k",
             "-c:a", "aac", "-ar", "22050", "-ac", "1", "-b:a", "32k", out],
            check=True, timeout=540, capture_output=True)

        @after_this_request
        def cleanup(resp):
            shutil.rmtree(tmp, ignore_errors=True)
            return resp
        return send_file(out, mimetype="video/3gpp", download_name=vid + ".3gp")
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        app.logger.exception("CONVERT ERROR")
        return jsonify({"status": "error", "message": "convert failed", "debug": str(e)[:300]}), 502


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=10000
    )
