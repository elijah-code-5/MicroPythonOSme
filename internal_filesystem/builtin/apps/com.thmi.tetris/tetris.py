import time
import random
import lvgl as lv
from mpos import Activity, DisplayMetrics, SharedPreferences

COLS = 10
ROWS = 20
SHAPES = [
    [(0, 1), (1, 1), (2, 1), (3, 1)],
    [(0, 0), (0, 1), (1, 1), (2, 1)],
    [(2, 0), (0, 1), (1, 1), (2, 1)],
    [(1, 0), (2, 0), (1, 1), (2, 1)],
    [(1, 0), (2, 0), (0, 1), (1, 1)],
    [(1, 0), (0, 1), (1, 1), (2, 1)],
    [(0, 0), (1, 0), (1, 1), (2, 1)],
]
SC = [0x00E5FF, 0x3050FF, 0xFF9800, 0xFFEB3B, 0x4CAF50, 0xAB47BC, 0xF44336]


def _c(v):
    return lv.color_hex(v)


class Tetris(Activity):
    def onCreate(self):
        self.timer = None
        self.prefs = SharedPreferences(self.appFullName)
        self.best = self.prefs.get_int("best", 0)
        W = DisplayMetrics.width()
        H = DisplayMetrics.pct_of_height(92)
        self.cs = min((H - 26) // ROWS, (W - 8) // COLS)
        self.ox = (W - self.cs * COLS) // 2
        self.oy = 24
        self.screen = lv.obj()
        self.screen.set_style_bg_color(_c(0x101018), 0)
        self.screen.set_style_pad_all(0, 0)
        self.screen.remove_flag(lv.obj.FLAG.SCROLLABLE)
        self.screen.add_flag(lv.obj.FLAG.CLICKABLE)
        self.screen.add_event_cb(self.on_touch, lv.EVENT.ALL, None)
        self.hud = lv.label(self.screen)
        self.hud.set_pos(6, 2)
        self.hud.set_style_text_color(_c(0xFFFFFF), 0)
        self.msg = lv.label(self.screen)
        self.msg.set_style_text_color(_c(0xFFFF66), 0)
        self.msg.set_pos(self.ox + 8, self.oy + self.cs * 8)
        self.cells = []
        for i in range(COLS * ROWS):
            o = lv.obj(self.screen)
            o.set_size(self.cs - 1, self.cs - 1)
            o.set_pos(self.ox + (i % COLS) * self.cs, self.oy + (i // COLS) * self.cs)
            o.set_style_radius(2, 0)
            o.set_style_border_width(0, 0)
            o.set_style_pad_all(0, 0)
            o.set_style_bg_color(_c(0x1C1C2A), 0)
            o.remove_flag(lv.obj.FLAG.SCROLLABLE)
            o.remove_flag(lv.obj.FLAG.CLICKABLE)
            self.cells.append(o)
        self.shown = [-1] * (COLS * ROWS)
        self.setContentView(self.screen)
        self.new_game()

    def new_game(self):
        self.board = [0] * (COLS * ROWS)
        self.score = 0
        self.over = False
        self.acc = 0
        self.speed = 600
        self.spawn()
        self.msg.set_text("")
        self.draw()

    def spawn(self):
        self.k = random.randrange(7)
        self.blk = list(SHAPES[self.k])
        self.px = 3
        self.py = 0
        if not self.fits(self.blk, self.px, self.py):
            self.over = True
            if self.score > self.best:
                self.best = self.score
                e = self.prefs.edit()
                e.put_int("best", self.best)
                e.commit()
            self.msg.set_text("Game over - tap")

    def fits(self, blk, px, py):
        for (x, y) in blk:
            gx = x + px
            gy = y + py
            if gx < 0 or gx >= COLS or gy >= ROWS:
                return False
            if gy >= 0 and self.board[gy * COLS + gx]:
                return False
        return True

    def rotate(self):
        if self.k == 3:
            return
        n = 3 if self.k != 0 else 4
        r = [(n - 1 - y, x) for (x, y) in self.blk]
        for kick in (0, -1, 1, -2, 2):
            if self.fits(r, self.px + kick, self.py):
                self.blk = r
                self.px += kick
                return

    def step(self):
        if self.fits(self.blk, self.px, self.py + 1):
            self.py += 1
            return
        for (x, y) in self.blk:
            gy = y + self.py
            if gy >= 0:
                self.board[gy * COLS + x + self.px] = self.k + 1
        rows = [r for r in range(ROWS) if all(self.board[r * COLS:(r + 1) * COLS])]
        for r in rows:
            del self.board[r * COLS:(r + 1) * COLS]
            self.board[0:0] = [0] * COLS
        self.score += (0, 100, 300, 500, 800)[len(rows)]
        self.speed = max(120, 600 - self.score // 5)
        self.spawn()

    def on_touch(self, event):
        from mpos import InputManager
        code = event.get_code()
        if code == lv.EVENT.PRESSED:
            self.sx, self.sy = InputManager.pointer_xy()
            self.lx = self.sx
            self.moved = False
            if self.over:
                self.new_game()
                self.moved = True
        elif code == lv.EVENT.PRESSING and not self.moved or code == lv.EVENT.PRESSING:
            x, y = InputManager.pointer_xy()
            if self.over:
                return
            while x - self.lx > self.cs:
                self.lx += self.cs
                self.moved = True
                if self.fits(self.blk, self.px + 1, self.py):
                    self.px += 1
            while self.lx - x > self.cs:
                self.lx -= self.cs
                self.moved = True
                if self.fits(self.blk, self.px - 1, self.py):
                    self.px -= 1
            if y - self.sy > 40:
                self.moved = True
                self.sy = y
                self.step()
            self.draw()
        elif code == lv.EVENT.RELEASED:
            if not self.moved and not self.over:
                self.rotate()
                self.draw()

    def onResume(self, s):
        self.last = time.ticks_ms()
        self.timer = lv.timer_create(self.frame, 30, None)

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
        self.acc += time.ticks_diff(now, self.last)
        self.last = now
        if self.over:
            return
        if self.acc >= self.speed:
            self.acc = 0
            self.step()
            self.draw()

    def draw(self):
        self.hud.set_text("Score %d   Best %d" % (self.score, self.best))
        grid = list(self.board)
        if not self.over:
            for (x, y) in self.blk:
                gy = y + self.py
                if gy >= 0:
                    grid[gy * COLS + x + self.px] = self.k + 1
        for i in range(COLS * ROWS):
            v = grid[i]
            if v != self.shown[i]:
                self.shown[i] = v
                self.cells[i].set_style_bg_color(_c(SC[v - 1] if v else 0x1C1C2A), 0)
