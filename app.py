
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
    if PROXY:
        options["proxy"] = PROXY
    if COOKIE_FILE:
        options["cookiefile"] = COOKIE_FILE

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



import os, re, subprocess, tempfile, shutil, socket, ipaddress
import requests
from flask import send_file, after_this_request

KEY = os.environ.get("MSV_KEY", "")
PROXY = os.environ.get("YT_PROXY", "") or None
MAX_BYTES = 80 * 1024 * 1024
COOKIE_FILE = None
_cb = os.environ.get("YT_COOKIES_B64", "")
if _cb:
    try:
        import base64
        COOKIE_FILE = "/tmp/yt_cookies.txt"
        with open(COOKIE_FILE, "wb") as _f:
            _f.write(base64.b64decode(_cb))
    except Exception:
        COOKIE_FILE = None


def safe_url(u):
    """Chi http/https, chan IP noi bo (SSRF)."""
    p = urlparse(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        for ai in socket.getaddrinfo(p.hostname, None):
            ip = ipaddress.ip_address(ai[4][0])
            if (ip.is_private or ip.is_loopback or ip.is_link_local
                    or ip.is_reserved or ip.is_multicast or ip.is_unspecified):
                return False
    except Exception:
        return False
    return True


def fetch_direct(u, dest):
    """Tai file truc tiep, theo chunk, dung ngay neu qua 80 MB; toi da 3 lan chuyen huong."""
    for _ in range(4):
        if not safe_url(u):
            raise ValueError("blocked url")
        r = requests.get(u, stream=True, timeout=20, allow_redirects=False,
                         headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location"):
            u = requests.compat.urljoin(u, r.headers["Location"])
            r.close()
            continue
        r.raise_for_status()
        n = 0
        with open(dest, "wb") as f:
            for chunk in r.iter_content(65536):
                n += len(chunk)
                if n > MAX_BYTES:
                    raise ValueError("file too large (>80MB)")
                f.write(chunk)
        return
    raise ValueError("too many redirects")


def download_youtube(vid, tmp):
    last = None
    for clients in (["android_vr"], ["tv_simply"], ["mweb"], ["web_safari"], ["tv"]):
        for f in os.listdir(tmp):
            os.remove(os.path.join(tmp, f))
        opts = {
            "quiet": True, "no_warnings": True, "noplaylist": True,
            "format": "worst[height>=144][ext=mp4]/worst[ext=mp4]/worst",
            "outtmpl": os.path.join(tmp, "src.%(ext)s"),
            "socket_timeout": 20, "max_filesize": MAX_BYTES,
            "extractor_args": {"youtube": {"player_client": clients}},
        }
        if PROXY:
            opts["proxy"] = PROXY
        if COOKIE_FILE:
            # yt-dlp co the ghi lai cookie: dung ban sao de file goc khong bi doi
            cp = os.path.join(tmp, "..", "c_" + os.path.basename(tmp))
            shutil.copyfile(COOKIE_FILE, cp)
            opts["cookiefile"] = cp
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download(["https://www.youtube.com/watch?v=" + vid])
            return
        except Exception as e:
            last = e
    raise last


@app.route("/v")
def convert():
    """/v?k=KEY&id=YOUTUBEID  hoac  /v?k=KEY&url=LINK_MP4  -> 3GP 176x144 (toi da 10 phut)."""
    if not KEY or request.args.get("k") != KEY:
        return jsonify({"status": "error", "message": "forbidden"}), 403
    vid = request.args.get("id", "")
    direct = request.args.get("url", "")
    if direct:
        if not safe_url(direct):
            return jsonify({"status": "error", "message": "bad url"}), 400
        vid = "video"
    elif not re.fullmatch(r"[\w-]{6,20}", vid):
        return jsonify({"status": "error", "message": "bad id"}), 400
    tmp = tempfile.mkdtemp()
    try:
        if direct:
            fetch_direct(direct, os.path.join(tmp, "src.bin"))
        else:
            download_youtube(vid, tmp)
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
            try:
                os.remove(os.path.join(tmp, "..", "c_" + os.path.basename(tmp)))
            except Exception:
                pass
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
