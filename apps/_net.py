import json
import time

TOKEN = "HIER_TOKEN_EINTRAGEN"
WIFI_SSID = "DEIN_WLAN_SSID"
WIFI_PASSWORD = "DEIN_WLAN_PASSWORT"
HOST = "lichess.org"
PORT = 443
USE_TLS = True
MIN_INTERVAL = 1.0
USER_AGENT = "sprig-lichess-board/1.0"
REQ_TIMEOUT = 10.0
STREAM_TIMEOUT = 0.1
STREAM_MAX_IDLE = 45.0


def _quote(s):
    safe = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"
    out = []
    for ch in s:
        if ch in safe:
            out.append(ch)
        else:
            o = ord(ch)
            if o < 128:
                out.append("%%%02X" % o)
            else:
                for x in ch.encode("utf-8"):
                    out.append("%%%02X" % x)
    return "".join(out)


def urlencode(d):
    return "&".join(str(k) + "=" + _quote(str(d[k])) for k in d)


_wifi_ready = False


def ensure_wifi():
    global _wifi_ready
    if _wifi_ready:
        return
    import wifi

    radio = wifi.radio
    if not radio.enabled:
        radio.enabled = True
    if radio.ipv4_address:
        _wifi_ready = True
        return
    conn = getattr(radio, "connect_to_ap", None)
    if conn is None:
        conn = radio.connect
    conn(WIFI_SSID, WIFI_PASSWORD)
    t0 = time.monotonic()
    while not radio.ipv4_address:
        if time.monotonic() - t0 > 25.0:
            raise RuntimeError("wifi timeout")
        time.sleep(0.2)
    _wifi_ready = True


def _device_socket(host, port, tls, timeout):
    ensure_wifi()
    import socketpool

    pool = socketpool.SocketPool(wifi.radio)
    s = pool.socket(pool.AF_INET, pool.SOCK_STREAM)
    s.settimeout(timeout)
    s.connect(pool.getaddrinfo(host, port)[0][-1])
    if tls:
        import ssl

        s = ssl.create_default_context().wrap_socket(s, server_hostname=host)
    return s


def _sendall(sock, data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    mv = memoryview(data)
    while len(mv):
        mv = mv[sock.send(mv):]


class _Reader:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    def fill(self):
        chunk = self.sock.recv(1024)
        if not chunk:
            raise EOFError("closed")
        self.buf += chunk

    def read_line(self):
        while b"\n" not in self.buf:
            self.fill()
        line, self.buf = self.buf.split(b"\n", 1)
        return line.rstrip(b"\r")

    def read_n(self, n):
        while len(self.buf) < n:
            self.fill()
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


def _build_request(method, path, form, ndjson):
    body = urlencode(form) if form is not None else None
    lines = [
        method + " " + path + " HTTP/1.1",
        "Host: " + HOST,
        "Authorization: Bearer " + TOKEN,
        "User-Agent: " + USER_AGENT,
        "Accept: " + ("application/x-ndjson" if ndjson else "application/json"),
        "Connection: close",
    ]
    if body is not None:
        lines.append("Content-Type: application/x-www-form-urlencoded")
        lines.append("Content-Length: " + str(len(body)))
    req = "\r\n".join(lines) + "\r\n\r\n"
    if body:
        req += body
    return req


def _read_head(sock):
    r = _Reader(sock)
    status_line = r.read_line().decode("utf-8", "replace")
    parts = status_line.split()
    status = int(parts[1]) if len(parts) > 1 else 0
    headers = {}
    while True:
        line = r.read_line()
        if not line:
            break
        if b":" in line:
            k, v = line.split(b":", 1)
            headers[k.decode().strip().lower()] = v.decode().strip()
    return status, headers, r


def _read_body(r, headers):
    data = b""
    if headers.get("transfer-encoding", "").lower() == "chunked":
        while True:
            size_line = r.read_line()
            size = int(size_line.split(b";")[0].strip() or b"0", 16)
            if size == 0:
                while True:
                    trailer = r.read_line()
                    if not trailer:
                        break
                break
            data += r.read_n(size)
            r.read_n(2)
    elif "content-length" in headers:
        data = r.read_n(int(headers["content-length"]))
    else:
        while True:
            try:
                r.fill()
            except EOFError:
                break
            if r.buf:
                data += r.buf
                r.buf = b""
    return data


class Client:
    def __init__(self, socket_factory=None):
        self.factory = socket_factory or _device_socket
        self.last_req = 0.0

    def throttle(self):
        dt = time.monotonic() - self.last_req
        if dt < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - dt)
        self.last_req = time.monotonic()

    def request(self, method, path, form=None):
        self.throttle()
        sock = self.factory(HOST, PORT, USE_TLS, REQ_TIMEOUT)
        try:
            _sendall(sock, _build_request(method, path, form, False))
            status, headers, r = _read_head(sock)
            data = _read_body(r, headers)
            return status, data
        except (OSError, EOFError):
            return 0, b""
        finally:
            try:
                sock.close()
            except Exception:
                pass

    def json_request(self, method, path, form=None):
        st, data = self.request(method, path, form)
        if st < 200 or st >= 300 or not data:
            return st, None
        try:
            return st, json.loads(data.decode("utf-8"))
        except Exception:
            return st, None


class NdjsonStream:
    def __init__(self, client, method, path, form=None):
        sock = client.factory(HOST, PORT, USE_TLS, REQ_TIMEOUT)
        sock.settimeout(STREAM_TIMEOUT)
        self.sock = sock
        self.closed = False
        self.last_data = time.monotonic()
        self.raw = b""
        self.buf = b""
        self.chunked = False
        self.mode = "raw"
        self.chunk_left = 0
        try:
            _sendall(sock, _build_request(method, path, form, True))
            status, headers, r = _read_head(sock)
            if status != 200:
                raise RuntimeError("stream http " + str(status))
            self.chunked = headers.get("transfer-encoding", "").lower() == "chunked"
            if self.chunked:
                self.mode = "size"
            self.raw = r.buf
        except Exception:
            try:
                sock.close()
            except Exception:
                pass
            self.closed = True
            raise

    def _recv(self):
        try:
            d = self.sock.recv(512)
        except OSError:
            return None
        if not d:
            self.closed = True
            raise EOFError("closed")
        self.last_data = time.monotonic()
        return d

    def _fill(self):
        if self.closed:
            raise EOFError("closed")
        if self.mode == "raw":
            d = self._recv()
            if d is None:
                return False
            self.buf += d
            return True
        while True:
            if self.mode == "size":
                if b"\n" in self.raw:
                    line, self.raw = self.raw.split(b"\n", 1)
                    line = line.strip()
                    if not line:
                        self.closed = True
                        raise EOFError("end")
                    self.chunk_left = int(line.split(b";")[0], 16)
                    self.mode = "data" if self.chunk_left > 0 else "trailers"
                    continue
            elif self.mode == "data":
                if self.raw:
                    take = min(len(self.raw), self.chunk_left)
                    self.buf += self.raw[:take]
                    self.raw = self.raw[take:]
                    self.chunk_left -= take
                    if self.chunk_left == 0:
                        self.mode = "crlf"
                    return True
            elif self.mode == "crlf":
                if len(self.raw) >= 2:
                    self.raw = self.raw[2:]
                    self.mode = "size"
                    continue
            elif self.mode == "trailers":
                if b"\n" in self.raw:
                    line, self.raw = self.raw.split(b"\n", 1)
                    if not line.strip():
                        self.closed = True
                        raise EOFError("end")
                    continue
            d = self._recv()
            if d is None:
                return False
            self.raw += d

    def read_event(self):
        while True:
            if b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    return json.loads(line.decode("utf-8"))
                except Exception:
                    continue
            if not self._fill():
                if time.monotonic() - self.last_data > STREAM_MAX_IDLE:
                    self.closed = True
                    raise EOFError("idle timeout")
                return None

    def close(self):
        self.closed = True
        try:
            self.sock.close()
        except Exception:
            pass
