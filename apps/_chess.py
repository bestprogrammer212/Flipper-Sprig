def sq_name(i):
    return chr(97 + (i & 7)) + str(8 - (i >> 3))


def sq_index(s):
    return (8 - int(s[1])) * 8 + (ord(s[0]) - 97)


START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

KNIGHT_D = ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1))
KING_D = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
ROOK_D = ((1, 0), (-1, 0), (0, 1), (0, -1))
BISHOP_D = ((1, 1), (1, -1), (-1, 1), (-1, -1))


class Pos:
    def __init__(self):
        self.b = [""] * 64
        self.turn = "w"
        self.castling = ""
        self.ep = -1
        self.half = 0
        self.full = 1


def parse_fen(fen):
    p = Pos()
    if not fen or fen == "startpos":
        fen = START_FEN
    parts = fen.split()
    rows = parts[0].split("/")
    for r in range(8):
        f = 0
        for ch in rows[r]:
            if ch.isdigit():
                f += int(ch)
            else:
                p.b[r * 8 + f] = ch
                f += 1
    if len(parts) > 1:
        p.turn = parts[1]
    if len(parts) > 2 and parts[2] != "-":
        p.castling = parts[2]
    if len(parts) > 3 and parts[3] != "-":
        p.ep = sq_index(parts[3])
    if len(parts) > 4:
        p.half = int(parts[4])
    if len(parts) > 5:
        p.full = int(parts[5])
    return p


def to_fen(p):
    rows = []
    for r in range(8):
        row = ""
        empty = 0
        for f in range(8):
            c = p.b[r * 8 + f]
            if c:
                if empty:
                    row += str(empty)
                    empty = 0
                row += c
            else:
                empty += 1
        if empty:
            row += str(empty)
        rows.append(row)
    ep = sq_name(p.ep) if p.ep >= 0 else "-"
    return "%s %s %s %s %d %d" % ("/".join(rows), p.turn, p.castling or "-", ep, p.half, p.full)


def attacked(p, sq, by_white):
    b = p.b
    r = sq >> 3
    f = sq & 7
    if by_white:
        pr = r + 1
        if pr < 8:
            if f > 0 and b[pr * 8 + f - 1] == "P":
                return True
            if f < 7 and b[pr * 8 + f + 1] == "P":
                return True
        n, k, q, rk, bp = "N", "K", "Q", "R", "B"
    else:
        pr = r - 1
        if pr >= 0:
            if f > 0 and b[pr * 8 + f - 1] == "p":
                return True
            if f < 7 and b[pr * 8 + f + 1] == "p":
                return True
        n, k, q, rk, bp = "n", "k", "q", "r", "b"
    for dr, df in KNIGHT_D:
        rr = r + dr
        ff = f + df
        if 0 <= rr < 8 and 0 <= ff < 8 and b[rr * 8 + ff] == n:
            return True
    for dr, df in KING_D:
        rr = r + dr
        ff = f + df
        if 0 <= rr < 8 and 0 <= ff < 8 and b[rr * 8 + ff] == k:
            return True
    for dr, df in ROOK_D:
        rr = r + dr
        ff = f + df
        while 0 <= rr < 8 and 0 <= ff < 8:
            c = b[rr * 8 + ff]
            if c:
                if c == q or c == rk:
                    return True
                break
            rr += dr
            ff += df
    for dr, df in BISHOP_D:
        rr = r + dr
        ff = f + df
        while 0 <= rr < 8 and 0 <= ff < 8:
            c = b[rr * 8 + ff]
            if c:
                if c == q or c == bp:
                    return True
                break
            rr += dr
            ff += df
    return False


def in_check(p):
    white = p.turn == "w"
    ksq = p.b.index("K" if white else "k")
    return attacked(p, ksq, not white)


def pseudo_moves(p):
    b = p.b
    white = p.turn == "w"
    out = []
    for sq in range(64):
        c = b[sq]
        if not c:
            continue
        if white != c.isupper():
            continue
        r = sq >> 3
        f = sq & 7
        u = c.upper()
        if u == "P":
            fwd = -1 if white else 1
            start = 6 if white else 1
            promo_rank = 0 if white else 7
            r1 = r + fwd
            if 0 <= r1 < 8 and not b[r1 * 8 + f]:
                if r1 == promo_rank:
                    for pr in "qrbn":
                        out.append((sq, r1 * 8 + f, pr, ""))
                else:
                    out.append((sq, r1 * 8 + f, "", ""))
                    if r == start and not b[(r + 2 * fwd) * 8 + f]:
                        out.append((sq, (r + 2 * fwd) * 8 + f, "", "dbl"))
            for df in (-1, 1):
                ff = f + df
                if 0 <= ff < 8 and 0 <= r1 < 8:
                    t = r1 * 8 + ff
                    tc = b[t]
                    if tc and tc.isupper() != white:
                        if r1 == promo_rank:
                            for pr in "qrbn":
                                out.append((sq, t, pr, ""))
                        else:
                            out.append((sq, t, "", ""))
                    elif t == p.ep:
                        out.append((sq, t, "", "ep"))
        elif u == "N":
            for dr, df in KNIGHT_D:
                rr = r + dr
                ff = f + df
                if 0 <= rr < 8 and 0 <= ff < 8:
                    t = rr * 8 + ff
                    tc = b[t]
                    if not tc or tc.isupper() != white:
                        out.append((sq, t, "", ""))
        elif u == "K":
            for dr, df in KING_D:
                rr = r + dr
                ff = f + df
                if 0 <= rr < 8 and 0 <= ff < 8:
                    t = rr * 8 + ff
                    tc = b[t]
                    if not tc or tc.isupper() != white:
                        out.append((sq, t, "", ""))
            if white and sq == 60:
                if "K" in p.castling and not b[61] and not b[62] and not attacked(p, 60, False) and not attacked(p, 61, False) and not attacked(p, 62, False):
                    out.append((60, 62, "", "ck"))
                if "Q" in p.castling and not b[59] and not b[58] and not b[57] and not attacked(p, 60, False) and not attacked(p, 59, False) and not attacked(p, 58, False):
                    out.append((60, 58, "", "cq"))
            if not white and sq == 4:
                if "k" in p.castling and not b[5] and not b[6] and not attacked(p, 4, True) and not attacked(p, 5, True) and not attacked(p, 6, True):
                    out.append((4, 6, "", "ck"))
                if "q" in p.castling and not b[3] and not b[2] and not b[1] and not attacked(p, 4, True) and not attacked(p, 3, True) and not attacked(p, 2, True):
                    out.append((4, 2, "", "cq"))
        else:
            dirs = []
            if u in ("R", "Q"):
                dirs += ROOK_D
            if u in ("B", "Q"):
                dirs += BISHOP_D
            for dr, df in dirs:
                rr = r + dr
                ff = f + df
                while 0 <= rr < 8 and 0 <= ff < 8:
                    t = rr * 8 + ff
                    tc = b[t]
                    if not tc:
                        out.append((sq, t, "", ""))
                    else:
                        if tc.isupper() != white:
                            out.append((sq, t, "", ""))
                        break
                    rr += dr
                    ff += df
    return out


def apply(p, mv):
    frm, to, promo, flag = mv
    q = Pos()
    q.b = list(p.b)
    q.turn = "b" if p.turn == "w" else "w"
    q.castling = p.castling
    q.ep = -1
    q.half = p.half + 1
    q.full = p.full + (1 if p.turn == "b" else 0)
    c = q.b[frm]
    q.b[frm] = ""
    if flag == "ep":
        cap = to + 8 if p.turn == "w" else to - 8
        q.b[cap] = ""
        q.half = 0
    if flag == "ck":
        if p.turn == "w":
            q.b[61] = q.b[63]
            q.b[63] = ""
        else:
            q.b[5] = q.b[7]
            q.b[7] = ""
    elif flag == "cq":
        if p.turn == "w":
            q.b[59] = q.b[56]
            q.b[56] = ""
        else:
            q.b[3] = q.b[0]
            q.b[0] = ""
    if promo:
        c = promo.upper() if p.turn == "w" else promo
        q.half = 0
    q.b[to] = c
    if flag == "dbl":
        q.ep = frm + (-8 if p.turn == "w" else 8)
    if c.upper() in ("P",) or p.b[to]:
        q.half = 0
    if c == "K":
        q.castling = q.castling.replace("K", "").replace("Q", "")
    elif c == "k":
        q.castling = q.castling.replace("k", "").replace("q", "")
    if frm == 63 or to == 63:
        q.castling = q.castling.replace("K", "")
    if frm == 56 or to == 56:
        q.castling = q.castling.replace("Q", "")
    if frm == 7 or to == 7:
        q.castling = q.castling.replace("k", "")
    if frm == 0 or to == 0:
        q.castling = q.castling.replace("q", "")
    return q


def legal_moves(p):
    white = p.turn == "w"
    out = []
    for m in pseudo_moves(p):
        p2 = apply(p, m)
        ksq = p2.b.index("K" if white else "k")
        if not attacked(p2, ksq, not white):
            out.append(m)
    return out


def move_uci(mv):
    return sq_name(mv[0]) + sq_name(mv[1]) + (mv[2] or "")


def parse_uci(p, uci):
    uci = uci.strip().lower()
    for m in legal_moves(p):
        if move_uci(m) == uci:
            return m
    return None


def is_mate(p):
    return in_check(p) and not legal_moves(p)


def is_stalemate(p):
    return not in_check(p) and not legal_moves(p)


def san(p, mv):
    frm, to, promo, flag = mv
    piece = p.b[frm]
    if flag == "ck":
        s = "O-O"
    elif flag == "cq":
        s = "O-O-O"
    elif piece.upper() == "P":
        s = ""
        if p.b[to] or flag == "ep":
            s += chr(97 + (frm & 7)) + "x"
        s += sq_name(to)
        if promo:
            s += "=" + promo.upper()
    else:
        s = piece.upper()
        others = [m for m in legal_moves(p) if m[0] != frm and m[1] == to and p.b[m[0]] == piece]
        if others:
            same_file = False
            same_rank = False
            for m in others:
                if (m[0] & 7) == (frm & 7):
                    same_file = True
                if (m[0] >> 3) == (frm >> 3):
                    same_rank = True
            if not same_file:
                s += chr(97 + (frm & 7))
            elif not same_rank:
                s += str(8 - (frm >> 3))
            else:
                s += sq_name(frm)
        if p.b[to]:
            s += "x"
        s += sq_name(to)
    p2 = apply(p, mv)
    if in_check(p2):
        s += "#" if is_mate(p2) else "+"
    return s


def perft(p, d):
    if d == 0:
        return 1
    n = 0
    for m in legal_moves(p):
        n += perft(apply(p, m), d - 1)
    return n
