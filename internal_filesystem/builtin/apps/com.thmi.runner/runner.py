import time
import random
import lvgl as lv
from mpos import Activity, DisplayMetrics, SharedPreferences

GRAV = 0.55
JUMP = -9.6
HERO_W = 16
HERO_H = 22


def _col(v):
    return lv.color_hex(v)


def _rect(parent, w, h, color, r=0):
    o = lv.obj(parent)
    o.set_size(w, h)
    o.set_style_radius(r, 0)
    o.set_style_bg_color(color, 0)
    o.set_style_border_width(0, 0)
    o.set_style_pad_all(0, 0)
    o.remove_flag(lv.obj.FLAG.SCROLLABLE)
    o.remove_flag(lv.obj.FLAG.CLICKABLE)
    return o


class Runner(Activity):
    def onCreate(self):
        self.timer = None
        self.prefs = SharedPreferences(self.appFullName)
        self.best = self.prefs.get_int("best", 0)
        self.W = DisplayMetrics.width()
        self.H = DisplayMetrics.pct_of_height(92)
        W, H = self.W, self.H
        self.ground = H - 40
        self.screen = lv.obj()
        self.screen.set_style_bg_color(_col(0x5CB8F0), 0)
        self.screen.set_style_pad_all(0, 0)
        self.screen.remove_flag(lv.obj.FLAG.SCROLLABLE)
        self.screen.add_flag(lv.obj.FLAG.CLICKABLE)
        self.screen.add_event_cb(self.on_touch, lv.EVENT.ALL, None)

        self.earth = _rect(self.screen, W, 40, _col(0x7A4A1E))
        self.earth.set_pos(0, self.ground)
        self.grass = _rect(self.screen, W, 6, _col(0x3CB043))
        self.grass.set_pos(0, self.ground)

        # pool of obstacles (blocks), coins, gaps
        self.blocks = [_rect(self.screen, 20, 28, _col(0xB5651D), 2) for _ in range(3)]
        self.coins = [_rect(self.screen, 10, 10, _col(0xFFD700), 10) for _ in range(3)]
        self.gaps = [_rect(self.screen, 50, 40, _col(0x5CB8F0)) for _ in range(2)]
        self.hero = _rect(self.screen, HERO_W, HERO_H, _col(0xE03030), 4)
        self.cap = _rect(self.screen, HERO_W, 6, _col(0xFFFFFF), 3)

        self.hud = lv.label(self.screen)
        self.hud.set_style_text_color(_col(0x000000), 0)
        self.hud.set_pos(6, 2)
        self.msg = lv.label(self.screen)
        self.msg.set_style_text_color(_col(0x000000), 0)
        self.setContentView(self.screen)
        self.held = False
        self.new_game()

    def new_game(self):
        self.state = 0
        self.score = 0
        self.speed = 3.2
        self.hx = 50.0
        self.hy = float(self.ground - HERO_H)
        self.vy = 0.0
        self.ongr = True
        self.dist = 0.0
        x = self.W + 60
        for b in self.blocks:
            b.set_pos(-100, -100)
        self.bx = [-100.0] * 3
        self.cx = [-100.0] * 3
        self.gx = [-200.0] * 2
        self.next_spawn = self.W + 80.0
        self.msg.set_text("Tap to jump")
        self.msg.set_pos(self.W // 2 - 40, 60)
        self.draw()

    def on_touch(self, event):
        code = event.get_code()
        if code == lv.EVENT.PRESSED:
            self.held = True
            if self.state == 0:
                self.state = 1
                self.msg.set_text("")
            elif self.state == 2:
                self.new_game()
                return
            if self.ongr:
                self.vy = JUMP
                self.ongr = False
        elif code == lv.EVENT.RELEASED or code == lv.EVENT.PRESS_LOST:
            self.held = False

    def onResume(self, screen):
        self.last = time.ticks_ms()
        self.timer = lv.timer_create(self.frame, 25, None)

    def onPause(self, screen):
        self.stop()

    def onDestroy(self, screen):
        self.stop()

    def stop(self):
        if self.timer:
            self.timer.delete()
            self.timer = None

    def spawn(self):
        r = random.randrange(10)
        x = self.next_spawn
        if r < 5:
            for i in range(3):
                if self.bx[i] < -60:
                    self.bx[i] = x
                    break
            gap = 130
        elif r < 8:
            for i in range(2):
                if self.gx[i] < -80:
                    self.gx[i] = x
                    break
            gap = 170
        else:
            gap = 110
        for i in range(3):
            if self.cx[i] < -20:
                self.cx[i] = x + 40
                break
        self.next_spawn = x + gap + random.randrange(60)

    def frame(self, t):
        now = time.ticks_ms()
        dt = time.ticks_diff(now, self.last) / 25.0
        self.last = now
        if dt > 3:
            dt = 3
        if self.state != 1:
            return
        v = self.speed * dt
        self.dist += v
        self.speed += 0.0006 * dt
        self.next_spawn -= v
        for i in range(3):
            self.bx[i] -= v
            self.cx[i] -= v
        for i in range(2):
            self.gx[i] -= v
        if self.next_spawn < self.W:
            self.spawn()

        g = GRAV * (0.55 if (self.held and self.vy < 0) else 1.0)
        self.vy += g * dt
        self.hy += self.vy * dt
        floor = self.ground - HERO_H
        over_gap = False
        for i in range(2):
            if self.gx[i] < self.hx + HERO_W - 4 and self.gx[i] + 50 > self.hx + 4:
                over_gap = True
        if self.hy >= floor and not over_gap:
            self.hy = float(floor)
            self.vy = 0.0
            self.ongr = True
        elif over_gap and self.hy >= floor:
            self.ongr = False
        dead = self.hy > self.H + 10
        for i in range(3):
            if self.bx[i] < self.hx + HERO_W - 2 and self.bx[i] + 20 > self.hx + 2:
                if self.hy + HERO_H > self.ground - 28 + 2:
                    dead = True
            if self.cx[i] < self.hx + HERO_W and self.cx[i] + 10 > self.hx:
                if self.hy < self.ground - 6 and self.hy + HERO_H > self.ground - 70 and self.cy_hit(i):
                    self.score += 10
                    self.cx[i] = -100.0
        self.score_d = int(self.dist / 10)
        if dead:
            self.state = 2
            total = self.score + self.score_d
            if total > self.best:
                self.best = total
                e = self.prefs.edit()
                e.put_int("best", total)
                e.commit()
            self.msg.set_text("Game over - tap")
            self.msg.set_pos(self.W // 2 - 50, 60)
        self.draw()

    def cy_hit(self, i):
        # coins float 30px above the ground
        cy = self.ground - 30
        return self.hy < cy + 10 and self.hy + HERO_H > cy

    def draw(self):
        total = self.score + int(self.dist / 10)
        self.hud.set_text("Score %d   Best %d" % (total, self.best))
        for i in range(3):
            self.blocks[i].set_pos(int(self.bx[i]), self.ground - 28)
            self.coins[i].set_pos(int(self.cx[i]), self.ground - 30)
        for i in range(2):
            self.gaps[i].set_pos(int(self.gx[i]), self.ground)
        self.hero.set_pos(int(self.hx), int(self.hy))
        self.cap.set_pos(int(self.hx), int(self.hy))
