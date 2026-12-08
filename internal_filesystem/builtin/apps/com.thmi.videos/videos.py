import os
import struct
import time
import lvgl as lv
from mpos import Activity, DisplayMetrics

DIRS = ("/sdcard/videos", "/sdcard")


class Videos(Activity):
    def onCreate(self):
        self.timer = None
        self.f = None
        self.screen = lv.obj()
        self.screen.set_style_bg_color(lv.color_hex(0x000000), 0)
        self.screen.set_style_pad_all(0, 0)
        self.W = DisplayMetrics.width()
        self.H = DisplayMetrics.pct_of_height(92)
        self.title = lv.label(self.screen)
        self.title.set_style_text_color(lv.color_hex(0xFFFFFF), 0)
        self.title.set_text("Videos (converted .tv files)")
        self.title.set_pos(8, 6)
        self.list = lv.list(self.screen)
        self.list.set_size(self.W, self.H - 30)
        self.list.set_pos(0, 28)
        self.img = lv.image(self.screen)
        self.img.add_flag(lv.obj.FLAG.HIDDEN)
        self.img.add_flag(lv.obj.FLAG.CLICKABLE)
        self.img.add_event_cb(self.on_img, lv.EVENT.CLICKED, None)
        self.setContentView(self.screen)
        self.scan()

    def scan(self):
        self.list.clean()
        found = 0
        for d in DIRS:
            try:
                names = sorted(os.listdir(d))
            except OSError:
                continue
            for n in names:
                if n.lower().endswith(".tv"):
                    path = d + "/" + n
                    b = self.list.add_button(None, n)
                    b.add_event_cb(lambda e, p=path: self.play(p), lv.EVENT.CLICKED, None)
                    found += 1
        if not found:
            self.list.add_text("No videos. Put .tv files from the converter in /videos on the SD card.")

    def play(self, path):
        try:
            self.f = open(path, "rb")
            hdr = self.f.read(16)
            magic, w, h, fps = struct.unpack("<4sHHH", hdr[:10])
            if magic != b"THMV":
                raise ValueError("bad file")
        except Exception as e:
            self.title.set_text("Cannot open: %s" % e)
            return
        self.fw, self.fh = w, h
        self.fsize = w * h * 2
        self.buf = bytearray(self.fsize)
        self.dsc = lv.image_dsc_t({
            "header": {"magic": lv.IMAGE_HEADER_MAGIC, "w": w, "h": h,
                       "stride": w * 2, "cf": lv.COLOR_FORMAT.RGB565},
            "data_size": self.fsize, "data": self.buf})
        self.img.set_src(self.dsc)
        self.img.set_pos((self.W - w) // 2, (self.H - h) // 2)
        self.list.add_flag(lv.obj.FLAG.HIDDEN)
        self.title.add_flag(lv.obj.FLAG.HIDDEN)
        self.img.remove_flag(lv.obj.FLAG.HIDDEN)
        self.period = max(10, 1000 // max(1, fps))
        self.next = time.ticks_ms()
        self.timer = lv.timer_create(self.tick, 8, None)

    def tick(self, t):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.next) < 0:
            return
        n = self.f.readinto(self.buf)
        if n != self.fsize:
            self.stop_play()
            return
        self.img.invalidate()
        self.next = time.ticks_add(self.next, self.period)
        if time.ticks_diff(now, self.next) > 3 * self.period:
            self.next = now

    def on_img(self, e):
        self.stop_play()

    def stop_play(self):
        if self.timer:
            self.timer.delete()
            self.timer = None
        if self.f:
            self.f.close()
            self.f = None
        self.img.add_flag(lv.obj.FLAG.HIDDEN)
        self.list.remove_flag(lv.obj.FLAG.HIDDEN)
        self.title.remove_flag(lv.obj.FLAG.HIDDEN)
        self.title.set_text("Videos (converted .tv files)")

    def onPause(self, s):
        if self.timer:
            self.stop_play()

    def onDestroy(self, s):
        if self.timer:
            self.stop_play()
