import yt_dlp
import os
import re

MAX_HEIGHT = 2160  # cap resolution at 2160p

def list_unique_resolutions(video_url):
    """
    List unique resolutions for the given YouTube video.
    Returns one best format per resolution, capped at MAX_HEIGHT.
    """
    ydl_opts = {}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(video_url, download=False)
        formats = info.get('formats', [])

    resolution_map = {}
    for f in formats:
        if f.get("vcodec") == "none":
            continue  # skip audio-only
        res = f.get("resolution")
        height = f.get("height")

        # fallback if resolution missing
        if not res:
            if height:
                res = f"{height}p"
            else:
                res = "unknown"

        # skip higher than 2160p
        if height and height > MAX_HEIGHT:
            continue

        # keep best candidate per resolution
        if res not in resolution_map or (f.get("filesize") or 0) > (resolution_map[res].get("filesize") or 0):
            resolution_map[res] = f

    # Normalize sort key: extract height
    def resolution_to_height(res):
        if "x" in res:  # e.g. 256x144
            try:
                return int(res.split("x")[1])
            except:
                return 0
        match = re.match(r"(\d+)p", res)
        if match:
            return int(match.group(1))
        return 0

    unique_formats = []
    for res, f in resolution_map.items():
        unique_formats.append({
            "format_id": f["format_id"],
            "ext": f.get("ext"),
            "resolution": res,
            "filesize": f.get("filesize") or 0,
            "note": f.get("format_note")
        })

    unique_formats.sort(key=lambda x: resolution_to_height(x["resolution"]))
    return unique_formats

def download_video(video_url, output_path, format_id):
    """
    Download the video using the chosen format ID.
    """
    ydl_opts = {
        'format': format_id + "+bestaudio/best",
        'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
        'merge_output_format': 'mp4'
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([video_url])

if __name__ == "__main__":
    youtube_link = 'https://youtu.be/Tfq1HDteETY?si=iME01oa1UeXs4_sC'
    download_location = os.path.expanduser('~/Desktop')
    os.makedirs(download_location, exist_ok=True)

    print("Fetching available resolutions (up to 2160p)...")
    formats = list_unique_resolutions(youtube_link)

    # Show options
    for i, f in enumerate(formats, start=1):
        size = f["filesize"] // (1024 * 1024) if f["filesize"] else "?"
        print(f"{i}. {f['resolution']} ({f['ext']}) - {size} MB - {f['note']} [id={f['format_id']}]")

    # Input loop with validation
    while True:
        try:
            choice = int(input(f"Enter the number of the resolution you want (1-{len(formats)}): "))
            if 1 <= choice <= len(formats):
                break
            else:
                print("Invalid choice. Try again.")
        except ValueError:
            print("Enter a valid number.")

    selected_format = formats[choice - 1]["format_id"]

    print(f"Downloading in resolution: {formats[choice - 1]['resolution']}")
    download_video(youtube_link, download_location, selected_format)
    print("Download complete!")
