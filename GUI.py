import os
import re
import threading
import yt_dlp
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

MAX_HEIGHT = 2160
AUDIO_OPTIONS = ["mp3", "m4a", "opus"]
VIDEO_CONTAINERS = ["mp4", "mkv", "webm"]

def get_resolutions(url):
    """Return list of unique video formats (one entry per resolution)."""
    with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
        info = ydl.extract_info(url, download=False)
    res_map = {}
    for f in info.get("formats", []):
        if f.get("vcodec") == "none":
            continue
        h = f.get("height") or 0
        if h > MAX_HEIGHT:
            continue
        res = f.get("resolution") or (f"{h}p" if h else "unknown")
        if res not in res_map or (f.get("filesize") or 0) > (res_map[res].get("filesize") or 0):
            res_map[res] = f

    def to_h(r):
        m = re.search(r"(\d+)", r or "")
        return int(m.group(1)) if m else 0

    out = []
    for res, f in res_map.items():
        out.append({
            "id": f.get("format_id"),
            "res": res,
            "ext": f.get("ext") or "",
            "size": (f.get("filesize") or 0)//(1024*1024)
        })
    out.sort(key=lambda x: to_h(x["res"]))
    return out

class DownloaderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Downloader (yt-dlp)")
        self.geometry("740x500")
        self.resizable(False, False)

        # URL Entry
        tk.Label(self, text="YouTube URL:").place(x=10, y=10)
        self.url_entry = tk.Entry(self, width=70)
        self.url_entry.place(x=110, y=10)

        # Fetch Formats Button
        self.fetch_btn = tk.Button(self, text="Fetch Formats", command=self.fetch_formats)
        self.fetch_btn.place(x=620, y=7)

        # Mode Selection
        self.mode = tk.StringVar(value="video")
        tk.Radiobutton(self, text="Video", variable=self.mode, value="video", command=self.on_mode_change).place(x=110, y=40)
        tk.Radiobutton(self, text="Audio", variable=self.mode, value="audio", command=self.on_mode_change).place(x=180, y=40)

        # TreeView for Video Formats
        cols = ("Resolution", "Ext", "Size (MB)")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=12)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=200 if c == "Resolution" else 120, anchor="center")
        self.tree.place(x=10, y=70)

        # Audio format combo
        tk.Label(self, text="Audio format:").place(x=430, y=70)
        self.audio_combo = ttk.Combobox(self, values=AUDIO_OPTIONS, state="readonly")
        self.audio_combo.current(0)
        self.audio_combo.place(x=530, y=70)

        # Video container combo
        tk.Label(self, text="Container:").place(x=430, y=110)
        self.container_combo = ttk.Combobox(self, values=VIDEO_CONTAINERS, state="readonly")
        self.container_combo.set("mp4")
        self.container_combo.place(x=530, y=110)

        # Save Path
        tk.Label(self, text="Save to:").place(x=10, y=370)
        self.path_var = tk.StringVar(value=os.path.expanduser("~/Desktop"))
        self.path_entry = tk.Entry(self, textvariable=self.path_var, width=58)
        self.path_entry.place(x=70, y=370)
        tk.Button(self, text="Browse", command=self.choose_folder).place(x=590, y=366)

        # Download Button
        self.download_btn = tk.Button(self, text="Download", width=20, command=self.on_download_click)
        self.download_btn.place(x=280, y=410)

        # Progress Bar & Status
        self.progress = ttk.Progressbar(self, orient="horizontal", length=600, mode="determinate")
        self.progress.place(x=70, y=450)
        self.status_label = tk.Label(self, text="Idle", anchor="w")
        self.status_label.place(x=10, y=470)

        # Internal state
        self.formats = []
        self.downloading = False
        self.on_mode_change()

    def on_mode_change(self):
        """Switch between audio and video UI modes."""
        if self.mode.get() == "video":
            self.tree.place(x=10, y=70)
            self.audio_combo.place_forget()
        else:
            self.tree.place_forget()
            self.audio_combo.place(x=530, y=70)

    def choose_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.path_var.set(folder)

    def fetch_formats(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Enter a YouTube URL")
            return
        try:
            self.status_label.config(text="Fetching formats...")
            self.formats = get_resolutions(url)
            for i in self.tree.get_children():
                self.tree.delete(i)
            for idx, f in enumerate(self.formats):
                self.tree.insert("", "end", iid=str(idx), values=(f["res"], f["ext"], f["size"]))
            self.status_label.config(text=f"✅ Found {len(self.formats)} video formats")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def on_download_click(self):
        if self.downloading:
            return
        url = self.url_entry.get().strip()
        folder = self.path_var.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a URL")
            return
        if not os.path.isdir(folder):
            messagebox.showerror("Error", "Invalid save folder")
            return

        if self.mode.get() == "video":
            sel = self.tree.selection()
            if not sel:
                messagebox.showerror("Error", "Select a resolution")
                return
            idx = int(sel[0])
            fmt = self.formats[idx]['id']
            container = self.container_combo.get()
            mode = "video"
        else:
            fmt = self.audio_combo.get()
            container = None
            mode = "audio"

        self.downloading = True
        self.progress['value'] = 0
        self.status_label.config(text="Starting download...")

        threading.Thread(
            target=self._download_worker,
            args=(url, folder, fmt, mode, container),
            daemon=True
        ).start()

    def _download_worker(self, url, folder, fmt, mode, container):
        try:
            if mode == "video":
                ydl_opts = {
                    'format': f"{fmt}+bestaudio/best[height<={MAX_HEIGHT}]",
                    'outtmpl': os.path.join(folder, '%(title)s.%(ext)s'),
                    'merge_output_format': container,
                    'progress_hooks': [self._progress_hook],
                    'noprogress': True,
                    'ignoreerrors': True
                }
            else:
                ydl_opts = {
                    'format': 'bestaudio',
                    'outtmpl': os.path.join(folder, '%(title)s.%(ext)s'),
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': fmt,
                        'preferredquality': '192'
                    }],
                    'progress_hooks': [self._progress_hook],
                    'noprogress': True,
                    'ignoreerrors': True
                }

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
            except yt_dlp.utils.DownloadError:
                ydl_opts['format'] = 'bestvideo+bestaudio/best'
                with yt_dlp.YoutubeDL(ydl_opts) as ydl_retry:
                    ydl_retry.download([url])

            self.after(0, lambda: self.status_label.config(text="✅ Download complete"))
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Error", str(e)))
        finally:
            self.downloading = False

    def _progress_hook(self, d):
        if d['status'] == 'downloading':
            percent = d.get('_percent_str', '').strip()
            try:
                val = float(percent.replace('%', ''))
            except:
                val = 0
            speed = d.get('_speed_str', 'N/A')
            eta = d.get('_eta_str', 'N/A')
            self.after(0, self._update_progress_ui, val, f"Downloading... {percent} at {speed}, ETA {eta}")
        elif d['status'] == 'finished':
            self.after(0, self._update_progress_ui, 100, "Processing...")

    def _update_progress_ui(self, value, text):
        self.progress['value'] = value
        self.status_label.config(text=text)
        self.update_idletasks()

if __name__ == "__main__":
    app = DownloaderApp()
    app.mainloop()
