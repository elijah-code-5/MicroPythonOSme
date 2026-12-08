import time
import random
import lvgl as lv
from mpos import Activity, DisplayMetrics, SharedPreferences

CELL = 16


def _col(v):
    return lv.color_hex(v)


def _rect(parent, w, h, color, r=3):
    o = lv.obj(parent)
    o.set_size(w, h)
    o.set_style_radius(r, 0)
    o.set_style_bg_color(color, 0)
    o.set_style_border_width(0, 0)
    o.set_style_pad_all(0, 0)
    o.remove_flag(lv.obj.FLAG.SCROLLABLE)
    o.remove_flag(lv.obj.FLAG.CLICKABLE)
    return o


class Snake(Activity):
    def onCreate(self):
        self.timer = None
        self.prefs = SharedPreferences(self.appFullName)
        self.best = self.prefs.get_int("best", 0)
        self.screen = lv.obj()
        self.screen.set_style_bg_color(_col(0x10241A), 0)
        self.screen.set_style_pad_all(0, 0)
        self.screen.remove_flag(lv.obj.FLAG.SCROLLABLE)
        self.screen.add_flag(lv.obj.FLAG.CLICKABLE)
        self.screen.add_event_cb(self.on_touch, lv.EVENT.ALL, None)

        W = DisplayMetrics.width()
        H = DisplayMetrics.pct_of_height(92)
        self.top = 22
        self.cols = W // CELL
        self.rows = (H - self.top) // CELL
        self.ox = (W - self.cols * CELL) // 2
        self.W = W

        self.hud = lv.label(self.screen)
        self.hud.set_style_text_color(_col(0xFFFFFF), 0)
        self.hud.set_pos(6, 2)
        self.msg = lv.label(self.screen)
        self.msg.set_style_text_color(_col(0xFFFF66), 0)

        n = self.cols * self.rows
        self.pool = [_rect(self.screen, CELL - 2, CELL - 2, _col(0x3CDC6E)) for _ in range(n)]
        for o in self.pool:
            o.add_flag(lv.obj.FLAG.HIDDEN)
        self.food = _rect(self.screen, CELL - 2, CELL - 2, _col(0xFF4040), CELL)
        self.setContentView(self.screen)
        self.sx = self.sy = 0
        self.new_game()

    def new_game(self):
        cx = self.cols // 2
        cy = self.rows // 2
        self.body = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.dx, self.dy = 1, 0
        self.ndx, self.ndy = 1, 0
        self.score = 0
        self.state = 0
        self.interval = 160
        self.acc = 0
        self.place_food()
        self.msg.set_text("Swipe to start")
        self.msg.set_pos(int(self.W / 2 - 50), int(self.top + self.rows * CELL / 2 + 30))
        self.draw()

    def place_food(self):
        while True:
            f = (random.randrange(self.cols), random.randrange(self.rows))
            if f not in self.body:
                self.fx, self.fy = f
                return

    def on_touch(self, event):
        code = event.get_code()
        if code == lv.EVENT.PRESSED:
            from mpos import InputManager
            self.sx, self.sy = InputManager.pointer_xy()
            self.swiped = False
            if self.state == 2:
                self.new_game()
        elif code == lv.EVENT.PRESSING and not self.swiped:
            from mpos import InputManager
            x, y = InputManager.pointer_xy()
            ddx = x - self.sx
            ddy = y - self.sy
            if abs(ddx) > 18 or abs(ddy) > 18:
                if abs(ddx) > abs(ddy):
                    nd = (1 if ddx > 0 else -1, 0)
                else:
                    nd = (0, 1 if ddy > 0 else -1)
                if nd[0] != -self.dx or nd[1] != -self.dy:
                    self.ndx, self.ndy = nd
                    if self.state == 0:
                        self.state = 1
                        self.msg.set_text("")
                self.swiped = True

    def onResume(self, screen):
        self.last = time.ticks_ms()
        self.timer = lv.timer_create(self.frame, 30, None)

    def onPause(self, screen):
        self.stop()

    def onDestroy(self, screen):
        self.stop()

    def stop(self):
        if self.timer:
            self.timer.delete()
            self.timer = None

    def frame(self, t):
        now = time.ticks_ms()
        self.acc += time.ticks_diff(now, self.last)
        self.last = now
        if self.state != 1:
            return
        if self.acc < self.interval:
            return
        self.acc = 0
        self.dx, self.dy = self.ndx, self.ndy
        hx, hy = self.body[0]
        nx = hx + self.dx
        ny = hy + self.dy
        if nx < 0 or ny < 0 or nx >= self.cols or ny >= self.rows or (nx, ny) in self.body[:-1]:
            self.state = 2
            if self.score > self.best:
                self.best = self.score
                e = self.prefs.edit()
                e.put_int("best", self.best)
                e.commit()
            self.msg.set_text("Game over - tap")
            self.msg.set_pos(int(self.W / 2 - 50), int(self.top + self.rows * CELL / 2 + 30))
            self.draw()
            return
        self.body.insert(0, (nx, ny))
        if nx == self.fx and ny == self.fy:
            self.score += 10
            if self.interval > 70:
                self.interval -= 4
            self.place_food()
        else:
            self.body.pop()
        self.draw()

    def draw(self):
        self.hud.set_text("Score %d   Best %d" % (self.score, self.best))
        for i, o in enumerate(self.pool):
            if i < len(self.body):
                x, y = self.body[i]
                o.set_pos(self.ox + x * CELL + 1, self.top + y * CELL + 1)
                o.remove_flag(lv.obj.FLAG.HIDDEN)
            else:
                o.add_flag(lv.obj.FLAG.HIDDEN)
        self.food.set_pos(self.ox + self.fx * CELL + 1, self.top + self.fy * CELL + 1)
