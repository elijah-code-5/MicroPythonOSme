import time
import random
import lvgl as lv
from mpos import Activity, DisplayMetrics, SharedPreferences

GAP = 78
PW = 36
BS = 18


def _c(v):
    return lv.color_hex(v)


def _r(p, w, h, col, rad=0):
    o = lv.obj(p)
    o.set_size(w, h)
    o.set_style_radius(rad, 0)
    o.set_style_bg_color(col, 0)
    o.set_style_border_width(0, 0)
    o.set_style_pad_all(0, 0)
    o.remove_flag(lv.obj.FLAG.SCROLLABLE)
    o.remove_flag(lv.obj.FLAG.CLICKABLE)
    return o


class Flappy(Activity):
    def onCreate(self):
        self.timer = None
        self.prefs = SharedPreferences(self.appFullName)
        self.best = self.prefs.get_int("best", 0)
        self.W = DisplayMetrics.width()
        self.H = DisplayMetrics.pct_of_height(92)
        self.screen = lv.obj()
        self.screen.set_style_bg_color(_c(0x70C5CE), 0)
        self.screen.set_style_pad_all(0, 0)
        self.screen.remove_flag(lv.obj.FLAG.SCROLLABLE)
        self.screen.add_flag(lv.obj.FLAG.CLICKABLE)
        self.screen.add_event_cb(self.on_touch, lv.EVENT.ALL, None)
        self.pipes = []
        for _ in range(3):
            self.pipes.append((_r(self.screen, PW, 10, _c(0x4CAF50)), _r(self.screen, PW, 10, _c(0x4CAF50))))
        self.ground = _r(self.screen, self.W, 20, _c(0xDED895))
        self.ground.set_pos(0, self.H - 20)
        self.bird = _r(self.screen, BS, BS - 4, _c(0xFFD600), 6)
        self.hud = lv.label(self.screen)
        self.hud.set_pos(6, 2)
        self.msg = lv.label(self.screen)
        self.setContentView(self.screen)
        self.new_game()

    def new_game(self):
        self.state = 0
        self.score = 0
        self.by = self.H / 2.0
        self.vy = 0.0
        self.px = [self.W + 60.0 + i * 130.0 for i in range(3)]
        self.gy = [random.randrange(50, self.H - 50 - GAP) for _ in range(3)]
        self.passed = [False] * 3
        self.msg.set_text("Tap to flap")
        self.msg.set_pos(self.W // 2 - 40, self.H // 2 + 40)
        self.draw()

    def on_touch(self, event):
        if event.get_code() == lv.EVENT.PRESSED:
            if self.state == 2:
                self.new_game()
                return
            self.state = 1
            self.msg.set_text("")
            self.vy = -6.2

    def onResume(self, s):
        self.last = time.ticks_ms()
        self.timer = lv.timer_create(self.frame, 25, None)

    def onPause(self, s):
        self.stop()

    def onDestroy(self, s):
        self.stop()

    def stop(self):
        if self.timer:
            self.timer.delete()
            self.timer = None

    def frame(self, t):
        now = time.ticks_ms()
        dt = time.ticks_diff(now, self.last) / 25.0
        self.last = now
        if dt > 3:
            dt = 3
        if self.state != 1:
            return
        self.vy += 0.42 * dt
        self.by += self.vy * dt
        bx = self.W * 0.28
        dead = self.by < 0 or self.by > self.H - 20 - BS
        for i in range(3):
            self.px[i] -= 2.6 * dt
            if self.px[i] < -PW:
                self.px[i] += 390
                self.gy[i] = random.randrange(50, self.H - 50 - GAP)
                self.passed[i] = False
            if bx + BS > self.px[i] and bx < self.px[i] + PW:
                if self.by < self.gy[i] or self.by + BS - 4 > self.gy[i] + GAP:
                    dead = True
            if not self.passed[i] and self.px[i] + PW < bx:
                self.passed[i] = True
                self.score += 1
        if dead:
            self.state = 2
            if self.score > self.best:
                self.best = self.score
                e = self.prefs.edit()
                e.put_int("best", self.best)
                e.commit()
            self.msg.set_text("Game over - tap")
            self.msg.set_pos(self.W // 2 - 50, self.H // 2 + 40)
        self.draw()

    def draw(self):
        self.hud.set_text("Score %d   Best %d" % (self.score, self.best))
        self.bird.set_pos(int(self.W * 0.28), int(self.by))
        for i in range(3):
            top, bot = self.pipes[i]
            g = self.gy[i]
            top.set_size(PW, max(1, g))
            top.set_pos(int(self.px[i]), 0)
            bh = max(1, self.H - 20 - (g + GAP))
            bot.set_size(PW, bh)
            bot.set_pos(int(self.px[i]), g + GAP)
