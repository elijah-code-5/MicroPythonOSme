#!/usr/bin/env python3
"""T-HMI Video Converter: pick a video, click Convert, copy the .tv file to the SD card."""
import os, re, struct, subprocess, sys, threading

W = 240          # screen width of the T-HMI in portrait
FPS = 15


def ffmpeg_path():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def probe_duration(ff, src):
    p = subprocess.run([ff, "-i", src], stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", p.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0


def probe_size(ff, src):
    p = subprocess.run([ff, "-i", src], stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    m = re.search(r"Video:.*?, (\d{2,5})x(\d{2,5})", p.stderr)
    return (int(m[1]), int(m[2])) if m else (16, 9)


def convert(src, dst, progress=lambda f: None, fps=FPS):
    ff = ffmpeg_path()
    sw, sh = probe_size(ff, src)
    w = W
    h = max(2, round(W * sh / sw / 2) * 2)
    if h > 320:
        h = 320
        w = max(2, round(320 * sw / sh / 2) * 2)
    dur = probe_duration(ff, src)
    cmd = [ff, "-v", "error", "-i", src, "-an", "-sn",
           "-vf", "fps=%d,scale=%d:%d:flags=lanczos" % (fps, w, h),
           "-pix_fmt", "rgb565le", "-f", "rawvideo", "-"]
    frame = w * h * 2
    total = max(1, int(dur * fps))
    with open(dst, "wb") as out:
        out.write(struct.pack("<4sHHH", b"THMV", w, h, fps) + b"\0" * 6)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        n = 0
        while True:
            buf = p.stdout.read(frame * 30)
            if not buf:
                break
            out.write(buf)
            n += len(buf) // frame
            progress(min(1.0, n / total))
        p.wait()
    if p.returncode:
        raise RuntimeError("ffmpeg failed")
    progress(1.0)
    return w, h


def gui():
    import tkinter as tk
    from tkinter import filedialog, ttk, messagebox
    root = tk.Tk()
    root.title("T-HMI Video Converter")
    root.geometry("460x240")
    f = ttk.Frame(root, padding=14)
    f.pack(fill="both", expand=True)
    ttk.Label(f, text="1. Choose a video   2. Click Convert   3. Copy the .tv file\n"
                      "into the 'videos' folder on the T-HMI's SD card.").pack(anchor="w")
    state = {"src": None}
    lab = ttk.Label(f, text="No video chosen")
    lab.pack(anchor="w", pady=8)

    def choose():
        p = filedialog.askopenfilename(title="Choose a video",
                                       filetypes=[("Video", "*.mp4 *.mkv *.avi *.mov *.webm *.m4v *.flv"), ("All", "*.*")])
        if p:
            state["src"] = p
            lab.config(text=os.path.basename(p))
    ttk.Button(f, text="Choose video...", command=choose).pack(anchor="w")
    bar = ttk.Progressbar(f, maximum=100)
    bar.pack(fill="x", pady=12)
    status = ttk.Label(f, text="")
    status.pack(anchor="w")
    btn = ttk.Button(f, text="Convert")
    btn.pack(anchor="w")

    def work(src, dst):
        try:
            convert(src, dst, lambda x: root.after(0, lambda: bar.config(value=x * 100)))
            root.after(0, lambda: status.config(text="Done: " + dst))
        except Exception as e:
            root.after(0, lambda: messagebox.showerror("Failed", str(e)))
        root.after(0, lambda: btn.config(state="normal"))

    def go():
        if not state["src"]:
            choose()
            if not state["src"]:
                return
        dst = filedialog.asksaveasfilename(title="Save as", defaultextension=".tv",
                                           initialfile=os.path.splitext(os.path.basename(state["src"]))[0] + ".tv")
        if not dst:
            return
        btn.config(state="disabled")
        status.config(text="Converting...")
        threading.Thread(target=work, args=(state["src"], dst), daemon=True).start()
    btn.config(command=go)
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        print(convert(sys.argv[1], sys.argv[2], lambda f: print("\r%d%%" % (f * 100), end="")))
    else:
        gui()
