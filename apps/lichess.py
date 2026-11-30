import gc
import time

from apps._common import (
    C_ACCENT,
    C_TEXT,
    C_WARN,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_screen,
    print_exc_safe,
    screen_refresh,
)
from apps import _chess, _net
from apps._pieces import SPRITES

TITLE = "Lichess"
DESC = "board:play - WASD Cursor, I Zug, K Menue, L halten = exit"

SQ = 16
PX = 128

BG = 0
LIGHT = 1
DARK = 2
PW = 3
PWS = 4
PB = 5
PBS = 6
OUT = 7
HL_LAST = 8
HL_SEL = 9
HL_CHECK = 10
HL_TGT = 11
PANEL = 12
TXT = 13
ACC = 14
WARN = 15
CUR = 16
BOX = 17

PAL_COLORS = {
    BG: 0x0B0F0A,
    LIGHT: 0xEEEED2,
    DARK: 0x769656,
    PW: 0xF8F8F8,
    PWS: 0xB8B8B8,
    PB: 0x23232A,
    PBS: 0x5A5A66,
    OUT: 0x141414,
    HL_LAST: 0xC8D94E,
    HL_SEL: 0xF6F669,
    HL_CHECK: 0xE23B2E,
    HL_TGT: 0x141414,
    PANEL: 0x101510,
    TXT: 0xFFB040,
    ACC: 0xFFA028,
    WARN: 0xFF4020,
    CUR: 0xFFFFFF,
    BOX: 0x1C241C,
}

CMAP = {"o": OUT, "W": PW, "w": PWS, "B": PB, "b": PBS}

TIMES = [("10+0", 10, 0), ("10+5", 10, 5), ("15+10", 15, 10), ("30+0", 30, 0), ("30+20", 30, 20)]

CHAL_FLAT = "abcdefghijklmnopqrstuvwxyz0123456789-_."

RESULT_TEXT = {
    "mate": "Matt",
    "resign": "Aufgabe",
    "stalemate": "Patt",
    "timeout": "Zeit ueber",
    "outoftime": "Zeit ueber",
    "draw": "Remis",
    "cheat": "Cheat",
    "noStart": "nicht gestartet",
    "unknownFinish": "unbekannt",
    "variantEnd": "Varianten-Ende",
}

PLAYING = ("started", "created")


def fmt_clock(ms):
    if ms < 0:
        ms = 0
    s = ms // 1000
    if s >= 60:
        return "%d:%02d" % (s // 60, s % 60)
    return "%d.%d" % (s, (ms % 1000) // 100)


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1.0 - (1.0 - p) ** 3


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        self.display = ctx["display"]
        self.pad = Pad(ctx["buttons"])
        self.client = _net.Client()
        self.g, self.bmp, self.pal = make_screen(self.display, 256)
        for k in PAL_COLORS:
            self.pal[k] = PAL_COLORS[k]
        self.screen = "boot"
        self.boot_step = 0
        self.me_id = ""
        self.me_name = ""
        self.me_rating = 0
        self.msg = ""
        self.msg_until = 0.0
        self.menu_rows = []
        self.menu_sel = 0
        self.wait_mode = ""
        self.wait_stream = None
        self.wait_backoff = 1.0
        self.wait_retry_at = 0.0
        self.wait_label = ""
        self.chal_ev = None
        self.chal_text = ""
        self.chal_idx = 0
        self.chal_pending_id = ""
        self.retry_at = 0.0
        self.ready = False
        self.game_id = ""
        self.my_color = "w"
        self.flip = False
        self.opp_name = ""
        self.my_name = ""
        self.opp_rating = 0
        self.my_rating = 0
        self.rating_diff = 0
        self.base_fen = _chess.START_FEN
        self.pos = _chess.parse_fen(_chess.START_FEN)
        self.applied = 0
        self.last_from = -1
        self.last_to = -1
        self.wtime = 0
        self.btime = 0
        self.winc = 0
        self.binc = 0
        self.clock_t = 0.0
        self.status = "started"
        self.winner = None
        self.wdraw = False
        self.bdraw = False
        self.wtakeback = False
        self.btakeback = False
        self.opp_gone = False
        self.stream = None
        self.conn = False
        self.retry_at = 0.0
        self.backoff = 1.0
        self.pending = ""
        self.pending_count = 0
        self.selected = -1
        self.sel_moves = []
        self.targets = set()
        self.cursor = 52
        self.rep = {}
        self.menu_open = False
        self.menu_items = []
        self.menu_idx = 0
        self.promo = None
        self.promo_sel = 0
        self.arm_until = 0.0
        self.last_claim = 0.0
        self.over_at = 0.0
        self.result_txt = ""
        self.drawn = [None] * 64
        self.anim = None
        self.need_full = True
        self.last_clock_txt = ("", "")
        self.last_spin = -1
        self.all_labels = []
        self.l_title = self._lab(2, 10, TXT)
        self.l_stat = self._lab(2, 24, ACC)
        self.l_rows = [self._lab(2, 40 + i * 12, TXT) for i in range(8)]
        self.l_msg = self._lab(2, 120, WARN)
        self.l_co = self._lab(PX + 1, 10, TXT)
        self.l_no = self._lab(PX + 1, 20, ACC)
        self.l_fl = self._lab(PX + 1, 31, WARN)
        self.l_lm = self._lab(PX + 1, 46, ACC)
        self.l_mn = self._lab(PX + 1, 56, TXT)
        self.l_cm = self._lab(PX + 1, 110, TXT)
        self.l_nm = self._lab(PX + 1, 100, ACC)
        self.l_cn = self._lab(PX + 24, 2, WARN)
        self.l_big = self._lab(20, 50, TXT)
        self.l_sub = self._lab(20, 64, ACC)
        self.show_labels(self.l_title, self.l_stat, self.l_msg)
        self.set_msg("WLAN verbinden...")
        screen_refresh(self.display)

    def _lab(self, x, y, color):
        lb = make_label("", x, y, color)
        self.all_labels.append(lb)
        return lb

    def show_labels(self, *labels):
        for lb in self.all_labels:
            try:
                self.g.remove(lb)
            except Exception:
                pass
        for lb in labels:
            self.g.append(lb)

    def set_msg(self, text, dur=3.0):
        self.msg = text
        self.msg_until = time.monotonic() + dur

    def beep(self, freq, dur=0.07, vol=0.5):
        try:
            import synthio

            mixer = self.ctx.get("mixer")
            astart = self.ctx.get("audio_start")
            if mixer is None:
                return
            if astart is not None:
                astart()
            n = synthio.Note(
                frequency=freq,
                envelope=synthio.Envelope(attack_time=0.005, decay_time=dur * 0.6, sustain_level=vol, release_time=0.05),
            )
            mixer.voice[0].play(n)
        except Exception:
            pass

    def api(self, method, path, form=None):
        return self.client.json_request(method, path, form)

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < WIDTH and 0 <= yy < HEIGHT:
                    self.bmp[xx, yy] = c

    def cell(self, sq):
        r = sq >> 3
        f = sq & 7
        if self.flip:
            return (7 - f) * SQ, (7 - r) * SQ
        return f * SQ, r * SQ

    def draw_sprite(self, px, py, rows):
        for r in range(16):
            row = rows[r]
            for c in range(16):
                ch = row[c]
                if ch != ".":
                    x = px + c
                    y = py + r
                    if 0 <= x < PX and 0 <= y < 128:
                        self.bmp[x, y] = CMAP[ch]

    def draw_square(self, sq, piece, hl):
        cx, cy = self.cell(sq)
        r = sq >> 3
        f = sq & 7
        base = LIGHT if (r + f) % 2 == 0 else DARK
        if hl & 4:
            base = HL_CHECK
        elif hl & 2:
            base = HL_SEL
        elif hl & 1:
            base = HL_LAST
        self.rect(cx, cy, SQ, SQ, base)
        if hl & 8 and sq in self.targets:
            if piece:
                for i in range(4, 12):
                    self.bmp[cx + i, cy + 3] = HL_TGT
                    self.bmp[cx + i, cy + 12] = HL_TGT
                    self.bmp[cx + 3, cy + i] = HL_TGT
                    self.bmp[cx + 12, cy + i] = HL_TGT
            else:
                for dy in (-2, -1, 0, 1, 2):
                    for dx in (-2, -1, 0, 1, 2):
                        if dx * dx + dy * dy <= 5:
                            self.bmp[cx + 8 + dx, cy + 8 + dy] = HL_TGT
        if piece:
            self.draw_sprite(cx, cy, SPRITES[piece])
        if hl & 16:
            for i in range(SQ):
                self.bmp[cx + i, cy] = CUR
                self.bmp[cx + i, cy + SQ - 1] = CUR
                self.bmp[cx, cy + i] = CUR
                self.bmp[cx + SQ - 1, cy + i] = CUR

    def invalidate(self, x, y, w, h):
        for sq in range(64):
            cx, cy = self.cell(sq)
            if cx < x + w and cx + SQ > x and cy < y + h and cy + SQ > y:
                self.drawn[sq] = None

    def full_redraw(self):
        self.bmp.fill(BG)
        self.rect(PX, 0, WIDTH - PX, HEIGHT, PANEL)
        self.drawn = [None] * 64
        self.need_full = True

    def render_board(self, t):
        if self.need_full:
            self.full_redraw()
            self.need_full = False
        check_sq = -1
        if self.screen == "game" and self.pos is not None:
            if _chess.in_check(self.pos):
                ksq = self.pos.b.index("K" if self.pos.turn == "w" else "k")
                check_sq = ksq
        skip = ()
        if self.anim is not None:
            skip = (self.anim[0], self.anim[1])
        for sq in range(64):
            if sq in skip:
                continue
            piece = self.pos.b[sq] if self.screen in ("game", "over") and self.pos is not None else ""
            hl = 0
            if sq == self.last_from or sq == self.last_to:
                hl |= 1
            if sq == self.selected:
                hl |= 2
            if sq == check_sq:
                hl |= 4
            if self.selected >= 0 and sq in self.targets:
                hl |= 8
            if sq == self.cursor and self.screen == "game" and int(t * 3) % 2 == 0:
                hl |= 16
            key = (piece, hl)
            if self.drawn[sq] != key:
                self.drawn[sq] = key
                self.draw_square(sq, piece, hl)
        if self.anim is not None:
            frm, to, t0, pchar = self.anim
            d = t - t0
            if d >= 0.22:
                self.anim = None
                self.drawn[frm] = None
                self.drawn[to] = None
            else:
                p = ease_out(d / 0.22)
                x0, y0 = self.cell(frm)
                x1, y1 = self.cell(to)
                for sq in (frm, to):
                    hl = 1
                    if sq == self.selected:
                        hl |= 2
                    self.draw_square(sq, "", hl)
                self.draw_sprite(int(x0 + (x1 - x0) * p), int(y0 + (y1 - y0) * p), SPRITES[pchar])

    def render_spinner(self, t):
        cx, cy = 80, 84
        ang = t * 8.0
        import math

        for i in range(8):
            a = ang + i * 0.785
            x = int(cx + 9 * math.cos(a))
            y = int(cy + 9 * math.sin(a))
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                self.bmp[x, y] = ACC if i < 3 else TXT

    def clear_text_area(self):
        self.rect(0, 0, PX, 34, BG)

    def menu_show(self, title, rows, stat=""):
        self.screen = "menu"
        self.menu_rows = rows
        self.menu_sel = 0
        self.full_redraw()
        self.clear_text_area()
        self.l_title.text = title
        self.l_stat.text = stat
        for i in range(8):
            self.l_rows[i].x = 2
            self.l_rows[i].y = 40 + i * 12
            if i < len(rows):
                mark = ">" if i == self.menu_sel else " "
                self.l_rows[i].text = mark + " " + rows[i]
                self.l_rows[i].color = ACC if i == self.menu_sel else TXT
            else:
                self.l_rows[i].text = ""
        self.show_labels(self.l_title, self.l_stat, self.l_msg, *self.l_rows)

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            self.cleanup()
            return True
        if t >= self.msg_until and self.msg:
            self.msg = ""
            self.l_msg.text = ""
        if self.screen == "boot":
            self.frame_boot(t)
        elif self.screen == "menu":
            self.frame_menu(now, edges, t)
        elif self.screen == "wait":
            self.frame_wait(now, edges, t)
        elif self.screen == "chal":
            self.frame_chal(now, edges, t)
        elif self.screen == "game":
            self.frame_game(now, edges, t)
        elif self.screen == "over":
            self.frame_over(edges, t)
        if self.screen in ("menu", "wait", "chal", "boot"):
            self.l_msg.text = self.msg
            if self.screen == "wait":
                self.render_spinner(t)
            screen_refresh(self.display)
        return False

    def frame_boot(self, t):
        if self.boot_step == 0:
            self.boot_step = 1
            self.l_title.text = "LICHESS"
            self.set_msg("WLAN verbinden...", 30)
            try:
                _net.ensure_wifi()
                self.set_msg("WLAN ok", 30)
            except Exception as e:
                self.set_msg("WLAN FEHLER: %s" % repr(e), 30)
                self.boot_step = 0
                self.retry_at = t + 4.0
                return
        if self.boot_step == 1 and t >= getattr(self, "retry_at", 0.0):
            self.boot_step = 2
            self.set_msg("Account laden...", 30)
            st, me = self.api("GET", "/api/account/me")
            if st == 200 and me:
                self.me_id = str(me.get("id", "")).lower()
                self.me_name = str(me.get("username", "?"))[:10]
                perfs = me.get("perfs") or {}
                rapid = perfs.get("rapid") or {}
                self.me_rating = rapid.get("rating", 0)
                self.set_msg("", 0)
                self.to_menu()
            else:
                self.set_msg("Token pruefen! st=%s" % st, 30)
                self.boot_step = 1
                self.retry_at = t + 4.0

    def to_menu(self):
        rows = [tm[0] for tm in TIMES] + ["Challenge...", "Events warten"]
        st, seeks = self.api("GET", "/api/board/seek")
        if st == 200 and seeks:
            rows = ["Suche abbrechen"] + rows
        self.menu_show("LICHESS  %s %s" % (self.me_name, self.me_rating or ""), rows, "I = starten")

    def frame_menu(self, now, edges, t):
        if "W" in edges or "S" in edges:
            self.menu_sel = (self.menu_sel + (-1 if "W" in edges else 1)) % len(self.menu_rows)
            self.menu_show(self.l_title.text, self.menu_rows, self.l_stat.text)
            self.beep(440, 0.03, 0.2)
        if "I" in edges:
            row = self.menu_rows[self.menu_sel]
            if row == "Suche abbrechen":
                self.api("DELETE", "/api/board/seek")
                self.to_menu()
            elif row == "Challenge...":
                self.chal_text = ""
                self.chal_idx = 0
                self.screen = "chal"
                self.full_redraw()
                self.show_labels(self.l_title, self.l_stat, self.l_msg)
            elif row == "Events warten":
                self.start_wait("events")
            else:
                idx = TIMES.index([x for x in TIMES if x[0] == row][0])
                self.start_wait("seek", TIMES[idx][1], TIMES[idx][2])

    def start_wait(self, mode, minutes=0, inc=0):
        self.wait_mode = mode
        self.wait_minutes = minutes
        self.wait_inc = inc
        self.chal_ev = None
        self.wait_backoff = 1.0
        self.open_wait_stream()
        if mode == "seek":
            self.menu_show("Suche %d+%d" % (minutes, inc), ["J = abbrechen"], "warte auf Gegner...")
        elif mode == "events":
            self.menu_show("Events", ["J = zurueck"], "warte auf Herausforderungen...")
        else:
            self.menu_show("Challenge", ["J = abbrechen"], "warte auf Annahme...")
        self.screen = "wait"

    def open_wait_stream(self):
        try:
            if self.wait_stream is not None:
                self.wait_stream.close()
        except Exception:
            pass
        self.wait_stream = None
        try:
            if self.wait_mode == "seek":
                self.wait_stream = _net.NdjsonStream(
                    self.client, "POST", "/api/board/seek",
                    {"time": str(self.wait_minutes), "increment": str(self.wait_inc), "rated": "false", "color": "random"},
                )
            elif self.wait_mode == "events":
                self.wait_stream = _net.NdjsonStream(self.client, "GET", "/api/stream/event")
            else:
                self.wait_stream = _net.NdjsonStream(self.client, "GET", "/api/stream/event")
        except Exception as e:
            self.wait_stream = None
            self.wait_retry_at = time.monotonic() + self.wait_backoff
            self.wait_backoff = min(self.wait_backoff * 2, 30.0)
            self.set_msg("Stream-Fehler, retry...", 2.0)

    def frame_wait(self, now, edges, t):
        if "J" in edges:
            if self.chal_ev is not None:
                cid = self.chal_ev.get("id", "")
                self.api("POST", "/api/challenge/%s/decline" % cid)
                self.chal_ev = None
                self.set_msg("abgelehnt", 2.0)
            else:
                try:
                    if self.wait_stream is not None:
                        self.wait_stream.close()
                except Exception:
                    pass
                self.wait_stream = None
                if self.wait_mode == "seek":
                    self.api("DELETE", "/api/board/seek")
                if self.wait_mode == "chal":
                    if self.chal_pending_id:
                        self.api("POST", "/api/challenge/%s/cancel" % self.chal_pending_id)
                self.to_menu()
                return
        if self.chal_ev is not None and "I" in edges:
            cid = self.chal_ev.get("id", "")
            st, _ = self.api("POST", "/api/challenge/%s/accept" % cid)
            if st == 200:
                self.set_msg("angenommen!", 2.0)
            self.chal_ev = None
        if self.wait_stream is None:
            if t >= self.wait_retry_at:
                self.open_wait_stream()
            return
        try:
            ev = self.wait_stream.read_event()
        except (EOFError, OSError, RuntimeError):
            try:
                self.wait_stream.close()
            except Exception:
                pass
            self.wait_stream = None
            if self.wait_mode == "seek":
                self.api("DELETE", "/api/board/seek")
            self.wait_retry_at = t + self.wait_backoff
            self.wait_backoff = min(self.wait_backoff * 2, 30.0)
            self.set_msg("verbindung verloren, retry...", 2.0)
            return
        if ev is None:
            return
        et = ev.get("type", "")
        if et == "gameStart":
            game = ev.get("game") or {}
            gid = game.get("id") or game.get("gameId") or ""
            if gid:
                try:
                    self.wait_stream.close()
                except Exception:
                    pass
                self.wait_stream = None
                self.enter_game(gid)
        elif et == "challenge" and self.wait_mode == "events":
            ch = ev.get("challenge") or {}
            challenger = ch.get("challenger") or {}
            tc = ch.get("timeControl") or {}
            self.chal_ev = ch
            self.set_msg("Herausforderung: %s %s" % (str(challenger.get("name", "?"))[:8], tc.get("show", "")), 30.0)
        elif et in ("challengeCanceled", "challengeDeclined") and self.wait_mode == "chal":
            self.set_msg("Challenge abgelehnt", 3.0)
            self.wait_mode = "events"
        self.l_msg.text = self.msg

    def frame_chal(self, now, edges, t):
        n = len(CHAL_FLAT)
        if "W" in edges:
            self.chal_idx = (self.chal_idx - 10) % n
        if "S" in edges:
            self.chal_idx = (self.chal_idx + 10) % n
        if "A" in edges:
            self.chal_idx = (self.chal_idx - 1) % n
        if "D" in edges:
            self.chal_idx = (self.chal_idx + 1) % n
        if "I" in edges:
            if len(self.chal_text) < 20:
                self.chal_text += CHAL_FLAT[self.chal_idx]
                self.beep(660, 0.03, 0.2)
        if "J" in edges and self.chal_text:
            self.chal_text = self.chal_text[:-1]
        if "K" in edges and self.chal_text:
            name = self.chal_text
            minutes, inc = TIMES[0][1], TIMES[0][2]
            st, resp = self.api(
                "POST",
                "/api/board/challenge/%s" % _net._quote(name),
                {"clock.limit": str(minutes * 60), "clock.increment": str(inc), "rated": "false", "color": "random"},
            )
            if st == 200 and resp:
                ch = resp.get("challenge") or resp
                self.chal_pending_id = ch.get("id", "")
                self.start_wait("chal")
                self.set_msg("Challenge an %s gesendet" % name[:10], 3.0)
            else:
                self.set_msg("Challenge fehlgeschlagen st=%s" % st, 3.0)
            return
        self.l_title.text = "Name: " + (self.chal_text or "_")
        self.l_stat.text = "Z:%s A/D+-1 W/S+-10" % CHAL_FLAT[self.chal_idx]
        self.l_msg.text = "I=tippen J=del K=senden"

    def enter_game(self, gid):
        self.game_id = gid
        self.screen = "game"
        self.my_color = "w"
        self.flip = False
        self.opp_name = ""
        self.my_name = self.me_name
        self.opp_rating = 0
        self.rating_diff = 0
        self.base_fen = _chess.START_FEN
        self.pos = _chess.parse_fen(_chess.START_FEN)
        self.applied = 0
        self.last_from = -1
        self.last_to = -1
        self.status = "created"
        self.winner = None
        self.wdraw = self.bdraw = False
        self.wtakeback = self.btakeback = False
        self.opp_gone = False
        self.pending = ""
        self.selected = -1
        self.sel_moves = []
        self.targets = set()
        self.cursor = 52
        self.menu_open = False
        self.promo = None
        self.anim = None
        self.over_at = 0.0
        self.result_txt = ""
        self.conn = False
        self.ready = False
        self.backoff = 1.0
        self.full_redraw()
        self.show_labels(self.l_msg, self.l_co, self.l_no, self.l_fl, self.l_lm, self.l_mn, self.l_cm, self.l_nm, self.l_cn)
        self.set_msg("Spiel %s laden..." % gid, 5.0)
        self.open_game_stream()

    def open_game_stream(self):
        try:
            if self.stream is not None:
                self.stream.close()
        except Exception:
            pass
        self.stream = None
        self.conn = False
        self.ready = False
        try:
            self.stream = _net.NdjsonStream(self.client, "GET", "/api/board/game/stream/%s" % self.game_id)
            self.conn = True
            self.backoff = 1.0
        except Exception:
            self.retry_at = time.monotonic() + self.backoff
            self.backoff = min(self.backoff * 2, 30.0)
            self.set_msg("stream-fehler, retry...", 2.0)

    def handle_full(self, ev):
        white = ev.get("white") or {}
        black = ev.get("black") or {}
        wid = str(white.get("id", "")).lower()
        self.my_color = "w" if wid == self.me_id else "b"
        self.flip = self.my_color == "b"
        opp = black if self.my_color == "w" else white
        me = white if self.my_color == "w" else black
        self.opp_name = str(opp.get("name", "?"))[:5]
        self.my_name = str(me.get("name", self.me_name))[:5]
        self.opp_rating = opp.get("rating", 0) or 0
        self.rating_diff = me.get("ratingDiff", 0) or 0
        self.base_fen = ev.get("initialFen") or "startpos"
        self.pos = _chess.parse_fen(self.base_fen)
        self.applied = 0
        self.last_from = -1
        self.last_to = -1
        self.anim = None
        self.conn = True
        self.ready = True
        self.need_full = True
        state = ev.get("state") or {}
        self.handle_state(state, animate=False)
        self.beep(523, 0.08, 0.4)

    def handle_state(self, ev, animate=True):
        moves = (ev.get("moves") or "").split()
        if len(moves) < self.applied:
            self.pos = _chess.parse_fen(self.base_fen)
            for u in moves:
                m = _chess.parse_uci(self.pos, u)
                if m is not None:
                    self.pos = _chess.apply(self.pos, m)
            self.applied = len(moves)
            self.last_from = -1
            self.last_to = -1
            self.anim = None
            self.need_full = True
        else:
            while self.applied < len(moves):
                u = moves[self.applied]
                m = _chess.parse_uci(self.pos, u)
                if m is None:
                    self.pos = _chess.parse_fen(self.base_fen)
                    for uu in moves:
                        mm = _chess.parse_uci(self.pos, uu)
                        if mm is not None:
                            self.pos = _chess.apply(self.pos, mm)
                    self.applied = len(moves)
                    break
                captured = bool(self.pos.b[m[1]]) or m[3] == "ep"
                self.pos = _chess.apply(self.pos, m)
                self.applied += 1
                self.last_from = m[0]
                self.last_to = m[1]
                if animate:
                    self.anim = (m[0], m[1], time.monotonic(), self.pos.b[m[1]])
                    if _chess.in_check(self.pos):
                        self.beep(880, 0.09, 0.5)
                    elif captured:
                        self.beep(330, 0.08, 0.5)
                    else:
                        self.beep(660, 0.06, 0.45)
        self.wtime = ev.get("wtime", self.wtime)
        self.btime = ev.get("btime", self.btime)
        self.winc = ev.get("winc", self.winc)
        self.binc = ev.get("binc", self.binc)
        self.clock_t = time.monotonic()
        self.status = ev.get("status", "started")
        self.winner = ev.get("winner")
        self.wdraw = bool(ev.get("wdraw", False))
        self.bdraw = bool(ev.get("bdraw", False))
        self.wtakeback = bool(ev.get("wtakeback", False))
        self.btakeback = bool(ev.get("btakeback", False))
        if self.pending and self.applied > self.pending_count:
            self.pending = ""
        if self.status not in PLAYING and self.over_at == 0.0:
            self.over_at = time.monotonic() + 1.2

    def handle_event(self, ev):
        et = ev.get("type", "")
        if et == "gameFull":
            self.handle_full(ev)
        elif et == "gameState":
            self.handle_state(ev)
        elif et == "chatLine":
            self.set_msg("%s: %s" % (str(ev.get("username", "?"))[:6], str(ev.get("text", ""))[:18]), 4.0)
        elif et == "opponentGone":
            self.opp_gone = bool(ev.get("gone", False))

    def my_clock_ms(self, t):
        if self.pos is None:
            return 0
        v = self.wtime if self.my_color == "w" else self.btime
        if self.pos.turn == self.my_color and self.status in PLAYING:
            v -= int((t - self.clock_t) * 1000)
        return max(0, v)

    def opp_clock_ms(self, t):
        if self.pos is None:
            return 0
        v = self.btime if self.my_color == "w" else self.wtime
        if self.pos.turn != self.my_color and self.status in PLAYING:
            v -= int((t - self.clock_t) * 1000)
        return max(0, v)

    def my_turn(self):
        return (
            self.ready
            and self.pos is not None
            and self.pos.turn == self.my_color
            and self.status in PLAYING
            and not self.pending
            and self.conn
        )

    def send_move(self, uci):
        if self.pending:
            return
        st, _ = self.api("POST", "/api/board/game/%s/move/%s" % (self.game_id, uci))
        if st == 200:
            self.pending = uci
            self.pending_count = self.applied
            self.beep(520, 0.05, 0.4)
        else:
            self.set_msg("Zug abgelehnt (%s)" % st, 2.5)
            self.beep(160, 0.15, 0.5)

    def frame_game(self, now, edges, t):
        if self.stream is not None:
            try:
                for _ in range(3):
                    ev = self.stream.read_event()
                    if ev is None:
                        break
                    self.handle_event(ev)
            except (EOFError, OSError, RuntimeError):
                try:
                    self.stream.close()
                except Exception:
                    pass
                self.stream = None
                self.conn = False
                self.retry_at = t + self.backoff
                self.backoff = min(self.backoff * 2, 30.0)
                self.set_msg("verbindung verloren, retry in %ds" % int(self.backoff), 2.0)
        elif not self.conn and t >= self.retry_at:
            self.open_game_stream()
        if self.status in PLAYING and t - self.last_claim > 2.0 and self.opp_clock_ms(t) <= 0:
            self.last_claim = t
            self.api("POST", "/api/board/game/%s/claim-victory" % self.game_id)
        if self.promo is not None:
            self.frame_promo(now, edges, t)
        elif self.menu_open:
            self.frame_menu_game(now, edges, t)
        else:
            self.frame_board_input(now, edges, t)
        self.update_panel(t)
        self.render_board(t)
        self.l_msg.text = self.msg
        self.l_cn.text = "" if self.conn else "!"
        if self.over_at and t >= self.over_at:
            self.to_over()
        screen_refresh(self.display)

    def frame_board_input(self, now, edges, t):
        for d, dsq in (("W", -8), ("S", 8), ("A", -1), ("D", 1)):
            if d in edges:
                self.move_cursor(dsq, t)
                self.rep[d] = t
            elif d in now and t - self.rep.get(d, 0.0) > 0.18:
                self.move_cursor(dsq, t)
                self.rep[d] = t
        if "I" in edges:
            self.press_i(t)
        if "J" in edges:
            self.selected = -1
            self.sel_moves = []
            self.targets = set()
        if "K" in edges:
            self.menu_open = True
            self.menu_items = self.build_menu_items()
            self.menu_idx = 0
            self.draw_menu_box()

    def move_cursor(self, dsq, t):
        c = self.cursor
        r = c >> 3
        f = c & 7
        if dsq == -8:
            r = max(0, r - 1)
        elif dsq == 8:
            r = min(7, r + 1)
        elif dsq == -1:
            f = max(0, f - 1)
        elif dsq == 1:
            f = min(7, f + 1)
        self.cursor = r * 8 + f
        self.beep(440, 0.02, 0.15)

    def press_i(self, t):
        if not self.my_turn():
            return
        sq = self.cursor
        piece = self.pos.b[sq]
        if self.selected < 0:
            if piece and piece.isupper() == (self.my_color == "w"):
                self.selected = sq
                self.sel_moves = [m for m in _chess.legal_moves(self.pos) if m[0] == sq]
                self.targets = set(m[1] for m in self.sel_moves)
                self.beep(550, 0.04, 0.3)
            return
        if sq == self.selected:
            self.selected = -1
            self.sel_moves = []
            self.targets = set()
            return
        mv = None
        for m in self.sel_moves:
            if m[1] == sq:
                mv = m
                break
        if mv is None:
            self.set_msg("nicht legal", 1.5)
            self.beep(160, 0.1, 0.4)
            return
        promo_rank = 0 if self.my_color == "w" else 7
        spiece = self.pos.b[self.selected]
        if spiece.upper() == "P" and (sq >> 3) == promo_rank:
            self.promo = (self.selected, sq)
            self.promo_sel = 0
            self.draw_promo_box()
        else:
            self.send_move(_chess.move_uci(mv))
        self.selected = -1
        self.sel_moves = []
        self.targets = set()

    def frame_promo(self, now, edges, t):
        if "A" in edges or "W" in edges:
            self.promo_sel = (self.promo_sel - 1) % 4
            self.draw_promo_box()
            self.beep(440, 0.03, 0.2)
        if "D" in edges or "S" in edges:
            self.promo_sel = (self.promo_sel + 1) % 4
            self.draw_promo_box()
            self.beep(440, 0.03, 0.2)
        if "I" in edges:
            frm, to = self.promo
            uci = _chess.sq_name(frm) + _chess.sq_name(to) + "qrbn"[self.promo_sel]
            self.promo = None
            self.invalidate(30, 46, 72, 36)
            self.send_move(uci)
        if "J" in edges:
            self.promo = None
            self.invalidate(30, 46, 72, 36)

    def draw_promo_box(self):
        bx, by, bw, bh = 32, 48, 68, 32
        self.rect(bx - 2, by - 2, bw + 4, bh + 4, BOX)
        for i in range(4):
            x = bx + 2 + i * 16
            if i == self.promo_sel:
                self.rect(x - 1, by - 1, 18, 18, HL_SEL)
            piece = ("Q", "R", "B", "N")[i] if self.my_color == "w" else ("q", "r", "b", "n")[i]
            self.draw_sprite(x, by, SPRITES[piece])

    def build_menu_items(self):
        opp = "b" if self.my_color == "w" else "w"
        opp_draw = self.wdraw if opp == "w" else self.bdraw
        opp_tb = self.wtakeback if opp == "w" else self.btakeback
        items = []
        if opp_draw:
            items += [("Remis annehmen", "draw_yes"), ("Remis ablehnen", "draw_no")]
        else:
            items += [("Remis anbieten", "draw_offer")]
        if opp_tb:
            items += [("Rueckn annehmen", "tb_yes"), ("Rueckn ablehnen", "tb_no")]
        else:
            items += [("Rueckn anbieten", "tb_offer")]
        if self.status in PLAYING and self.opp_clock_ms(time.monotonic()) <= 0:
            items += [("Sieg fordern", "claim")]
        items += [("Aufgeben", "resign"), ("Brett drehen", "flip"), ("Schliessen", "close")]
        return items

    def draw_menu_box(self):
        n = len(self.menu_items)
        bx, by, bw, bh = 8, max(8, 60 - n * 6), 112, n * 11 + 8
        self.menu_box = (bx, by, bw, bh)
        self.rect(bx, by, bw, bh, BOX)
        for i in range(n):
            self.l_rows[i].text = (">" if i == self.menu_idx else " ") + " " + self.menu_items[i][0]
            self.l_rows[i].color = ACC if i == self.menu_idx else TXT
            self.l_rows[i].x = bx + 4
            self.l_rows[i].y = by + 9 + i * 11
        self.show_labels(self.l_msg, self.l_co, self.l_no, self.l_fl, self.l_lm, self.l_mn, self.l_cm, self.l_nm, self.l_cn, *self.l_rows[:n])

    def close_menu_box(self):
        if getattr(self, "menu_box", None):
            self.invalidate(*self.menu_box)
            self.menu_box = None
        self.show_labels(self.l_msg, self.l_co, self.l_no, self.l_fl, self.l_lm, self.l_mn, self.l_cm, self.l_nm, self.l_cn)

    def frame_menu_game(self, now, edges, t):
        if "W" in edges or "S" in edges:
            self.menu_idx = (self.menu_idx + (-1 if "W" in edges else 1)) % len(self.menu_items)
            self.draw_menu_box()
            self.beep(440, 0.03, 0.2)
        if "J" in edges:
            self.menu_open = False
            self.close_menu_box()
            return
        if "I" in edges and self.menu_items:
            act = self.menu_items[self.menu_idx][1]
            gid = self.game_id
            if act == "close":
                self.menu_open = False
                self.close_menu_box()
            elif act == "flip":
                self.flip = not self.flip
                self.need_full = True
                self.menu_open = False
                self.close_menu_box()
            elif act == "resign":
                if t < self.arm_until:
                    self.api("POST", "/api/board/game/%s/resign" % gid)
                    self.set_msg("aufgegeben", 3.0)
                    self.menu_open = False
                    self.close_menu_box()
                else:
                    self.arm_until = t + 3.0
                    self.set_msg("I nochmal = wirklich aufgeben", 3.0)
                    self.beep(220, 0.1, 0.4)
            elif act == "draw_yes":
                self.api("POST", "/api/board/game/%s/draw/yes" % gid)
                self.menu_open = False
                self.close_menu_box()
            elif act == "draw_no":
                self.api("POST", "/api/board/game/%s/draw/no" % gid)
                self.menu_open = False
                self.close_menu_box()
            elif act == "draw_offer":
                self.api("POST", "/api/board/game/%s/draw/yes" % gid)
                self.set_msg("Remis angeboten", 2.0)
                self.menu_open = False
                self.close_menu_box()
            elif act == "tb_yes":
                self.api("POST", "/api/board/game/%s/takeback/yes" % gid)
                self.menu_open = False
                self.close_menu_box()
            elif act == "tb_no":
                self.api("POST", "/api/board/game/%s/takeback/no" % gid)
                self.menu_open = False
                self.close_menu_box()
            elif act == "tb_offer":
                self.api("POST", "/api/board/game/%s/takeback/yes" % gid)
                self.set_msg("Ruecknahme angeboten", 2.0)
                self.menu_open = False
                self.close_menu_box()
            elif act == "claim":
                self.api("POST", "/api/board/game/%s/claim-victory" % gid)
                self.menu_open = False
                self.close_menu_box()

    def update_panel(self, t):
        opp_c = fmt_clock(self.opp_clock_ms(t))
        my_c = fmt_clock(self.my_clock_ms(t))
        if self.last_clock_txt != (opp_c, my_c):
            self.last_clock_txt = (opp_c, my_c)
            self.l_co.text = opp_c
            self.l_cm.text = my_c
            low = min(self.opp_clock_ms(t), self.my_clock_ms(t)) < 10000
            self.l_co.color = WARN if (low and self.pos.turn != self.my_color) else TXT
            self.l_cm.color = WARN if (low and self.pos.turn == self.my_color) else TXT
        self.l_no.text = ("%s %s" % (self.opp_name, self.opp_rating))[:5]
        self.l_nm.text = self.my_name[:5]
        fl = ""
        opp = "b" if self.my_color == "w" else "w"
        my = self.my_color
        if (self.wdraw if opp == "w" else self.bdraw):
            fl += "D"
        if (self.wdraw if my == "w" else self.bdraw):
            fl += ">"
        if (self.wtakeback if opp == "w" else self.btakeback):
            fl += "T"
        if self.opp_gone:
            fl += "!"
        if self.pending:
            fl += "~"
        self.l_fl.text = fl
        if self.last_to >= 0:
            self.l_lm.text = _chess.sq_name(self.last_from) + _chess.sq_name(self.last_to)
        else:
            self.l_lm.text = ""
        self.l_mn.text = "%d." % ((self.applied // 2) + 1)

    def to_over(self):
        self.screen = "over"
        self.over_at = 0.0
        st = RESULT_TEXT.get(self.status, self.status)
        if self.winner is None:
            res = "Remis"
        elif self.winner == self.my_color:
            res = "SIEG"
        else:
            res = "Niederlage"
        self.result_txt = res
        diff = "%+d" % self.rating_diff if self.rating_diff else ""
        bx, by, bw, bh = 8, 40, 112, 44
        self.rect(bx, by, bw, bh, BOX)
        self.l_big.text = "%s  %s" % (res, st)
        self.l_big.x = bx + 6
        self.l_big.y = by + 14
        self.l_big.color = WARN if res == "Niederlage" else (ACC if res == "SIEG" else TXT)
        self.l_sub.text = ("Rating %s  I=Nochmal" % diff)[:24]
        self.l_sub.x = bx + 6
        self.l_sub.y = by + 30
        self.show_labels(self.l_msg, self.l_co, self.l_no, self.l_fl, self.l_lm, self.l_mn, self.l_cm, self.l_nm, self.l_cn, self.l_big, self.l_sub)
        screen_refresh(self.display)
        self.beep(523, 0.1, 0.5)
        time.sleep(0.12)
        self.beep(659, 0.1, 0.5)
        time.sleep(0.12)
        self.beep(784 if res == "SIEG" else 262, 0.2, 0.5)

    def frame_over(self, edges, t):
        if "I" in edges or "J" in edges:
            try:
                if self.stream is not None:
                    self.stream.close()
            except Exception:
                pass
            self.stream = None
            self.to_menu()

    def cleanup(self):
        try:
            if self.stream is not None:
                self.stream.close()
        except Exception:
            pass
        try:
            if self.wait_stream is not None:
                self.wait_stream.close()
        except Exception:
            pass
        try:
            astop = self.ctx.get("audio_stop")
            if astop is not None:
                astop()
        except Exception:
            pass
        gc.collect()


def run(ctx):
    try:
        a = App(ctx)
    except Exception:
        print_exc_safe()
        print("lichess app init failed")
        return
    errs = 0
    while True:
        try:
            if a.frame():
                break
            errs = 0
        except Exception:
            print_exc_safe()
            errs += 1
            if errs > 50:
                print("too many errors, exiting app")
                break
            time.sleep(0.05)
        time.sleep(0.02)
    try:
        a.cleanup()
    except Exception:
        print_exc_safe()
    gc.collect()
