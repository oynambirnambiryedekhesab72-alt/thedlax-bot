# -*- coding: utf-8 -*-
"""DlaxSohbet - bağımlılıksız (sadece Python standart kütüphanesi) web sohbet sitesi.
Gerçek zamanlı: Server-Sent Events. Veri: SQLite (sohbet.db). Çalıştır: python3 server.py  (PORT ortam değişkeni, varsayılan 8080)"""
import os, re, json, time, queue, hmac, base64, sqlite3, secrets, hashlib, threading, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http import cookies
from urllib.parse import urlparse, parse_qs

BASE = os.path.dirname(os.path.abspath(__file__))
VERI_DIR = os.environ.get("VERI_DIR", BASE)
os.makedirs(VERI_DIR, exist_ok=True)
DB_YOLU = os.environ.get("DB", os.path.join(VERI_DIR, "sohbet.db"))
YUKLEME = os.path.join(VERI_DIR, "yuklemeler")
PORT = int(os.environ.get("PORT", "8080"))
HOST = os.environ.get("HOST", "0.0.0.0")
MAX_GOVDE = 3 * 1024 * 1024
KULLANICI_RE = re.compile(r"^[a-z0-9_]{3,20}$")
db_kilit = threading.RLock()
os.makedirs(YUKLEME, exist_ok=True)


def baglan():
    c = sqlite3.connect(DB_YOLU, check_same_thread=False, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


DB = baglan()
DB.executescript("""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, display TEXT, salt TEXT, pw TEXT,
  created REAL, status TEXT DEFAULT '', bio TEXT DEFAULT '', emoji TEXT DEFAULT '', renk TEXT DEFAULT '#ffcc00', admin INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, uid INTEGER, created REAL);
CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY, name TEXT, kind TEXT DEFAULT 'oda', created_by INTEGER, created REAL);
CREATE UNIQUE INDEX IF NOT EXISTS ix_oda_ad ON rooms(name) WHERE kind='oda';
CREATE TABLE IF NOT EXISTS members(room_id INTEGER, uid INTEGER, PRIMARY KEY(room_id, uid));
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, room_id INTEGER, uid INTEGER, text TEXT, image TEXT, created REAL);
CREATE INDEX IF NOT EXISTS ix_mesaj ON messages(room_id, id);
CREATE TABLE IF NOT EXISTS notes(uid INTEGER, hedef INTEGER, text TEXT, PRIMARY KEY(uid, hedef));
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, uid INTEGER, text TEXT, image TEXT, video TEXT, created REAL);
CREATE TABLE IF NOT EXISTS likes(post_id INTEGER, uid INTEGER, PRIMARY KEY(post_id, uid));
CREATE TABLE IF NOT EXISTS follows(follower INTEGER, followed INTEGER, created REAL, PRIMARY KEY(follower, followed));
CREATE TABLE IF NOT EXISTS reads(room_id INTEGER, uid INTEGER, last_id INTEGER, PRIMARY KEY(room_id, uid));
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, post_id INTEGER, uid INTEGER, text TEXT, created REAL);
""")
for kol in ("file_url TEXT", "file_ad TEXT", "file_boyut INTEGER"):
    try:
        DB.execute("ALTER TABLE messages ADD COLUMN " + kol)
    except sqlite3.OperationalError:
        pass
for ad in ("genel", "oyun", "muzik", "yardim"):
    if not DB.execute("SELECT 1 FROM rooms WHERE name=? AND kind='oda'", (ad,)).fetchone():
        DB.execute("INSERT INTO rooms(name,kind,created,created_by) VALUES(?,?,?,0)", (ad, "oda", time.time()))


def sorgu(sql, *a):
    with db_kilit:
        return DB.execute(sql, a).fetchall()


def bir(sql, *a):
    with db_kilit:
        return DB.execute(sql, a).fetchone()


def yaz(sql, *a):
    with db_kilit:
        return DB.execute(sql, a).lastrowid


# ------------------------------------------------------------ gerçek zamanlı dağıtım
class Hub:
    def __init__(self):
        self.k = threading.Lock()
        self.istemciler = []          # (uid, queue)

    def ekle(self, uid):
        q = queue.Queue(maxsize=200)
        with self.k:
            self.istemciler.append((uid, q))
        return q

    def cikar(self, q):
        with self.k:
            self.istemciler = [(u, x) for u, x in self.istemciler if x is not q]

    def cevrimici(self):
        with self.k:
            return sorted({u for u, _ in self.istemciler})

    def yayinla(self, olay, veri, uidler=None):
        s = f"event: {olay}\ndata: {json.dumps(veri, ensure_ascii=False)}\n\n"
        with self.k:
            for u, q in self.istemciler:
                if uidler is None or u in uidler:
                    try:
                        q.put_nowait(s)
                    except queue.Full:
                        pass


hub = Hub()


# ------------------------------------------------------------ yardımcılar
def parola_ozeti(parola, salt):
    return hashlib.pbkdf2_hmac("sha256", parola.encode(), bytes.fromhex(salt), 200_000).hex()


def kullanici_json(r, tam=False):
    d = {"id": r["id"], "username": r["username"], "display": r["display"], "status": r["status"], "emoji": r["emoji"], "renk": r["renk"]}
    if tam:
        d["bio"] = r["bio"]
        d["created"] = r["created"]
        d["admin"] = bool(r["admin"])
    return d


hiz = {}        # (anahtar) -> son zaman


def hiz_siniri(anahtar, sn):
    z = time.time()
    if z - hiz.get(anahtar, 0) < sn:
        return False
    hiz[anahtar] = z
    if len(hiz) > 5000:
        for k in [k for k, v in hiz.items() if z - v > 60]:
            hiz.pop(k, None)
    return True


def oda_erisim(uid, oda):
    if oda["kind"] == "oda":
        return True
    return bir("SELECT 1 FROM members WHERE room_id=? AND uid=?", oda["id"], uid) is not None


def oda_json(o, uid):
    d = {"id": o["id"], "name": o["name"], "kind": o["kind"]}
    if o["kind"] == "dm":
        diger = bir("SELECT u.* FROM members m JOIN users u ON u.id=m.uid WHERE m.room_id=? AND m.uid<>?", o["id"], uid)
        if diger:
            d["name"] = diger["display"]
            d["diger"] = kullanici_json(diger)
    if o["kind"] == "grup":
        d["sahip"] = o["created_by"]
        d["uyeler"] = [kullanici_json(x) for x in sorgu("SELECT u.* FROM members m JOIN users u ON u.id=m.uid WHERE m.room_id=? LIMIT 100", o["id"])]
    return d


def mesaj_json(r):
    u = bir("SELECT * FROM users WHERE id=?", r["uid"])
    dosya = {"url": r["file_url"], "ad": r["file_ad"], "boyut": r["file_boyut"]} if r["file_url"] else None
    return {"id": r["id"], "room": r["room_id"], "text": r["text"], "image": r["image"], "file": dosya, "created": r["created"],
            "user": kullanici_json(u) if u else {"id": 0, "username": "silinmis", "display": "Silinmiş", "emoji": "👻", "renk": "#888", "status": ""}}


IZINLI_RESIM = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png", b"GIF8": "gif", b"RIFF": "webp"}


def resim_kaydet(b64):
    try:
        ham = base64.b64decode(b64.split(",", 1)[-1], validate=False)
    except Exception:
        return None
    if not ham or len(ham) > 2 * 1024 * 1024:
        return None
    uzanti = next((e for m, e in IZINLI_RESIM.items() if ham.startswith(m)), None)
    if uzanti == "webp" and ham[8:12] != b"WEBP":
        uzanti = None
    if not uzanti:
        return None
    ad = secrets.token_hex(12) + "." + uzanti
    with open(os.path.join(YUKLEME, ad), "wb") as f:
        f.write(ham)
    return "/yuklemeler/" + ad


UZANTI_RESIM = {"jpg", "jpeg", "png", "gif", "webp"}
UZANTI_VIDEO = {"mp4", "webm"}
UZANTI_SES = {"mp3", "ogg", "wav", "m4a"}
UZANTI_BELGE = {"pdf", "txt", "csv", "zip", "7z", "rar", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "json", "md"}
IZINLI_UZANTI = UZANTI_RESIM | UZANTI_VIDEO | UZANTI_SES | UZANTI_BELGE
YUKLE_MAX = 10 * 1024 * 1024
TOPLAM_MAX = int(os.environ.get("TOPLAM_MB", "150")) * 1024 * 1024
YUKLEME_RE = re.compile(r"^/yuklemeler/[0-9a-f]{24}\.([a-z0-9]{2,5})$")
GIF_HOST_RE = re.compile(r"^https://([a-z0-9-]+\.)*(klipy\.(com|co)|tenor\.com|giphy\.com)/[^\s]+$")


def klasor_boyutu():
    t = 0
    for f in os.listdir(YUKLEME):
        try:
            t += os.path.getsize(os.path.join(YUKLEME, f))
        except OSError:
            pass
    return t


def yuklenen_url(u):
    """Daha önce yüklenmiş yerel dosya (ya da GIF servisi adresi) ise doğrular ve döner."""
    u = str(u or "")
    if YUKLEME_RE.match(u) and os.path.isfile(os.path.join(YUKLEME, os.path.basename(u))):
        return u
    if GIF_HOST_RE.match(u):
        return u
    return None


VIDEO_RE = [(re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)([\w-]{11})"), "yt"),
            (re.compile(r"vimeo\.com/(\d+)"), "vimeo")]


def video_coz(url):
    url = (url or "").strip()
    if not url:
        return ""
    for rx, tur in VIDEO_RE:
        m = rx.search(url)
        if m:
            return f"{tur}:{m.group(1)}"
    m = YUKLEME_RE.match(url)
    if m and m.group(1) in UZANTI_VIDEO and os.path.isfile(os.path.join(YUKLEME, os.path.basename(url))):
        return "url:" + url
    if re.match(r"^https://[^\s]+\.(mp4|webm)(\?[^\s]*)?$", url, re.I):
        return "url:" + url
    return None


# ------------------------------------------------------------ HTTP
class Istek(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "DlaxSohbet"

    def log_message(self, *a):
        pass

    # --- temel
    def json(self, veri, kod=200, ek=None):
        b = json.dumps(veri, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (ek or []):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def hata(self, kod, mesaj):
        self.json({"hata": mesaj}, kod)

    def govde(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_GOVDE:
            raise ValueError("büyük")
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            raise ValueError("geçersiz")

    def kimlik(self):
        c = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        t = c.get("oturum")
        if not t:
            return None
        r = bir("SELECT u.* FROM sessions s JOIN users u ON u.id=s.uid WHERE s.token=?", t.value)
        return r

    def ip(self):
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()

    # --- statik
    def statik(self, yol):
        if yol.startswith("/yuklemeler/"):
            dosya = os.path.join(YUKLEME, os.path.basename(yol))
        else:
            dosya = os.path.join(BASE, "static", "index.html" if yol in ("/", "") else os.path.basename(yol))
        if not os.path.isfile(dosya):
            dosya = os.path.join(BASE, "static", "index.html") if "." not in os.path.basename(yol) else None
        if not dosya or not os.path.isfile(dosya):
            return self.hata(404, "bulunamadı")
        tur = mimetypes.guess_type(dosya)[0] or "application/octet-stream"
        with open(dosya, "rb") as f:
            b = f.read()
        self.send_response(200)
        self.send_header("Content-Type", tur + ("; charset=utf-8" if tur.startswith("text") else ""))
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if dosya.endswith("index.html"):
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: https:; media-src 'self' https:; frame-src https://www.youtube-nocookie.com https://player.vimeo.com; connect-src 'self'; object-src 'none'; base-uri 'none'")
        if yol.startswith("/yuklemeler/"):
            uz = dosya.rsplit(".", 1)[-1].lower()
            self.send_header("Cache-Control", "public, max-age=86400")
            if uz in UZANTI_RESIM | UZANTI_VIDEO | UZANTI_SES:
                self.send_header("Content-Disposition", "inline")
            else:
                r = bir("SELECT file_ad FROM messages WHERE file_url=?", "/yuklemeler/" + os.path.basename(dosya))
                ad = re.sub(r'[^\w. -]', "_", (r["file_ad"] if r and r["file_ad"] else os.path.basename(dosya)))[:80]
                self.send_header("Content-Disposition", f'attachment; filename="{ad}"')
            self.send_header("Content-Security-Policy", "default-src 'none'; sandbox")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        if not u.path.startswith("/api/"):
            return self.statik(u.path)
        self.api("GET", u.path, parse_qs(u.query))

    def do_POST(self):
        u = urlparse(self.path)
        if not u.path.startswith("/api/"):
            return self.hata(404, "yok")
        if self.headers.get("X-Istek") != "dlax":          # basit CSRF koruması
            return self.hata(403, "yasak")
        self.api("POST", u.path, parse_qs(u.query))

    def api(self, yontem, yol, q):
        try:
            fn = ROTALAR.get((yontem, yol))
            if fn is None:
                return self.hata(404, "yok")
            fn(self, q)
        except ValueError as e:
            self.hata(400, str(e))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            print("hata:", repr(e))
            try:
                self.hata(500, "sunucu hatası")
            except Exception:
                pass


# ------------------------------------------------------------ rotalar
def r_kayit(h, q):
    d = h.govde()
    ad = str(d.get("username", "")).strip().lower()
    parola = str(d.get("password", ""))
    gorunen = str(d.get("display") or ad).strip()[:30] or ad
    if not KULLANICI_RE.match(ad):
        return h.hata(400, "Kullanıcı adı 3-20 karakter: küçük harf, rakam, _")
    if len(parola) < 6 or len(parola) > 100:
        return h.hata(400, "Şifre en az 6 karakter olmalı")
    if not hiz_siniri("kayit:" + h.ip(), float(os.environ.get("KAYIT_ARA", "5"))):
        return h.hata(429, "Çok hızlı, biraz bekle")
    if bir("SELECT 1 FROM users WHERE username=?", ad):
        return h.hata(409, "Bu kullanıcı adı alınmış")
    salt = secrets.token_hex(16)
    ilk = bir("SELECT COUNT(*) c FROM users")["c"] == 0
    uid = yaz("INSERT INTO users(username,display,salt,pw,created,admin) VALUES(?,?,?,?,?,?)", ad, gorunen, salt, parola_ozeti(parola, salt), time.time(), 1 if ilk else 0)
    oturum_ac(h, uid)


def oturum_ac(h, uid):
    t = secrets.token_urlsafe(32)
    yaz("INSERT INTO sessions(token,uid,created) VALUES(?,?,?)", t, uid, time.time())
    u = bir("SELECT * FROM users WHERE id=?", uid)
    guvenli = "; Secure" if h.headers.get("X-Forwarded-Proto") == "https" else ""
    h.json({"ok": True, "me": kullanici_json(u, True)}, 200, [("Set-Cookie", f"oturum={t}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000{guvenli}")])


def r_giris(h, q):
    d = h.govde()
    ad = str(d.get("username", "")).strip().lower()
    if not hiz_siniri("giris:" + h.ip(), 1.5):
        return h.hata(429, "Çok hızlı, biraz bekle")
    u = bir("SELECT * FROM users WHERE username=?", ad)
    if not u or not hmac.compare_digest(u["pw"], parola_ozeti(str(d.get("password", "")), u["salt"])):
        return h.hata(401, "Kullanıcı adı ya da şifre yanlış")
    oturum_ac(h, u["id"])


def r_cikis(h, q):
    c = cookies.SimpleCookie(h.headers.get("Cookie", ""))
    if c.get("oturum"):
        yaz("DELETE FROM sessions WHERE token=?", c["oturum"].value)
    h.json({"ok": True}, 200, [("Set-Cookie", "oturum=; Path=/; Max-Age=0")])


def giris_gerekli(f):
    def w(h, q):
        u = h.kimlik()
        if not u:
            return h.hata(401, "Giriş yapmalısın")
        return f(h, q, u)
    return w


@giris_gerekli
def r_ben(h, q, u):
    h.json({"me": kullanici_json(u, True)})


@giris_gerekli
def r_odalar(h, q, u):
    liste = [oda_json(o, u["id"]) for o in sorgu("SELECT * FROM rooms WHERE kind='oda' ORDER BY id")]
    dmler = [oda_json(o, u["id"]) for o in sorgu("SELECT r.* FROM rooms r JOIN members m ON m.room_id=r.id WHERE m.uid=? AND r.kind='dm' ORDER BY r.id DESC", u["id"])]
    gruplar = [oda_json(o, u["id"]) for o in sorgu("SELECT r.* FROM rooms r JOIN members m ON m.room_id=r.id WHERE m.uid=? AND r.kind='grup' ORDER BY r.id DESC", u["id"])]
    h.json({"odalar": liste, "dmler": dmler, "gruplar": gruplar, "cevrimici": hub.cevrimici()})


@giris_gerekli
def r_oda_ac(h, q, u):
    d = h.govde()
    ad = re.sub(r"[^a-z0-9_çğıöşü-]", "", str(d.get("name", "")).strip().lower().replace(" ", "-"))[:24]
    if len(ad) < 2:
        return h.hata(400, "Oda adı en az 2 karakter")
    if not hiz_siniri(f"oda:{u['id']}", 10):
        return h.hata(429, "Biraz bekle")
    if bir("SELECT 1 FROM rooms WHERE name=? AND kind='oda'", ad):
        return h.hata(409, "Bu oda var")
    if bir("SELECT COUNT(*) c FROM rooms WHERE kind='oda'")["c"] >= 100:
        return h.hata(400, "Oda sınırı doldu")
    rid = yaz("INSERT INTO rooms(name,kind,created,created_by) VALUES(?,?,?,?)", ad, "oda", time.time(), u["id"])
    o = bir("SELECT * FROM rooms WHERE id=?", rid)
    hub.yayinla("oda", oda_json(o, u["id"]))
    h.json({"oda": oda_json(o, u["id"])})


@giris_gerekli
def r_mesajlar(h, q, u):
    rid = int((q.get("room") or ["0"])[0])
    once = int((q.get("before") or ["0"])[0])
    o = bir("SELECT * FROM rooms WHERE id=?", rid)
    if not o or not oda_erisim(u["id"], o):
        return h.hata(404, "Oda yok")
    if once:
        s = sorgu("SELECT * FROM messages WHERE room_id=? AND id<? ORDER BY id DESC LIMIT 50", rid, once)
    else:
        s = sorgu("SELECT * FROM messages WHERE room_id=? ORDER BY id DESC LIMIT 50", rid)
    okundu = {str(r["uid"]): r["last_id"] for r in sorgu("SELECT uid,last_id FROM reads WHERE room_id=?", rid)} if o["kind"] != "oda" else {}
    h.json({"mesajlar": [mesaj_json(r) for r in reversed(s)], "okundu": okundu})


@giris_gerekli
def r_yukle(h, q, u):
    h.close_connection = True          # hata olursa gövde okunmadan bağlantı kapanır
    n = int(h.headers.get("Content-Length") or 0)
    ad = str((q.get("ad") or [""])[0])[:100]
    uz = ad.rsplit(".", 1)[-1].lower() if "." in ad else ""
    if n <= 0 or n > YUKLE_MAX:
        return h.hata(400, f"Dosya en fazla {YUKLE_MAX // 1048576} MB olabilir")
    if uz not in IZINLI_UZANTI:
        return h.hata(400, "Bu dosya türüne izin yok (resim, video, ses, pdf, zip, belge türleri olur)")
    if not hiz_siniri(f"yukle:{u['id']}", 1.5):
        return h.hata(429, "Biraz bekle")
    if klasor_boyutu() + n > TOPLAM_MAX:
        return h.hata(507, "Depolama dolu, yönetici eski dosyaları temizlemeli")
    ham = h.rfile.read(n)
    h.close_connection = False
    if uz in UZANTI_RESIM:
        ok = ham.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF8")) or (ham[:4] == b"RIFF" and ham[8:12] == b"WEBP")
        if not ok:
            return h.hata(400, "Dosya geçerli bir resim değil")
    yol = secrets.token_hex(12) + "." + uz
    with open(os.path.join(YUKLEME, yol), "wb") as f:
        f.write(ham)
    h.json({"url": "/yuklemeler/" + yol, "ad": ad, "boyut": n, "tur": "resim" if uz in UZANTI_RESIM else "video" if uz in UZANTI_VIDEO else "ses" if uz in UZANTI_SES else "belge"})


@giris_gerekli
def r_mesaj_yaz(h, q, u):
    d = h.govde()
    rid = int(d.get("room", 0))
    metin = str(d.get("text", "")).strip()[:2000]
    o = bir("SELECT * FROM rooms WHERE id=?", rid)
    if not o or not oda_erisim(u["id"], o):
        return h.hata(404, "Oda yok")
    resim = None
    if d.get("image"):
        resim = yuklenen_url(d["image"]) or (resim_kaydet(d["image"]) if not str(d["image"]).startswith(("http", "/")) else None)
        if not resim:
            return h.hata(400, "Resim geçersiz")
    elif GIF_HOST_RE.match(metin):        # sadece GIF bağlantısı yapıştırıldıysa resim olarak göster
        resim, metin = metin, ""
    f = d.get("file") or {}
    f_url = yuklenen_url(f.get("url")) if f else None
    if f and not f_url:
        return h.hata(400, "Dosya geçersiz")
    if not metin and not resim and not f_url:
        return h.hata(400, "Boş mesaj")
    if not hiz_siniri(f"mesaj:{u['id']}", 0.6):
        return h.hata(429, "Çok hızlı yazıyorsun")
    mid = yaz("INSERT INTO messages(room_id,uid,text,image,created,file_url,file_ad,file_boyut) VALUES(?,?,?,?,?,?,?,?)", rid, u["id"], metin, resim, time.time(),
              f_url, str(f.get("ad", ""))[:100] if f_url else None, int(f.get("boyut") or 0) if f_url else None)
    m = mesaj_json(bir("SELECT * FROM messages WHERE id=?", mid))
    hub.yayinla("mesaj", m, oda_uyeleri(o))
    h.json({"ok": True})


def oda_uyeleri(o):
    return None if o["kind"] == "oda" else {r["uid"] for r in sorgu("SELECT uid FROM members WHERE room_id=?", o["id"])}


@giris_gerekli
def r_okundu(h, q, u):
    d = h.govde()
    rid, mid = int(d.get("room", 0)), int(d.get("id", 0))
    o = bir("SELECT * FROM rooms WHERE id=?", rid)
    if not o or o["kind"] == "oda" or not oda_erisim(u["id"], o):
        return h.json({"ok": True})
    yaz("INSERT INTO reads(room_id,uid,last_id) VALUES(?,?,?) ON CONFLICT(room_id,uid) DO UPDATE SET last_id=MAX(last_id,excluded.last_id)", rid, u["id"], mid)
    hub.yayinla("okundu", {"room": rid, "uid": u["id"], "id": mid}, oda_uyeleri(o))
    h.json({"ok": True})


@giris_gerekli
def r_grup_ac(h, q, u):
    d = h.govde()
    ad = str(d.get("name", "")).strip()[:30]
    if len(ad) < 2:
        return h.hata(400, "Grup adı en az 2 karakter")
    if not hiz_siniri(f"grup:{u['id']}", 5):
        return h.hata(429, "Biraz bekle")
    if bir("SELECT COUNT(*) c FROM rooms WHERE kind='grup' AND created_by=?", u["id"])["c"] >= 20:
        return h.hata(400, "En fazla 20 grup açabilirsin")
    rid = yaz("INSERT INTO rooms(name,kind,created,created_by) VALUES(?,?,?,?)", ad, "grup", time.time(), u["id"])
    uyeler = {u["id"]}
    for k in list(d.get("members") or [])[:50]:
        x = bir("SELECT id FROM users WHERE username=?", str(k).strip().lower())
        if x:
            uyeler.add(x["id"])
    for x in uyeler:
        yaz("INSERT INTO members(room_id,uid) VALUES(?,?)", rid, x)
    o = bir("SELECT * FROM rooms WHERE id=?", rid)
    hub.yayinla("dm", {"room": rid}, uyeler)
    h.json({"oda": oda_json(o, u["id"])})


@giris_gerekli
def r_grup_uye(h, q, u):
    d = h.govde()
    o = bir("SELECT * FROM rooms WHERE id=? AND kind='grup'", int(d.get("room", 0)))
    if not o or o["created_by"] != u["id"]:
        return h.hata(403, "Sadece grubu açan üye ekleyip çıkarabilir")
    x = bir("SELECT id FROM users WHERE username=?", str(d.get("username", "")).strip().lower())
    if not x:
        return h.hata(404, "Kullanıcı yok")
    if d.get("cikar"):
        if x["id"] == u["id"]:
            return h.hata(400, "Kendini çıkaramazsın, gruptan ayrıl")
        yaz("DELETE FROM members WHERE room_id=? AND uid=?", o["id"], x["id"])
    else:
        if bir("SELECT COUNT(*) c FROM members WHERE room_id=?", o["id"])["c"] >= 100:
            return h.hata(400, "Grup dolu")
        yaz("INSERT OR IGNORE INTO members(room_id,uid) VALUES(?,?)", o["id"], x["id"])
    hub.yayinla("dm", {"room": o["id"]}, oda_uyeleri(o) | {x["id"]})
    h.json({"oda": oda_json(o, u["id"])})


@giris_gerekli
def r_grup_ayril(h, q, u):
    o = bir("SELECT * FROM rooms WHERE id=? AND kind='grup'", int(h.govde().get("room", 0)))
    if not o or not oda_erisim(u["id"], o):
        return h.hata(404, "Grup yok")
    eski = oda_uyeleri(o)
    yaz("DELETE FROM members WHERE room_id=? AND uid=?", o["id"], u["id"])
    kalan = bir("SELECT uid FROM members WHERE room_id=? LIMIT 1", o["id"])
    if kalan and o["created_by"] == u["id"]:
        yaz("UPDATE rooms SET created_by=? WHERE id=?", kalan["uid"], o["id"])
    hub.yayinla("dm", {"room": o["id"]}, eski)
    h.json({"ok": True})


@giris_gerekli
def r_takip(h, q, u):
    x = bir("SELECT * FROM users WHERE username=?", str(h.govde().get("username", "")).strip().lower())
    if not x or x["id"] == u["id"]:
        return h.hata(400, "Geçersiz kullanıcı")
    if bir("SELECT 1 FROM follows WHERE follower=? AND followed=?", u["id"], x["id"]):
        yaz("DELETE FROM follows WHERE follower=? AND followed=?", u["id"], x["id"])
        durum = False
    else:
        yaz("INSERT INTO follows(follower,followed,created) VALUES(?,?,?)", u["id"], x["id"], time.time())
        durum = True
        hub.yayinla("takip", {"kim": kullanici_json(u)}, {x["id"]})
    h.json({"takip_ediyor": durum, "takipci": bir("SELECT COUNT(*) c FROM follows WHERE followed=?", x["id"])["c"]})


@giris_gerekli
def r_takip_liste(h, q, u):
    x = bir("SELECT id FROM users WHERE username=?", (q.get("username") or [""])[0].lower())
    if not x:
        return h.hata(404, "Kullanıcı yok")
    if (q.get("tur") or ["takipci"])[0] == "takip":
        r = sorgu("SELECT u.* FROM follows f JOIN users u ON u.id=f.followed WHERE f.follower=? ORDER BY f.created DESC LIMIT 200", x["id"])
    else:
        r = sorgu("SELECT u.* FROM follows f JOIN users u ON u.id=f.follower WHERE f.followed=? ORDER BY f.created DESC LIMIT 200", x["id"])
    h.json({"kullanicilar": [kullanici_json(y) for y in r]})


def klipy_url_sec(dosyalar, boyutlar, bicimler=("gif", "webp")):
    """Klipy `files` alanından (boyut -> biçim -> {url}) uygun adresi seçer; yapı biraz farklıysa da bulmaya çalışır."""
    if not isinstance(dosyalar, dict):
        return None
    for b in boyutlar:
        d = dosyalar.get(b)
        if isinstance(d, dict):
            for f in bicimler:
                x = d.get(f)
                if isinstance(x, dict) and isinstance(x.get("url"), str):
                    return x["url"]
                if isinstance(x, str) and x.startswith("http"):
                    return x
            if isinstance(d.get("url"), str):
                return d["url"]
    return None


@giris_gerekli
def r_gif(h, q, u):
    anahtar = os.environ.get("KLIPY_KEY", "")
    if not anahtar:
        return h.json({"aktif": False, "sonuclar": []})
    import urllib.request as ur, urllib.parse as up
    s = (q.get("q") or [""])[0].strip()[:60]
    try:
        yol = "search" if s else "trending"
        prm = {"per_page": 24, "customer_id": str(u["id"]), "locale": "tr_TR"}
        if s:
            prm["q"] = s
        url = f"https://api.klipy.com/api/v1/{up.quote(anahtar, safe='')}/gifs/{yol}?" + up.urlencode(prm)
        with ur.urlopen(ur.Request(url, headers={"User-Agent": "DlaxSohbet"}), timeout=8) as r:
            d = json.load(r)
        veri = d.get("data", {})
        liste = veri.get("data", []) if isinstance(veri, dict) else veri
        out = []
        for x in liste:
            f = x.get("files") or {}
            gif = klipy_url_sec(f, ("md", "hd", "sm", "xs")) or klipy_url_sec(f, ("hd", "md"))
            on = klipy_url_sec(f, ("sm", "xs", "md", "hd")) or gif
            if gif and GIF_HOST_RE.match(gif):
                out.append({"gif": gif, "onizleme": on if on and GIF_HOST_RE.match(on) else gif})
        h.json({"aktif": True, "sonuclar": out})
    except Exception as e:
        print("gif hatası:", repr(e))
        h.json({"aktif": True, "sonuclar": [], "hata": "GIF servisine ulaşılamadı"})


@giris_gerekli
def r_dm(h, q, u):
    d = h.govde()
    hedef = bir("SELECT * FROM users WHERE username=?", str(d.get("username", "")).strip().lower())
    if not hedef or hedef["id"] == u["id"]:
        return h.hata(404, "Kullanıcı bulunamadı")
    a, b = sorted((u["id"], hedef["id"]))
    ad = f"dm:{a}:{b}"
    o = bir("SELECT * FROM rooms WHERE name=? AND kind='dm'", ad)
    if not o:
        rid = yaz("INSERT INTO rooms(name,kind,created,created_by) VALUES(?,?,?,?)", ad, "dm", time.time(), u["id"])
        yaz("INSERT INTO members(room_id,uid) VALUES(?,?)", rid, a)
        yaz("INSERT INTO members(room_id,uid) VALUES(?,?)", rid, b)
        o = bir("SELECT * FROM rooms WHERE id=?", rid)
        for x in (a, b):
            hub.yayinla("dm", oda_json(o, x), {x})
    h.json({"oda": oda_json(o, u["id"])})


@giris_gerekli
def r_kullanicilar(h, q, u):
    s = (q.get("q") or [""])[0].strip().lower()[:20]
    if s:
        r = sorgu("SELECT * FROM users WHERE username LIKE ? OR lower(display) LIKE ? LIMIT 20", s + "%", s + "%")
    else:
        r = sorgu("SELECT * FROM users ORDER BY id DESC LIMIT 20")
    h.json({"kullanicilar": [kullanici_json(x) for x in r], "cevrimici": hub.cevrimici()})


@giris_gerekli
def r_profil_getir(h, q, u):
    ad = (q.get("username") or [""])[0].lower()
    x = bir("SELECT * FROM users WHERE username=?", ad)
    if not x:
        return h.hata(404, "Kullanıcı yok")
    d = kullanici_json(x, True)
    d["cevrimici"] = x["id"] in hub.cevrimici()
    n = bir("SELECT text FROM notes WHERE uid=? AND hedef=?", u["id"], x["id"])
    d["not"] = n["text"] if n else ""
    d["gonderi_sayisi"] = bir("SELECT COUNT(*) c FROM posts WHERE uid=?", x["id"])["c"]
    d["takipci"] = bir("SELECT COUNT(*) c FROM follows WHERE followed=?", x["id"])["c"]
    d["takip"] = bir("SELECT COUNT(*) c FROM follows WHERE follower=?", x["id"])["c"]
    d["takip_ediyor"] = bir("SELECT 1 FROM follows WHERE follower=? AND followed=?", u["id"], x["id"]) is not None
    d["seni_takip_ediyor"] = bir("SELECT 1 FROM follows WHERE follower=? AND followed=?", x["id"], u["id"]) is not None
    h.json({"profil": d})


@giris_gerekli
def r_profil_guncelle(h, q, u):
    d = h.govde()
    display = str(d.get("display", u["display"])).strip()[:30] or u["display"]
    status = str(d.get("status", u["status"])).strip()[:80]
    bio = str(d.get("bio", u["bio"])).strip()[:300]
    emoji = str(d.get("emoji", u["emoji"])).strip()[:8]
    renk = str(d.get("renk", u["renk"]))
    if not re.match(r"^#[0-9a-fA-F]{6}$", renk):
        renk = u["renk"]
    yaz("UPDATE users SET display=?,status=?,bio=?,emoji=?,renk=? WHERE id=?", display, status, bio, emoji, renk, u["id"])
    yeni = bir("SELECT * FROM users WHERE id=?", u["id"])
    hub.yayinla("profil", kullanici_json(yeni))
    h.json({"me": kullanici_json(yeni, True)})


@giris_gerekli
def r_not(h, q, u):
    d = h.govde()
    hedef = bir("SELECT id FROM users WHERE username=?", str(d.get("username", "")).lower())
    if not hedef:
        return h.hata(404, "Kullanıcı yok")
    t = str(d.get("text", "")).strip()[:500]
    if t:
        yaz("INSERT INTO notes(uid,hedef,text) VALUES(?,?,?) ON CONFLICT(uid,hedef) DO UPDATE SET text=excluded.text", u["id"], hedef["id"], t)
    else:
        yaz("DELETE FROM notes WHERE uid=? AND hedef=?", u["id"], hedef["id"])
    h.json({"ok": True})


def gonderi_json(p, uid):
    x = bir("SELECT * FROM users WHERE id=?", p["uid"])
    return {"id": p["id"], "text": p["text"], "image": p["image"], "video": p["video"], "created": p["created"],
            "user": kullanici_json(x) if x else None,
            "likes": bir("SELECT COUNT(*) c FROM likes WHERE post_id=?", p["id"])["c"],
            "liked": bir("SELECT 1 FROM likes WHERE post_id=? AND uid=?", p["id"], uid) is not None,
            "comments": bir("SELECT COUNT(*) c FROM comments WHERE post_id=?", p["id"])["c"]}


@giris_gerekli
def r_akis(h, q, u):
    once = int((q.get("before") or ["0"])[0])
    kim = (q.get("username") or [""])[0].lower()
    sql, a = "SELECT * FROM posts", []
    kos = []
    if once:
        kos.append("id<?")
        a.append(once)
    if (q.get("takip") or [""])[0] == "1":
        kos.append("(uid=? OR uid IN (SELECT followed FROM follows WHERE follower=?))")
        a += [u["id"], u["id"]]
    if kim:
        x = bir("SELECT id FROM users WHERE username=?", kim)
        kos.append("uid=?")
        a.append(x["id"] if x else 0)
    if kos:
        sql += " WHERE " + " AND ".join(kos)
    sql += " ORDER BY id DESC LIMIT 20"
    h.json({"gonderiler": [gonderi_json(p, u["id"]) for p in sorgu(sql, *a)]})


@giris_gerekli
def r_gonderi_at(h, q, u):
    d = h.govde()
    metin = str(d.get("text", "")).strip()[:1000]
    resim = None
    if d.get("image"):
        resim = (yuklenen_url(d["image"]) if str(d["image"]).startswith(("/", "http")) else resim_kaydet(d["image"]))
        if not resim:
            return h.hata(400, "Resim geçersiz")
    video = video_coz(d.get("video"))
    if video is None:
        return h.hata(400, "Video bağlantısı: YouTube, Vimeo ya da .mp4/.webm (https) olmalı")
    if not metin and not resim and not video:
        return h.hata(400, "Boş gönderi")
    if not hiz_siniri(f"post:{u['id']}", float(os.environ.get("POST_ARA", "5"))):
        return h.hata(429, "Biraz bekle")
    pid = yaz("INSERT INTO posts(uid,text,image,video,created) VALUES(?,?,?,?,?)", u["id"], metin, resim, video, time.time())
    p = gonderi_json(bir("SELECT * FROM posts WHERE id=?", pid), 0)
    hub.yayinla("gonderi", p)
    h.json({"ok": True})


@giris_gerekli
def r_begen(h, q, u):
    pid = int(h.govde().get("id", 0))
    if not bir("SELECT 1 FROM posts WHERE id=?", pid):
        return h.hata(404, "Gönderi yok")
    if bir("SELECT 1 FROM likes WHERE post_id=? AND uid=?", pid, u["id"]):
        yaz("DELETE FROM likes WHERE post_id=? AND uid=?", pid, u["id"])
    else:
        yaz("INSERT INTO likes(post_id,uid) VALUES(?,?)", pid, u["id"])
    h.json(gonderi_json(bir("SELECT * FROM posts WHERE id=?", pid), u["id"]))


@giris_gerekli
def r_yorumlar(h, q, u):
    pid = int((q.get("post") or ["0"])[0])
    r = sorgu("SELECT * FROM comments WHERE post_id=? ORDER BY id LIMIT 100", pid)
    out = []
    for c in r:
        x = bir("SELECT * FROM users WHERE id=?", c["uid"])
        out.append({"id": c["id"], "text": c["text"], "created": c["created"], "user": kullanici_json(x) if x else None})
    h.json({"yorumlar": out})


@giris_gerekli
def r_yorum_yaz(h, q, u):
    d = h.govde()
    pid, t = int(d.get("post", 0)), str(d.get("text", "")).strip()[:500]
    if not t or not bir("SELECT 1 FROM posts WHERE id=?", pid):
        return h.hata(400, "Yorum boş ya da gönderi yok")
    if not hiz_siniri(f"yorum:{u['id']}", 1.5):
        return h.hata(429, "Biraz bekle")
    yaz("INSERT INTO comments(post_id,uid,text,created) VALUES(?,?,?,?)", pid, u["id"], t, time.time())
    h.json({"ok": True})


@giris_gerekli
def r_gonderi_sil(h, q, u):
    pid = int(h.govde().get("id", 0))
    p = bir("SELECT * FROM posts WHERE id=?", pid)
    if not p or (p["uid"] != u["id"] and not u["admin"]):
        return h.hata(403, "Silemezsin")
    yaz("DELETE FROM posts WHERE id=?", pid)
    yaz("DELETE FROM likes WHERE post_id=?", pid)
    yaz("DELETE FROM comments WHERE post_id=?", pid)
    h.json({"ok": True})


@giris_gerekli
def r_mesaj_sil(h, q, u):
    mid = int(h.govde().get("id", 0))
    m = bir("SELECT * FROM messages WHERE id=?", mid)
    if not m or (m["uid"] != u["id"] and not u["admin"]):
        return h.hata(403, "Silemezsin")
    yaz("DELETE FROM messages WHERE id=?", mid)
    hub.yayinla("mesaj_sil", {"id": mid, "room": m["room_id"]})
    h.json({"ok": True})


def r_akim(h, q):
    u = h.kimlik()
    if not u:
        return h.hata(401, "Giriş yapmalısın")
    k = hub.ekle(u["id"])
    h.send_response(200)
    h.send_header("Content-Type", "text/event-stream")
    h.send_header("Cache-Control", "no-cache")
    h.send_header("Connection", "keep-alive")
    h.send_header("X-Accel-Buffering", "no")
    h.end_headers()
    hub.yayinla("durum", {"id": u["id"], "cevrimici": True})
    try:
        h.wfile.write(b": merhaba\n\n")
        h.wfile.flush()
        while True:
            try:
                s = k.get(timeout=15)
            except queue.Empty:
                s = ": ping\n\n"
            h.wfile.write(s.encode())
            h.wfile.flush()
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    finally:
        hub.cikar(k)
        if u["id"] not in hub.cevrimici():
            hub.yayinla("durum", {"id": u["id"], "cevrimici": False})
        h.close_connection = True


ROTALAR = {
    ("POST", "/api/kayit"): r_kayit, ("POST", "/api/giris"): r_giris, ("POST", "/api/cikis"): r_cikis,
    ("GET", "/api/ben"): r_ben, ("GET", "/api/odalar"): r_odalar, ("POST", "/api/oda"): r_oda_ac,
    ("GET", "/api/mesajlar"): r_mesajlar, ("POST", "/api/mesaj"): r_mesaj_yaz, ("POST", "/api/mesaj_sil"): r_mesaj_sil,
    ("POST", "/api/dm"): r_dm, ("GET", "/api/kullanicilar"): r_kullanicilar,
    ("GET", "/api/profil"): r_profil_getir, ("POST", "/api/profil"): r_profil_guncelle, ("POST", "/api/not"): r_not,
    ("GET", "/api/akis"): r_akis, ("POST", "/api/gonderi"): r_gonderi_at, ("POST", "/api/gonderi_sil"): r_gonderi_sil,
    ("POST", "/api/begen"): r_begen, ("GET", "/api/yorumlar"): r_yorumlar, ("POST", "/api/yorum"): r_yorum_yaz,
    ("GET", "/api/akim"): r_akim, ("POST", "/api/yukle"): r_yukle, ("POST", "/api/okundu"): r_okundu,
    ("POST", "/api/grup"): r_grup_ac, ("POST", "/api/grup_uye"): r_grup_uye, ("POST", "/api/grup_ayril"): r_grup_ayril,
    ("POST", "/api/takip"): r_takip, ("GET", "/api/takipler"): r_takip_liste, ("GET", "/api/gif"): r_gif,
}


class Sunucu(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


if __name__ == "__main__":
    print(f"DlaxSohbet http://{HOST}:{PORT}")
    Sunucu((HOST, PORT), Istek).serve_forever()
