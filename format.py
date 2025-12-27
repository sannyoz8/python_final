import yt_dlp, os, re

MAX_HEIGHT = 2160

COMMON_OPTS = {
    # Fix 403 Forbidden issues
    'extractor_args': {
        'youtube': {
            'player_client': ['android', 'web']
        }
    },
    'http_headers': {
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/120.0.0.0 Safari/537.36'
        )
    }
}

def get_resolutions(url):
    with yt_dlp.YoutubeDL(COMMON_OPTS) as ydl:
        info = ydl.extract_info(url, download=False)

    res_map = {}
    for f in info.get('formats', []):
        if f.get("vcodec") == "none":
            continue

        h = f.get("height") or 0
        if h > MAX_HEIGHT:
            continue

        res = f.get("resolution") or f"{h}p"
        if res not in res_map or (f.get("filesize") or 0) > (res_map[res].get("filesize") or 0):
            res_map[res] = f

    def to_h(r):
        return int(re.sub(r"\D", "", r) or 0)

    return sorted(
        [
            {
                "id": f["format_id"],
                "res": r,
                "ext": f["ext"],
                "size": (f.get("filesize") or 0) // (1024 * 1024),
            }
            for r, f in res_map.items()
        ],
        key=lambda x: to_h(x["res"]),
    )

def download(url, out, fmt, mode, container=None):
    if mode == "video":
        ydl_opts = {
            **COMMON_OPTS,
            'format': f"{fmt}+bestaudio/best",
            'outtmpl': f"{out}/%(title)s.%(ext)s",
            'merge_output_format': container or "mp4",
        }
    else:
        ydl_opts = {
            **COMMON_OPTS,
            'format': 'bestaudio/best',
            'outtmpl': f"{out}/%(title)s.%(ext)s",
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': fmt,
                'preferredquality': '192'
            }]
        }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

if __name__ == "__main__":
    url = input("Enter YouTube link: ").strip()
    out = os.path.expanduser("~/Desktop")

    mode = input("Download (v)ideo or (a)udio? ").lower()

    if mode == "v":
        res = get_resolutions(url)
        for i, r in enumerate(res, 1):
            print(f"{i}. {r['res']} ({r['ext']}) ~ {r['size']} MB")

        choice = int(input("Choose resolution: ")) - 1
        container = input("Container (mp4/mkv/webm) [default mp4]: ").strip() or "mp4"
        download(url, out, res[choice]['id'], "video", container)

    else:
        audios = ["mp3", "m4a", "opus"]
        for i, a in enumerate(audios, 1):
            print(f"{i}. {a}")

        choice = int(input("Choose audio format: ")) - 1
        download(url, out, audios[choice], "audio")

    print("✅ Download complete")
