import random
import lvgl as lv
from mpos import Activity, DisplayMetrics, SharedPreferences

COLORS = {0: 0xCDC1B4, 2: 0xEEE4DA, 4: 0xEDE0C8, 8: 0xF2B179, 16: 0xF59563, 32: 0xF67C5F,
          64: 0xF65E3B, 128: 0xEDCF72, 256: 0xEDCC61, 512: 0xEDC850, 1024: 0xEDC53F, 2048: 0xEDC22E}


def _c(v):
    return lv.color_hex(v)


class G2048(Activity):
    def onCreate(self):
        self.prefs = SharedPreferences(self.appFullName)
        self.best = self.prefs.get_int("best", 0)
        self.screen = lv.obj()
        self.screen.set_style_bg_color(_c(0xBBADA0), 0)
        self.screen.set_style_pad_all(0, 0)
        self.screen.remove_flag(lv.obj.FLAG.SCROLLABLE)
        self.screen.add_flag(lv.obj.FLAG.CLICKABLE)
        self.screen.add_event_cb(self.on_touch, lv.EVENT.ALL, None)
        W = DisplayMetrics.width()
        H = DisplayMetrics.pct_of_height(92)
        self.hud = lv.label(self.screen)
        self.hud.set_pos(6, 2)
        self.hud.set_style_text_color(_c(0x000000), 0)
        size = min(W, H - 30) - 12
        self.cell = size // 4
        ox = (W - self.cell * 4) // 2
        oy = 26
        self.tiles = []
        self.labels = []
        for i in range(16):
            t = lv.obj(self.screen)
            t.set_size(self.cell - 4, self.cell - 4)
            t.set_pos(ox + (i % 4) * self.cell + 2, oy + (i // 4) * self.cell + 2)
            t.set_style_radius(5, 0)
            t.set_style_border_width(0, 0)
            t.set_style_pad_all(0, 0)
            t.remove_flag(lv.obj.FLAG.SCROLLABLE)
            t.remove_flag(lv.obj.FLAG.CLICKABLE)
            l = lv.label(t)
            l.center()
            self.tiles.append(t)
            self.labels.append(l)
        self.msg = lv.label(self.screen)
        self.msg.set_pos(6, oy + self.cell * 4 + 6)
        self.msg.set_style_text_color(_c(0x000000), 0)
        self.setContentView(self.screen)
        self.sx = self.sy = 0
        self.done = False
        self.new_game()

    def new_game(self):
        self.g = [0] * 16
        self.score = 0
        self.over = False
        self.msg.set_text("Swipe to move")
        self.add()
        self.add()
        self.draw()

    def add(self):
        e = [i for i in range(16) if self.g[i] == 0]
        if e:
            self.g[random.choice(e)] = 4 if random.randrange(10) == 0 else 2

    def line(self, v):
        v = [x for x in v if x]
        out = []
        i = 0
        while i < len(v):
            if i + 1 < len(v) and v[i] == v[i + 1]:
                out.append(v[i] * 2)
                self.score += v[i] * 2
                i += 2
            else:
                out.append(v[i])
                i += 1
        return out + [0] * (4 - len(out))

    def move(self, dx, dy):
        old = list(self.g)
        for k in range(4):
            idx = [k * 4 + j for j in range(4)] if dx else [j * 4 + k for j in range(4)]
            if dx > 0 or dy > 0:
                idx.reverse()
            res = self.line([self.g[i] for i in idx])
            for i, v in zip(idx, res):
                self.g[i] = v
        if self.g != old:
            self.add()
            if self.score > self.best:
                self.best = self.score
                e = self.prefs.edit()
                e.put_int("best", self.best)
                e.commit()
            if not self.can_move():
                self.over = True
                self.msg.set_text("Game over - tap")
        self.draw()

    def can_move(self):
        if 0 in self.g:
            return True
        for i in range(16):
            if i % 4 < 3 and self.g[i] == self.g[i + 1]:
                return True
            if i < 12 and self.g[i] == self.g[i + 4]:
                return True
        return False

    def on_touch(self, event):
        from mpos import InputManager
        code = event.get_code()
        if code == lv.EVENT.PRESSED:
            self.sx, self.sy = InputManager.pointer_xy()
            self.done = False
            if self.over:
                self.new_game()
                self.done = True
        elif code == lv.EVENT.PRESSING and not self.done:
            x, y = InputManager.pointer_xy()
            dx = x - self.sx
            dy = y - self.sy
            if abs(dx) > 25 or abs(dy) > 25:
                self.done = True
                if abs(dx) > abs(dy):
                    self.move(1 if dx > 0 else -1, 0)
                else:
                    self.move(0, 1 if dy > 0 else -1)

    def draw(self):
        self.hud.set_text("Score %d   Best %d" % (self.score, self.best))
        for i in range(16):
            v = self.g[i]
            self.tiles[i].set_style_bg_color(_c(COLORS.get(v, 0x3C3A32)), 0)
            self.labels[i].set_text(str(v) if v else "")
            self.labels[i].set_style_text_color(_c(0x776E65 if v <= 4 else 0xFFFFFF), 0)
            self.labels[i].center()
