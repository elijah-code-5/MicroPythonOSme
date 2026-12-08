import math
import time
import lvgl as lv
from mpos import Activity, DisplayMetrics, SharedPreferences

BALL_R = 5
SUBSTEPS = 3
GRAVITY = 0.36
MAX_SPEED = 10.5
REST_ANGLE = 24.0
UP_ANGLE = -32.0
SEG = 7


def _col(v):
    return lv.color_hex(v)


def _dot(parent, size, color):
    o = lv.obj(parent)
    o.set_size(size, size)
    o.set_style_radius(size, 0)
    o.set_style_bg_color(color, 0)
    o.set_style_border_width(0, 0)
    o.set_style_pad_all(0, 0)
    o.remove_flag(lv.obj.FLAG.SCROLLABLE)
    o.remove_flag(lv.obj.FLAG.CLICKABLE)
    return o


class Pinball(Activity):
    def onCreate(self):
        self.timer = None
        self.last = 0
        self.down = False
        self.tx = 0
        self.ty = 0
        self.state = 0          # 0 ready, 1 playing, 2 game over
        self.score = 0
        self.balls = 3
        self.bx = self.by = self.vx = self.vy = 0.0
        self.fl_l = self.fl_r = REST_ANGLE
        self.flash = [0, 0, 0]

        self.prefs = SharedPreferences(self.appFullName)
        self.best = self.prefs.get_int("best", 0)

        self.screen = lv.obj()
        self.screen.set_style_bg_color(_col(0x0A0E28), 0)
        self.screen.set_style_pad_all(0, 0)
        self.screen.remove_flag(lv.obj.FLAG.SCROLLABLE)
        self.screen.add_flag(lv.obj.FLAG.CLICKABLE)
        self.screen.add_event_cb(self.on_touch, lv.EVENT.ALL, None)

        self.W = DisplayMetrics.width()
        self.H = DisplayMetrics.pct_of_height(92)
        W, H = self.W, self.H

        self.hud = lv.label(self.screen)
        self.hud.set_style_text_color(_col(0xFFFFFF), 0)
        self.hud.set_pos(6, 2)
        self.hud.set_text("")

        self.msg = lv.label(self.screen)
        self.msg.set_style_text_color(_col(0xFFFF66), 0)
        self.msg.set_text("")

        # geometry
        self.left_x = 5
        self.right_x = W - 5
        self.top_y = 22
        self.flip_len = W * 0.18
        self.lpx = W * 0.30
        self.rpx = W * 0.70
        self.fy = H - 30
        self.guide_y = H * 0.66
        self.bumps = [
            (W * 0.30, H * 0.30, 15),
            (W * 0.70, H * 0.30, 15),
            (W * 0.50, H * 0.46, 15),
        ]

        # static guide rails (dots)
        rail = _col(0x1E90FF)
        for (x0, y0, x1, y1) in (
            (self.left_x, self.guide_y, self.lpx, self.fy),
            (self.right_x, self.guide_y, self.rpx, self.fy),
        ):
            n = 14
            for i in range(n + 1):
                d = _dot(self.screen, 4, rail)
                d.set_pos(int(x0 + (x1 - x0) * i / n) - 2, int(y0 + (y1 - y0) * i / n) - 2)
        wall = _col(0x1E90FF)
        for y in range(self.top_y, int(self.guide_y), 6):
            d = _dot(self.screen, 3, wall)
            d.set_pos(self.left_x - 1, y)
            d2 = _dot(self.screen, 3, wall)
            d2.set_pos(self.right_x - 1, y)
        for x in range(self.left_x, self.right_x, 6):
            d = _dot(self.screen, 3, wall)
            d.set_pos(x, self.top_y - 1)

        self.bump_objs = []
        for (bx, by, r) in self.bumps:
            o = _dot(self.screen, r * 2, _col(0xC8285A))
            o.set_pos(int(bx - r), int(by - r))
            self.bump_objs.append(o)

        self.fl_objs_l = [_dot(self.screen, 8, _col(0xFFD84A)) for _ in range(SEG)]
        self.fl_objs_r = [_dot(self.screen, 8, _col(0xFFD84A)) for _ in range(SEG)]
        self.ball = _dot(self.screen, BALL_R * 2, _col(0xFFFFFF))

        self.setContentView(self.screen)
        self.reset_ball()
        self.place_flippers()
        self.update_hud()

    # ---- input ----
    def on_touch(self, event):
        code = event.get_code()
        if code == lv.EVENT.PRESSED or code == lv.EVENT.PRESSING:
            from mpos import InputManager
            x, y = InputManager.pointer_xy()
            self.tx = x
            self.ty = y
            if code == lv.EVENT.PRESSED:
                if self.state == 0:
                    self.state = 1
                    self.msg.set_text("")
                elif self.state == 2:
                    self.new_game()
            self.down = True
        elif code == lv.EVENT.RELEASED or code == lv.EVENT.PRESS_LOST:
            self.down = False

    # ---- lifecycle ----
    def onResume(self, screen):
        self.last = time.ticks_ms()
        self.timer = lv.timer_create(self.frame, 25, None)

    def onPause(self, screen):
        self.stop_timer()

    def onDestroy(self, screen):
        self.stop_timer()

    def stop_timer(self):
        if self.timer:
            self.timer.delete()
            self.timer = None

    # ---- game ----
    def new_game(self):
        self.score = 0
        self.balls = 3
        self.state = 0
        self.reset_ball()
        self.update_hud()

    def reset_ball(self):
        self.bx = self.W / 2
        self.by = self.top_y + 20
        self.vx = 0.8
        self.vy = 0.0
        self.msg.set_text("Tap to launch")
        self.msg.set_pos(int(self.W / 2 - 50), int(self.H * 0.55))

    def update_hud(self):
        self.hud.set_text("Score %d   Balls %d   Best %d" % (self.score, self.balls, self.best))

    def place_flippers(self):
        la = math.radians(self.fl_l)
        ra = math.radians(self.fl_r)
        n = SEG - 1
        for i in range(SEG):
            f = i / n
            lx = self.lpx + math.cos(la) * self.flip_len * f
            ly = self.fy + math.sin(la) * self.flip_len * f
            rx = self.rpx - math.cos(ra) * self.flip_len * f
            ry = self.fy + math.sin(ra) * self.flip_len * f
            self.fl_objs_l[i].set_pos(int(lx) - 4, int(ly) - 4)
            self.fl_objs_r[i].set_pos(int(rx) - 4, int(ry) - 4)

    def seg_hit(self, ax, ay, bx, by, bounce, kick):
        dx = bx - ax
        dy = by - ay
        t = ((self.bx - ax) * dx + (self.by - ay) * dy) / (dx * dx + dy * dy)
        if t < 0:
            t = 0
        elif t > 1:
            t = 1
        cx = ax + t * dx
        cy = ay + t * dy
        nx = self.bx - cx
        ny = self.by - cy
        d2 = nx * nx + ny * ny
        if d2 >= BALL_R * BALL_R:
            return False
        d = math.sqrt(d2)
        if d < 0.001:
            nx, ny = -dy, dx
            d = math.sqrt(nx * nx + ny * ny)
        nx /= d
        ny /= d
        self.bx = cx + nx * BALL_R
        self.by = cy + ny * BALL_R
        vn = self.vx * nx + self.vy * ny
        if vn < 0:
            self.vx -= (1 + bounce) * vn * nx
            self.vy -= (1 + bounce) * vn * ny
        self.vx += nx * kick
        self.vy += ny * kick
        return True

    def frame(self, timer):
        now = time.ticks_ms()
        dt = time.ticks_diff(now, self.last) / 16.7
        self.last = now
        if dt > 3:
            dt = 3

        left = self.down and self.tx < self.W / 2
        right = self.down and self.tx >= self.W / 2
        tl = UP_ANGLE if left else REST_ANGLE
        tr = UP_ANGLE if right else REST_ANGLE
        ol, orr = self.fl_l, self.fl_r
        k = min(1.0, 0.55 * dt)
        self.fl_l += (tl - self.fl_l) * k
        self.fl_r += (tr - self.fl_r) * k
        move_l = left and abs(self.fl_l - ol) > 1.0
        move_r = right and abs(self.fl_r - orr) > 1.0
        self.place_flippers()

        if self.state == 1:
            la = math.radians(self.fl_l)
            ra = math.radians(self.fl_r)
            ltx = self.lpx + math.cos(la) * self.flip_len
            lty = self.fy + math.sin(la) * self.flip_len
            rtx = self.rpx - math.cos(ra) * self.flip_len
            rty = self.fy + math.sin(ra) * self.flip_len
            step = dt / SUBSTEPS
            for _ in range(SUBSTEPS):
                self.vy += GRAVITY * step
                self.bx += self.vx * step
                self.by += self.vy * step
                if self.bx < self.left_x + BALL_R:
                    self.bx = self.left_x + BALL_R
                    self.vx = abs(self.vx) * 0.8
                if self.bx > self.right_x - BALL_R:
                    self.bx = self.right_x - BALL_R
                    self.vx = -abs(self.vx) * 0.8
                if self.by < self.top_y + BALL_R:
                    self.by = self.top_y + BALL_R
                    self.vy = abs(self.vy) * 0.8
                self.seg_hit(self.left_x, self.guide_y, self.lpx, self.fy, 0.4, 0)
                self.seg_hit(self.right_x, self.guide_y, self.rpx, self.fy, 0.4, 0)
                self.seg_hit(self.lpx, self.fy, ltx, lty, 0.3, 2.6 if move_l else 0)
                self.seg_hit(self.rpx, self.fy, rtx, rty, 0.3, 2.6 if move_r else 0)
                for i in range(3):
                    cx, cy, r = self.bumps[i]
                    dx = self.bx - cx
                    dy = self.by - cy
                    dd = math.sqrt(dx * dx + dy * dy)
                    rr = r + BALL_R
                    if 0.01 < dd < rr:
                        nx = dx / dd
                        ny = dy / dd
                        self.bx = cx + nx * rr
                        self.by = cy + ny * rr
                        vn = self.vx * nx + self.vy * ny
                        if vn < 0:
                            self.vx -= 2 * vn * nx
                            self.vy -= 2 * vn * ny
                        self.vx += nx * 2.4
                        self.vy += ny * 2.4
                        self.score += 100
                        self.flash[i] = 6
                        self.update_hud()
                sp = math.sqrt(self.vx * self.vx + self.vy * self.vy)
                if sp > MAX_SPEED:
                    self.vx *= MAX_SPEED / sp
                    self.vy *= MAX_SPEED / sp
            if self.by > self.H + 12:
                self.balls -= 1
                if self.balls <= 0:
                    self.state = 2
                    if self.score > self.best:
                        self.best = self.score
                        e = self.prefs.edit()
                        e.put_int("best", self.best)
                        e.commit()
                    self.msg.set_text("Game over - tap to play again")
                    self.msg.set_pos(int(self.W / 2 - 90), int(self.H * 0.55))
                else:
                    self.state = 0
                    self.reset_ball()
                self.update_hud()

        for i in range(3):
            if self.flash[i] > 0:
                self.flash[i] -= 1
                self.bump_objs[i].set_style_bg_color(_col(0xFFFFFF), 0)
            else:
                self.bump_objs[i].set_style_bg_color(_col(0xC8285A), 0)
        self.ball.set_pos(int(self.bx - BALL_R), int(self.by - BALL_R))
