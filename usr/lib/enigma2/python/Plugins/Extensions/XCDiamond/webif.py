# -*- coding: utf-8 -*-
"""Small web interface to manage the Xtream accounts from a phone or computer.

Runs a tiny HTTP server (Twisted, already present in Enigma2) on port 8765, always on while
the box is up. It reuses core's server CRUD, so there is no duplicated logic. Every API call
needs the token shown on the TV (carried inside the QR as ?t=...), so nobody on the LAN can
read or change the accounts without it. Passwords are never sent to the browser.
"""

import hashlib
import hmac
import json
import os
import socket
import time

from . import core
from .store import write_private

PORT = 8765
TOKEN_FILE = os.path.join(core.DATA_DIR, "webif.token")
# hex characters = 128 bits (the old 8-character tokens are replaced)
TOKEN_LEN = 32
MAX_FAILS = 10                 # wrong tokens from one address...
# ...within this many seconds lock that address out for as long
FAIL_WINDOW = 300
_fails = {}                    # ip -> [times of the failed attempts]

try:
    from twisted.web import server as _tw_server, resource as _tw_resource
    from twisted.internet import reactor
    _HAVE_TWISTED = True
except Exception:
    _HAVE_TWISTED = False

_listener = None
_token = None


# ------------------------------------------------------------------ helpers

def _to_text(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value if value is not None else u""


def _want_simple():
    """True = short 6-digit code (easy to type); False = long 128-bit token."""
    try:
        return core.cfg.webif_security.value != "strong"
    except Exception:
        return True


def _valid(tok):
    """A saved/cached token is valid only if it matches the current security mode."""
    if not tok:
        return False
    if _want_simple():
        return len(tok) == 6 and tok.isdigit()
    return len(tok) >= TOKEN_LEN


def token():
    """Stable per-box token, kept across restarts so the QR stays valid.
    If the security mode changed, the old token no longer matches and a new one is made."""
    global _token
    if _valid(_token):
        return _token
    try:
        with open(TOKEN_FILE) as f:
            saved = f.read().strip()
        if _valid(saved):
            _token = saved
            return _token
    except (IOError, OSError):
        pass
    return new_token()


def new_token():
    """Make (and save) a new token: the old QR / link stop working.
    Simple mode: a 6-digit code (brute force is stopped by the lock-out below).
    Strong mode: a 128-bit hex token."""
    global _token
    if _want_simple():
        n = 0
        for b in bytearray(os.urandom(4)):
            n = (n << 8) | b
        _token = "%06d" % (n % 1000000)
    else:
        _token = hashlib.sha256(os.urandom(32)).hexdigest()[:TOKEN_LEN]
    try:
        core._ensure_data_dir()
        write_private(TOKEN_FILE, _token)
    except (IOError, OSError) as e:
        print("[XCDiamond] webif: cannot save the token: %s" % e)
    return _token


def _locked_out(ip, now=None):
    now = now or time.time()
    recent = [t for t in _fails.get(ip, []) if now - t < FAIL_WINDOW]
    if recent:
        _fails[ip] = recent
    else:
        _fails.pop(ip, None)
    return len(recent) >= MAX_FAILS


def _failed(ip, now=None):
    _fails.setdefault(ip, []).append(now or time.time())


def check_token(got, ip):
    """True when the token is right and the address is not locked out."""
    if _locked_out(ip):
        return False
    if got and hmac.compare_digest(str(got), str(token())):
        return True
    _failed(ip)
    return False


def enabled():
    try:
        return bool(core.cfg.webif.value)
    except AttributeError:
        return True


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def info():
    """For the TV panel / QR: address and token."""
    ip = lan_ip()
    return {
        "ip": ip,
        "port": PORT,
        "token": token(),
        "url": "http://%s:%d/?t=%s" % (ip, PORT, token()),
    }


def _sid(srv):
    raw = u"%s|%s|%s" % (srv["server"].rstrip(
        "/").lower(), srv["username"], srv["password"])
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]


def _status_key(srv):
    """Full md5 used by servers.py as the cache key (same formula)."""
    raw = u"%s|%s|%s" % (srv["server"].rstrip(
        "/").lower(), srv["username"], srv["password"])
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _status_map():
    """Last known server states, written by the Servers screen (no new checks from the web)."""
    from .store import load_json
    data = load_json(os.path.join(core.DATA_DIR, "server_cache.json"), {})
    return data if isinstance(data, dict) else {}


def _find(sid):
    for srv in core.read_servers():
        if _sid(srv) == sid:
            return srv
    return None


def _is_active(srv):
    try:
        return (srv["server"].rstrip("/") == core.cfg.server.value.rstrip("/")
                and srv["username"] == core.cfg.username.value)
    except Exception:
        return False


def _server_list():
    cache = _status_map()
    out = []
    for srv in core.read_servers():
        hit = cache.get(_status_key(srv)) or {}
        res = hit.get("res") or {}
        out.append({
            "id": _sid(srv),
            "name": srv.get("name") or srv["username"],
            "server": srv["server"],
            "username": srv["username"],
            "has_pw": bool(srv.get("password")),
            "active": _is_active(srv),
            # on | warn | ban | off | "" (never checked)
            "status": res.get("state") or "",
            # when the TV last checked it (0 = never)
            "checked": int(hit.get("t", 0)),
        })
    return out


# ------------------------------------------------------------------ API actions

def _api(path, data):
    """Return (dict, http_status). data: parsed JSON body for POST actions."""
    if path == "/api/servers":
        servers = _server_list()
        return {"ok": True, "servers": servers,
                "active_count": len(servers)}, 200

    if path == "/api/add":
        name = _to_text(data.get("name")).strip()
        server = _to_text(data.get("server")).strip()
        user = _to_text(data.get("username")).strip()
        pw = _to_text(data.get("password"))
        if not server or not user:
            return {"ok": False, "error": "server and username are required"}, 400
        problem = core.check_account_fields(name, server, user, pw)
        if problem:
            return {"ok": False, "error": problem}, 400
        core.add_server(name, server, user, pw)
        return {"ok": True}, 200

    if path == "/api/edit":
        srv = _find(_to_text(data.get("id")))
        if not srv:
            return {"ok": False, "error": "not found"}, 404
        name = _to_text(data.get("name")).strip()
        server = _to_text(data.get("server")).strip() or srv["server"]
        user = _to_text(data.get("username")).strip() or srv["username"]
        pw = _to_text(data.get("password"))
        if not pw:                       # empty password field -> keep the current one
            pw = srv["password"]
        problem = core.check_account_fields(name, server, user, pw)
        if problem:
            return {"ok": False, "error": problem}, 400
        core.edit_server(srv, name, server, user, pw)
        return {"ok": True}, 200

    if path == "/api/remove":
        srv = _find(_to_text(data.get("id")))
        if not srv:
            return {"ok": False, "error": "not found"}, 404
        core.remove_server(srv)
        return {"ok": True}, 200

    if path == "/api/activate":
        srv = _find(_to_text(data.get("id")))
        if not srv:
            return {"ok": False, "error": "not found"}, 404
        core.apply_server(srv)
        return {"ok": True}, 200

    return {"ok": False, "error": "unknown endpoint"}, 404


# ------------------------------------------------------------------ HTTP resource

if _HAVE_TWISTED:

    class _Root(_tw_resource.Resource):
        isLeaf = True

        def render_GET(self, request):
            return self._dispatch(request)

        def render_POST(self, request):
            return self._dispatch(request)

        def _dispatch(self, request):
            path = _to_text(request.path)
            if path in ("/", "/index.html"):
                request.setHeader(b"Content-Type", b"text/html; charset=utf-8")
                return _PAGE.encode("utf-8")

            # everything under /api needs the token
            if path.startswith("/api/"):
                got = request.args.get(b"t") or request.args.get("t") or [b""]
                got = _to_text(got[0])
                try:
                    ip = request.getClientAddress().host
                except Exception:
                    try:
                        ip = request.getClientIP()
                    except Exception:
                        ip = "?"
                if not check_token(got, ip):
                    request.setResponseCode(403)
                    request.setHeader(b"Content-Type", b"application/json")
                    return json.dumps(
                        {"ok": False, "error": "bad token"}).encode("utf-8")

                data = {}
                try:
                    body = request.content.read()
                    if body:
                        data = json.loads(_to_text(body))
                except Exception:
                    data = {}

                if not isinstance(data, dict):
                    data = {}
                try:
                    result, status = _api(path, data)
                # invalid field (see check_account_fields)
                except ValueError as e:
                    result, status = {"ok": False, "error": u"%s" % e}, 400
                except Exception as e:
                    print("[XCDiamond] webif %s: %s" % (path, e))
                    result, status = {
                        "ok": False, "error": "internal error"}, 500
                request.setResponseCode(status)
                request.setHeader(b"Content-Type", b"application/json")
                return json.dumps(result).encode("utf-8")

            request.setResponseCode(404)
            return b"not found"

        def render(self, request):
            # basic hardening headers for every answer
            request.setHeader(b"X-Content-Type-Options", b"nosniff")
            request.setHeader(b"X-Frame-Options", b"DENY")
            request.setHeader(b"Referrer-Policy", b"no-referrer")
            request.setHeader(b"Cache-Control", b"no-store")
            return _tw_resource.Resource.render(self, request)


def start():
    """Start the web interface (idempotent). Always on while the box runs."""
    global _listener
    if _listener is not None:
        return True
    if not enabled():
        print("[XCDiamond] webif: switched off in the settings")
        return False
    if not _HAVE_TWISTED:
        print("[XCDiamond] webif: twisted.web not available, web interface disabled")
        return False
    try:
        _listener = reactor.listenTCP(PORT, _tw_server.Site(_Root()))
        # the token is never written to the log
        print("[XCDiamond] webif on port %d" % PORT)
        return True
    except Exception as e:
        print("[XCDiamond] webif start failed: %s" % e)
        return False


def stop():
    global _listener
    if _listener is not None:
        try:
            _listener.stopListening()
        except Exception:
            pass
        _listener = None


# ------------------------------------------------------------------ the page

_PAGE = u"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>XC Diamond - Accounts</title>
<style>
 :root{--bg:#0d0f12;--panel:#171a1f;--line:#262b32;--text:#e9e5dc;--dim:#8b8f98;--gold:#d8a24a;--accent:#4a90d8;--danger:#c0504a;--ok:#4aa06a}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--text);font:16px/1.4 -apple-system,Segoe UI,Roboto,sans-serif;padding:16px;max-width:680px;margin:0 auto}
 h1{font-size:22px;letter-spacing:.08em;text-transform:uppercase;margin:4px 0 2px}
 .sub{color:var(--dim);font-size:13px;margin-bottom:18px}
 .card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:12px}
 .card.active{border-color:var(--gold)}
 .row{display:flex;align-items:center;gap:10px}
 .name{font-weight:600;font-size:17px}
 .tag{font-size:11px;color:var(--gold);border:1px solid var(--gold);border-radius:6px;padding:1px 6px;letter-spacing:.08em}
 .meta{color:var(--dim);font-size:13px;margin-top:4px;word-break:break-all}
 .acts{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px;padding-bottom:12px;border-bottom:1px solid var(--line)}
 .hd{display:flex;align-items:center;gap:10px;margin-bottom:4px}
 button{font:inherit;border:1px solid var(--line);background:#20242b;color:var(--text);border-radius:8px;padding:8px 14px;cursor:pointer}
 button:active{transform:translateY(1px)}
 .p{background:var(--gold);border-color:var(--gold);color:#000;font-weight:600}
 .d{color:var(--danger);border-color:#3a2a2a}
 .add{width:100%;margin:6px 0 18px;background:#20242b;border-style:dashed}
 dialog{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:14px;width:92%;max-width:440px;padding:18px}
 dialog::backdrop{background:rgba(0,0,0,.6)}
 label{display:block;font-size:12px;color:var(--dim);margin:12px 0 4px;letter-spacing:.06em;text-transform:uppercase}
 input{width:100%;background:#0f1216;border:1px solid var(--line);color:var(--text);border-radius:8px;padding:10px;font:inherit}
 .dact{display:flex;gap:8px;justify-content:flex-end;margin-top:18px}
 .hint{color:var(--dim);font-size:12px;line-height:1.4;margin-top:10px;border-left:2px solid var(--gold);padding-left:10px}
 .hint b{color:var(--text)}
 .err{color:var(--danger);font-size:13px;min-height:18px;margin-top:6px}
 .empty{color:var(--dim);text-align:center;padding:30px}
 .dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px;background:var(--dim);vertical-align:middle;flex:none}
 .dot.on{background:var(--ok)} .dot.warn{background:var(--gold)} .dot.ban,.dot.off{background:var(--danger)}
</style></head>
<body>
 <h1>XC Diamond</h1>
 <div class="sub" id="sub">Manage your accounts</div>
 <button class="add" onclick="openForm()">+ Add account</button>
 <div id="list"><div class="empty">Loading...</div></div>

 <dialog id="dlg"><form method="dialog" onsubmit="return false">
  <div id="dtitle" style="font-size:18px;font-weight:600">Account</div>
  <input type="hidden" id="f_id">
  <label>Name (optional)</label><input id="f_name" placeholder="Home, Backup...">
  <label>Server address</label><input id="f_server" placeholder="http://server.com:8080  —  or  http://portal/c/" autocapitalize="off" autocomplete="off">
  <label>Username  /  MAC</label><input id="f_user" placeholder="username  —  or MAC 00:1A:79:AA:BB:CC" autocapitalize="off" autocomplete="off">
  <label>Password</label><input id="f_pw" type="password" placeholder="(unchanged)" autocapitalize="off" autocomplete="off">
  <div class="hint">Stalker / MAG portal? Put the <b>MAC</b> in Username (e.g. 00:1A:79:AA:BB:CC) and leave the Password empty.</div>
  <div class="err" id="err"></div>
  <div class="dact"><button type="button" onclick="dlg.close()">Cancel</button>
   <button type="button" class="p" onclick="save()">Save</button></div>
 </form></dialog>

<script>
var T=new URLSearchParams(location.search).get('t')||'';
var dlg=document.getElementById('dlg');
function api(path,body){return fetch(path+'?t='+encodeURIComponent(T),
  {method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
  .then(function(r){return r.json().then(function(j){return{status:r.status,j:j}})});}
function esc(s){return String(s==null?'':s).replace(/[&<>"'`]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;'}[c]})}
var SERVERS={};
var STNAME={on:'Online',warn:'Warning',ban:'Banned',off:'Offline'};
function stLabel(s){return s.status?(STNAME[s.status]||s.status):'Not checked';}
function load(){api('/api/servers').then(function(x){
  if(x.status===403){document.getElementById('list').innerHTML='<div class="empty">Invalid or missing token.<br>Open the link from the QR on your TV.</div>';return;}
  var L=x.j.servers||[],h='';SERVERS={};
  var online=L.filter(function(s){return s.status==='on';}).length;
  document.getElementById('sub').textContent='N° '+L.length+' account'+(L.length===1?'':'s')+(L.length?'  ·  '+online+' online':'');
  if(!L.length)h='<div class="empty">No accounts yet.</div>';
  L.forEach(function(s){
   SERVERS[s.id]=s;
   var id=esc(s.id);
   h+='<div class="card'+(s.active?' active':'')+'">'
    +'<div class="acts">'
    +(s.active?'':'<button class="p" data-act="act" data-id="'+id+'">Activate</button>')
    +'<button data-act="edit" data-id="'+id+'">Edit</button>'
    +'<button class="d" data-act="del" data-id="'+id+'">Delete</button>'
    +'</div>'
    +'<div class="hd"><span class="dot '+esc(s.status||'')+'" title="'+esc(stLabel(s))+'"></span><span class="name">'+esc(s.name)+'</span>'+(s.active?'<span class="tag">ACTIVE</span>':'')+'</div>'
    +'<div class="meta">'+esc(s.server)+'  &middot;  '+esc(s.username)+'  &middot;  '+esc(stLabel(s))+'</div>'
    +'</div>';
  });
  document.getElementById('list').innerHTML=h;
});}
document.getElementById('list').addEventListener('click',function(ev){
  var b=ev.target.closest('button[data-act]');if(!b)return;
  var s=SERVERS[b.getAttribute('data-id')];if(!s)return;
  var a=b.getAttribute('data-act');
  if(a==='act')act(s.id);else if(a==='edit')edit(s);else if(a==='del')del(s.id,s.name);
});
function openForm(){document.getElementById('dtitle').textContent='Add account';
 ['f_id','f_name','f_server','f_user','f_pw'].forEach(function(i){document.getElementById(i).value=''});
 document.getElementById('err').textContent='';dlg.showModal();document.getElementById('f_pw').placeholder='';}
function edit(s){document.getElementById('dtitle').textContent='Edit account';
 document.getElementById('f_id').value=s.id;document.getElementById('f_name').value=s.name||'';
 document.getElementById('f_server').value=s.server||'';document.getElementById('f_user').value=s.username||'';
 document.getElementById('f_pw').value='';document.getElementById('f_pw').placeholder='(unchanged)';
 document.getElementById('err').textContent='';dlg.showModal();}
function save(){var id=document.getElementById('f_id').value;
 var b={id:id,name:document.getElementById('f_name').value,server:document.getElementById('f_server').value,
  username:document.getElementById('f_user').value,password:document.getElementById('f_pw').value};
 api(id?'/api/edit':'/api/add',b).then(function(x){
  if(x.j.ok){dlg.close();load();}else{document.getElementById('err').textContent=x.j.error||'Error';}});}
function act(id){api('/api/activate',{id:id}).then(load);}
function del(id,name){if(confirm('Delete "'+name+'"?'))api('/api/remove',{id:id}).then(load);}
load();
</script>
</body></html>"""
