"""Live view of the VEO camera over the USB cable, with a focus meter.
  python live_view.py      then open http://127.0.0.1:8765     (Ctrl+C stops it)
Only this laptop can open the page. Nothing is saved unless "Save picture" is pressed.
"""
import glob, json, struct, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import serial
from receive_picture import save_gray_png

HERE = Path(__file__).parent
W, H = 320, 240
lock = threading.Lock()
state = {"n": 0, "px": None, "sharp": 0, "avg": 0, "lo": 0, "hi": 0, "time": 0, "msg": "Starting the board...", "link": ""}

def sharpness(px):
    """Edge strength relative to contrast, in the middle half of the picture."""
    tot = cnt = 0
    vals = sorted(px[y * W + x] for y in range(60, 180, 3) for x in range(80, 240, 3))
    span = max(vals[int(len(vals) * .98)] - vals[int(len(vals) * .02)], 12)
    for y in range(60, 180, 2):
        r = px[y * W + 80:y * W + 240]
        for a, b in zip(r, r[2:]):
            tot += (b - a) ** 2; cnt += 1
    return round(1000 * (tot / cnt) ** .5 / span)

BRIDGE = HERE / "tools" / "bt_bridge"   # direct Bluetooth link (the Mac's /dev/cu port passes no data)
BT_ADDR = "28-56-2f-49-ca-a2"           # VEO-Test

class BtLink:
    """Same read/write as a serial port, over the Bluetooth bridge program."""
    def __init__(self):
        self.p = subprocess.Popen([str(BRIDGE), BT_ADDR], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE)
        self.buf = bytearray(); self.cv = threading.Condition()
        threading.Thread(target=self._pump, daemon=True).start()
        err = self.p.stderr.readline().decode().strip()
        if "connected" not in err:
            self.close(); raise OSError(err or "Bluetooth bridge failed")
    def _pump(self):
        for c in iter(lambda: self.p.stdout.read1(65536), b""):
            with self.cv: self.buf.extend(c); self.cv.notify()
        with self.cv: self.cv.notify()
    def read(self, n):
        with self.cv:
            if not self.buf:
                if self.p.poll() is not None: raise OSError("Bluetooth link closed")
                self.cv.wait(0.1)
            d = bytes(self.buf[:n]); del self.buf[:n]; return d
    def write(self, d): self.p.stdin.write(d); self.p.stdin.flush()
    def reset_input_buffer(self):
        with self.cv: self.buf.clear()
    def close(self): self.p.kill()

def frames(s, cmd, wait):
    """Ask for pictures with `cmd` until 4 in a row fail."""
    fails = 0
    while fails < 4:
        s.reset_input_buffer(); s.write(cmd); buf = b""; end = time.time() + wait; got = False
        while time.time() < end and not got:
            buf += s.read(8192); i = buf.find(b"VEO1")
            if i < 0 or len(buf) < i + 16: continue
            _, w, h, _, _, _, n = struct.unpack("<4sHHBBHI", buf[i:i + 16])
            if (w, h, n) != (W, H, W * H): break
            if len(buf) >= i + 20 + n:
                px = buf[i + 16:i + 16 + n]
                got = zlib.crc32(px) == struct.unpack("<I", buf[i + 16 + n:i + 20 + n])[0]
                if got:
                    v = sorted(px[::37])
                    with lock:
                        state.update(n=state["n"] + 1, px=px, sharp=sharpness(px), avg=sum(px) // len(px),
                                     lo=v[len(v) // 100], hi=v[len(v) * 99 // 100], time=time.time(), msg="",
                                     link=state["link"])
                break
        fails = 0 if got else fails + 1
        if not got: print("[no frame]", buf[:300].decode("utf8", "replace"), flush=True)

def reader():
    while True:
        try:
            ports = glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.wch*") + glob.glob("/dev/cu.SLAB*")
            if not ports:   # no USB: use Bluetooth
                state["msg"] = "No USB cable: connecting over Bluetooth..."
                try: s = BtLink()
                except OSError as e:
                    state["msg"] = f"No USB and no Bluetooth ({e}). Is the board powered?"; time.sleep(3); continue
                state["link"] = "Bluetooth"; print("Connected over Bluetooth", flush=True)
                frames(s, b"c", 20)   # full picture with damaged-row repair (about 3-4 s each)
                state["msg"] = "Bluetooth stopped answering. Reconnecting..."; s.close(); continue
            s = serial.Serial(); s.port = ports[0]; s.baudrate = 921600; s.timeout = 0.1
            s.dtr = False; s.rts = False; s.open()
            s.rts = True; time.sleep(.15); s.rts = False
            buf = b""; end = time.time() + 12
            while time.time() < end and b"Commands:" not in buf:
                buf += s.read(4096)
            print(buf.decode("utf8", "replace")[-700:], flush=True)
            if b"camera=ok" not in buf:
                state["msg"] = "Camera did not start: check its wires. Retrying..."; s.close(); time.sleep(2); continue
            state["link"] = "USB"
            frames(s, b"L", 8)
            state["msg"] = "No picture from the board. Restarting it..."; s.close()
        except (serial.SerialException, OSError) as e:
            state["msg"] = f"Link problem: {e}"; time.sleep(1)

PAGE = r"""<!DOCTYPE html><meta charset=utf8><title>VEO live camera</title><style>
body{background:#14171c;color:#e8eaee;font:16px system-ui;margin:0;padding:20px;display:flex;flex-direction:column;align-items:center;gap:12px}
img{width:min(92vw,860px);background:#000;border-radius:8px}button{font:inherit;padding:8px 14px;border-radius:6px;border:0}
#bar{width:min(92vw,860px);height:22px;background:#2b313b;border-radius:6px;overflow:hidden}#fill{height:100%;background:#3fb27f;width:0}
</style><img id=im alt="waiting for camera"><div id=bar><div id=fill></div></div><div id=t>Connecting...</div>
<div><label><input type=checkbox id=ac checked> Boost contrast (view only)</label>
<button onclick="r=(r+90)%360;im.style.transform='rotate('+r+'deg)'">Rotate</button>
<button onclick="best=0">Reset best</button>
<button onclick="fetch('/save',{method:'POST'}).then(x=>x.text()).then(x=>s.textContent=x)">Save picture</button> <span id=s></span></div>
<div style="width:min(92vw,860px);display:flex;gap:8px;flex-wrap:wrap"><input id=q dir=auto style="flex:1;min-width:220px;font:inherit;padding:9px;border-radius:6px;border:0" placeholder="read this / اقرا ده"><button onclick="send($('q').value)">Send</button>
<button onclick="mic('en-US',this)">🎤 English</button><button onclick="mic('ar-EG',this)">🎤 عربي</button></div>
<div id=res style="width:min(92vw,860px);background:#20252d;border-radius:8px;padding:14px;box-sizing:border-box;white-space:pre-wrap;unicode-bidi:plaintext">Results show here</div><audio id=au controls></audio>
<script>const SIL='data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';let busy=0,rec=null;async function send(t){t=t.trim();if(!t||busy)return;busy=1;$('res').textContent='Working on: '+t+' ... hold still (up to 15 s)';
try{const d=await(await fetch('/do',{method:'POST',body:JSON.stringify({text:t})})).json();
$('res').textContent=d.error?'ERROR: '+d.error:[['You',d.you],['Understood',d.intent],['Action',d.action],['Text read',d.ocr],['Reading',d.status],['Document type',d.doc],['Found',d.found],['Answer',d.answer],['Answer from',d.source],['Sound',d.sound]].filter(x=>x[1]).map(x=>x[0]+': '+x[1]).join('\n');
if(d.audio){$('au').src=d.audio;/* the Mac itself plays it; this player is only for replaying */}}catch(e){$('res').textContent='ERROR: '+e}busy=0}
function mic(l,b){const S=window.SpeechRecognition||window.webkitSpeechRecognition;if(!S){$('res').textContent='Voice needs Google Chrome. Type instead.';return}
$('au').pause();rec=new S();rec.lang=l;const o=b.textContent;b.textContent='Listening...';rec.onresult=e=>{$('q').value=e.results[0][0].transcript;send($('q').value)};
rec.onerror=e=>{$('res').textContent='Microphone: '+e.error};rec.onend=()=>b.textContent=o;rec.start()}
document.addEventListener('keydown',e=>{if(e.key=='Enter'&&e.target.id=='q')send($('q').value)});
let r=0,n=0,best=0;const $=i=>document.getElementById(i);async function go(){try{const d=await(await fetch('/stat')).json();
if(d.n!=n){n=d.n;im.src='/frame.png?n='+n+'&ac='+($('ac').checked?1:0)}
best=Math.max(best,d.sharp);$('fill').style.width=(best?100*d.sharp/best:0)+'%';
const age=d.time?Math.round(Date.now()/1000-d.time):0;
$('t').textContent=d.msg||('Focus: '+d.sharp+' (best '+best+')   Brightness: '+d.avg+(d.avg<40?' - too dark, add light':d.avg>215?' - too bright':'')+'   Link: '+d.link+'   Picture '+n+(age>6?' - STALE, '+age+' s old':''));
}catch(e){$('t').textContent='Live view program stopped'}setTimeout(go,250)}go()</script>"""

BACKEND = "http://127.0.0.1:8000/api/v1"

class Fail(Exception): pass

def api(path, data, kind="application/json"):
    req = urllib.request.Request(BACKEND + path, data=data, headers={"Content-Type": kind})
    try:
        return json.load(urllib.request.urlopen(req, timeout=90))
    except urllib.error.HTTPError as e:
        try: raise Fail(json.load(e)["error"]["message"])
        except (ValueError, KeyError, TypeError): raise Fail(f"backend error {e.code}")
    except OSError as e:
        raise Fail(f"backend not reachable: {e}")

def ask(task, lang):
    return api("/ask", json.dumps({"task": task, "answer_lang": lang}).encode())

player = None
def hush():
    if player and player.poll() is None: player.terminate()

def speak(url):
    """Play the answer on the Mac's sound output (browsers block automatic sound)."""
    global player
    try: wav = urllib.request.urlopen(BACKEND + url[len("/api/v1"):], timeout=60).read()
    except OSError as e: raise Fail(f"no speech from the backend: {e}")
    f = Path(tempfile.gettempdir()) / "veo_answer.wav"
    f.write_bytes(wav); hush()
    player = subprocess.Popen(["afplay", str(f)])
    time.sleep(.2)
    if player.poll() not in (None, 0): return "could not play on the Mac"
    return f"playing on the Mac ({(len(wav) - 44) / 32000:.1f} s)"

def capture():
    """Use a picture taken entirely after the command, then run OCR on it."""
    n0 = state["n"]; end = time.time() + 25
    while state["n"] < n0 + 2:
        if time.time() > end: raise Fail("no new picture from the camera: " + state["msg"])
        time.sleep(.1)
    with lock: px = state["px"]
    return api(f"/frames?width={W}&height={H}&format=gray8&lang=auto", px, "application/octet-stream")

def do(text):
    """One typed/spoken command, handled by VEO's own language ID + intent model."""
    hush()
    c = api("/command", json.dumps({"text": text}).encode())
    r = {"you": text, "intent": f"{c['intent']} ({c['confidence']:.0%}, {c['text_lang']})", "action": c["action"],
         "audio": c.get("audio_url"), "answer": c.get("message") or ""}
    if c["action"] == "capture":
        f = capture(); o = f["ocr"]
        r["ocr"] = o["text"]; r["status"] = f"{o['status']}, {o['lang']}, confidence {o['mean_confidence']:.0%}"
        r["doc"] = f["nlp"]["doc_type"]["label"]
        r["found"] = ", ".join(f"{e['type']}: {e['text']}" for e in f["nlp"]["entities"])
        a = ask("read", o["lang"]); r["answer"] = a["answer"]; r["audio"] = a["audio_url"]
    elif c.get("answer"):
        r["answer"] = c["answer"]["answer"]; r["source"] = c["answer"]["source"]
    if r["audio"]: r["sound"] = speak(r["audio"])
    return r

class Web(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, body, kind):
        self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        with lock: st = dict(state)
        px = st.pop("px")
        if self.path.startswith("/stat"): return self.out(json.dumps(st).encode(), "application/json")
        if self.path.startswith("/api/v1/audio/"):
            try: return self.out(urllib.request.urlopen(BACKEND + self.path[len("/api/v1"):], timeout=60).read(), "audio/wav")
            except OSError: return self.send_error(502)
        if self.path.startswith("/frame.png"):
            if px is None: return self.send_error(404)
            if "ac=1" in self.path and st["hi"] > st["lo"]:
                px = px.translate(bytes(max(0, min(255, (v - st["lo"]) * 255 // (st["hi"] - st["lo"]))) for v in range(256)))
            f = PNG.joinpath(f".live_{threading.get_ident()}.png"); save_gray_png(f, W, H, px); d = f.read_bytes(); f.unlink()
            return self.out(d, "image/png")
        self.out(PAGE.encode(), "text/html; charset=utf-8")
    def do_POST(self):
        if self.headers.get("Origin") not in (None, "http://127.0.0.1:8765", "http://localhost:8765"): return self.send_error(403)
        if self.path == "/do":
            try:
                body = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 4000))
                res = do(json.loads(body)["text"])
            except Fail as e: res = {"error": str(e)}
            except Exception as e: res = {"error": f"{type(e).__name__}: {e}"}
            return self.out(json.dumps(res).encode(), "application/json")
        with lock: px = state["px"]
        if self.path != "/save" or px is None: return self.send_error(404)
        f = PNG / f"live_{time.strftime('%H%M%S')}.png"; save_gray_png(f, W, H, px); self.out(f"Saved {f.name}".encode(), "text/plain")

PNG = HERE / "pictures"; PNG.mkdir(exist_ok=True)
threading.Thread(target=reader, daemon=True).start()
print("Live view: http://127.0.0.1:8765", flush=True)
try: ThreadingHTTPServer(("127.0.0.1", 8765), Web).serve_forever()
except KeyboardInterrupt: sys.exit()
