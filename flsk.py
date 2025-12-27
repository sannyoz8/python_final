from flask import Flask, render_template_string, request, jsonify, send_file
import yt_dlp
import threading, tempfile, os

app = Flask(__name__)
progress_data = {"percent": 0, "speed": "", "eta": "", "status": "Idle", "filename": ""}

# ================= HTML TEMPLATE ===================
HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>YouTube Downloader</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    body { background: #f9fafb; font-family: 'Segoe UI', sans-serif; }
    .card { max-width: 650px; margin: 60px auto; background: white; padding: 30px; border-radius: 16px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.1); }
    .spinner { border: 4px solid #f3f3f3; border-top: 4px solid #3b82f6; border-radius: 50%; width: 30px; height: 30px; 
               animation: spin 1s linear infinite; margin: 0 auto; }
    @keyframes spin { 0% { transform: rotate(0deg);} 100% { transform: rotate(360deg);} }
    .progress { height: 18px; border-radius: 9px; overflow: hidden; background: #e5e7eb; }
    .bar { height: 100%; background: linear-gradient(90deg,#3b82f6,#06b6d4); transition: width 0.3s; }
  </style>
</head>
<body>
<div class="card">
  <h1 class="text-2xl font-bold text-center mb-6 text-blue-600">🎬 YouTube Downloader</h1>

  <form id="fetchForm" class="mb-6 text-center">
    <input id="url" type="text" placeholder="Enter YouTube URL" class="w-full border p-2 rounded mb-3" required>
    <select id="mode" class="border p-2 rounded w-full mb-3">
      <option value="video">Video</option>
      <option value="audio">Audio</option>
    </select>
    <button type="submit" id="fetchBtn" class="bg-blue-500 text-white py-2 px-4 rounded w-full hover:bg-blue-600">
      Fetch Formats
    </button>
    <div id="loader" class="hidden mt-3"><div class="spinner"></div><p>Fetching formats...</p></div>
  </form>

  <div id="formats" class="hidden">
    <label class="block mb-2 font-semibold">Select Resolution:</label>
    <select id="formatSelect" class="border p-2 rounded w-full mb-4"></select>
    <button id="downloadBtn" class="bg-green-500 text-white py-2 px-4 rounded w-full hover:bg-green-600">
      Download
    </button>
    <div id="downloader" class="hidden mt-4 text-center">
      <div class="spinner mb-2"></div>
      <p>Preparing download...</p>
    </div>
  </div>

  <div id="progressSection" class="hidden mt-5">
    <div class="progress mb-2"><div id="progressBar" class="bar" style="width:0%"></div></div>
    <p id="progressText" class="text-gray-700 text-sm">Waiting...</p>
  </div>
</div>

<script>
const loader = document.getElementById("loader");
const downloader = document.getElementById("downloader");
const progressBar = document.getElementById("progressBar");
const progressText = document.getElementById("progressText");

document.getElementById("fetchForm").addEventListener("submit", async (e)=>{
  e.preventDefault();
  loader.classList.remove("hidden");
  const url = document.getElementById("url").value;
  const mode = document.getElementById("mode").value;
  const res = await fetch("/fetch_formats", {
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify({url, mode})
  });
  loader.classList.add("hidden");
  const data = await res.json();
  const select = document.getElementById("formatSelect");
  select.innerHTML = "";
  if(data.formats && data.formats.length>0){
    document.getElementById("formats").classList.remove("hidden");
    data.formats.forEach(f=>{
      const opt=document.createElement("option");
      opt.value=f.id;
      opt.textContent=f.res;
      select.appendChild(opt);
    });
  } else alert("No resolutions found!");
});

document.getElementById("downloadBtn").addEventListener("click", async ()=>{
  downloader.classList.remove("hidden");
  const url=document.getElementById("url").value;
  const mode=document.getElementById("mode").value;
  const fmt=document.getElementById("formatSelect").value;
  fetch("/start_download", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({url, mode, fmt})
  });
  document.getElementById("progressSection").classList.remove("hidden");
  let interval=setInterval(async()=>{
    const r=await fetch("/progress");
    const p=await r.json();
    progressBar.style.width=p.percent+"%";
    progressText.textContent=`${p.status} — ${p.percent.toFixed(1)}% | Speed: ${p.speed} | ETA: ${p.eta}`;
    if(p.percent>=100 && p.status.includes("complete")){
      clearInterval(interval);
      window.location.href="/download_file";
    }
  },1000);
});
</script>
</body>
</html>
"""

# ================= HELPERS =================
def progress_hook(d):
    if d['status'] == 'downloading':
        total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
        percent = (d.get('downloaded_bytes', 0) / total * 100) if total else 0
        progress_data.update({
            "percent": round(percent, 1),
            "speed": d.get('_speed_str', 'N/A'),
            "eta": d.get('_eta_str', 'N/A'),
            "status": "Downloading"
        })
    elif d['status'] == 'finished':
        progress_data.update({"percent": 100, "status": "Download complete", "filename": d.get('filename')})

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/fetch_formats', methods=['POST'])
def fetch_formats():
    data = request.get_json()
    url, mode = data["url"], data["mode"]
    formats = []
    try:
        with yt_dlp.YoutubeDL({}) as ydl:
            info = ydl.extract_info(url, download=False)
        res_seen = set()
        for f in info.get("formats", []):
            if f.get("height") and f["height"] not in res_seen:
                res_seen.add(f["height"])
                if mode == "video" and f.get("vcodec") != "none":
                    formats.append({"id": f["format_id"], "res": f"{f['height']}p"})
            elif mode == "audio" and f.get("vcodec") == "none":
                formats = [{"id": "bestaudio", "res": "Best Audio"}]
                break
    except Exception as e:
        return jsonify({"error": str(e)})
    return jsonify({"formats": formats})

@app.route('/start_download', methods=['POST'])
def start_download():
    data = request.get_json()
    url, mode, fmt = data["url"], data["mode"], data["fmt"]
    tmp = tempfile.gettempdir()

    def run_download():
        ydl_opts = {
            'format': fmt if mode == "video" else 'bestaudio',
            'outtmpl': os.path.join(tmp, '%(title)s.%(ext)s'),
            'progress_hooks': [progress_hook],
            'merge_output_format': 'mp4'
        }
        if mode == "audio":
            ydl_opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192"
            }]
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    threading.Thread(target=run_download, daemon=True).start()
    return jsonify({"status": "started"})

@app.route('/progress')
def progress():
    return jsonify(progress_data)

@app.route('/download_file')
def download_file():
    if os.path.exists(progress_data["filename"]):
        return send_file(progress_data["filename"], as_attachment=True)
    return "File not found", 404

if __name__ == "__main__":
    app.run(debug=True)
