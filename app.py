"""Owner-only read-only dashboard. Secrets are supplied by the server environment."""
import os, hmac, secrets
from datetime import timedelta
from urllib.parse import urlsplit
from authlib.integrations.flask_client import OAuth
from flask import Flask, request, jsonify, Response, render_template_string, session, redirect, url_for
from setup_wizard import setup_status
from homepilot import list_devices
app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("AUTH_SECRET"),SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_NAME="__Host-homepilot",PERMANENT_SESSION_LIFETIME=timedelta(hours=4))
oauth=OAuth(app)
oauth.register(name="google",client_id=os.environ.get("GOOGLE_CLIENT_ID"),client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",client_kwargs={"scope":"openid email","code_challenge_method":"S256"})
def configured():
    base=os.environ.get("AUTH_BASE_URL","")
    u=urlsplit(base)
    return bool(len(app.secret_key or "")>=32 and os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("GOOGLE_CLIENT_SECRET") and os.environ.get("ALLOWED_EMAIL","").strip() and u.scheme=="https" and u.netloc and not u.username and not u.password and not u.path and not u.query and not u.fragment)
def authorized(info):
    return bool(info and info.get("email_verified") is True and info.get("sub") and isinstance(info.get("email"),str) and hmac.compare_digest(info["email"].strip().lower().encode(),os.environ.get("ALLOWED_EMAIL","").strip().lower().encode()))
@app.before_request
def protect():
    if not configured():
        return Response("Google owner access not configured",503)
    if request.host != urlsplit(os.environ["AUTH_BASE_URL"]).netloc:
        return redirect(os.environ["AUTH_BASE_URL"]+"/login")
    if request.endpoint in {"login","callback"}:
        return
    if not authorized(session.get("owner")):
        return (jsonify(error="Owner authentication required"),401) if request.path.startswith("/api/") else redirect("/login")
@app.get("/login")
def login():
    if request.args.get("start")!="1":
        return render_template_string('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>HomePilot</title><main style="max-width:400px;margin:15vh auto;padding:24px;font:18px system-ui"><h1>HomePilot</h1><p>Private smart home dashboard</p><a href="/login?start=1">Sign in with Google</a></main>')
    session.clear()
    return oauth.google.authorize_redirect(os.environ["AUTH_BASE_URL"]+"/auth/callback",prompt="select_account")
@app.get("/auth/callback")
def callback():
    try:
        if not request.args.get("state") or not request.args.get("code"):
            return Response("Invalid Google callback",401)
        token=oauth.google.authorize_access_token()
        info=token.get("userinfo")
        if not authorized(info):
            session.clear()
            return Response("Account not authorized",403)
        session.clear()
        session.permanent=True
        session["owner"]={k:info[k] for k in ("sub","email","email_verified")}
        session["logout_csrf"]=secrets.token_urlsafe(32)
        return redirect("/")
    except Exception:
        session.clear()
        return Response("Google sign-in failed",401)
@app.post("/logout")
def logout():
    expected=session.get("logout_csrf","")
    if not expected or not hmac.compare_digest(expected,request.form.get("csrf","")):
        return Response("Invalid logout request",403)
    session.clear()
    return redirect("/login")
@app.after_request
def secure(response):
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return response
def free_confirmed():
    return os.environ.get("HOMEPILOT_FREE_CONFIRMED")=="true"
@app.get("/api/diagnostics")
def diagnostics():
    return jsonify(setup_status(free_confirmed()))
@app.get("/api/devices")
def devices():
    if not free_confirmed():
        return jsonify(error="Free entitlement not confirmed"),409
    try:
        return jsonify(devices=list_devices())
    except Exception:
        return jsonify(error="Discovery failed; verify account linking and diagnostics"),502
PAGE="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>HomePilot</title><style>
*{box-sizing:border-box}body{margin:0;background:#101820;color:#edf6f5;font:16px system-ui}main{max-width:900px;margin:auto;padding:24px 16px}header{margin-bottom:24px}small{color:#9cb5bc}h1{font-size:2rem;margin:8px 0}section{background:#1a2932;border:1px solid #344951;border-radius:16px;padding:20px;margin-bottom:16px}a{color:#9debd4}button{border:0;border-radius:10px;padding:14px 18px;background:#9debd4;color:#102521;font-weight:700;width:100%;font-size:1rem}li{margin:12px 0}article{padding:12px 0;border-top:1px solid #344951;overflow-wrap:anywhere}.grid{display:grid;gap:16px}@media(min-width:700px){.grid{grid-template-columns:1fr 1fr}button{width:auto}}.pill{color:#9debd4}
</style><main><header><small>HOME / GRID CONNECT</small><h1>HomePilot</h1><span class="pill">Read-only · Owner access</span><form method="post" action="/logout"><input type="hidden" name="csrf" value="{{session.logout_csrf}}"><button>Sign out</button></form></header><div class="grid"><section><h2>Guided setup</h2><ol><li>Confirm free entitlement in <a href="https://platform.tuya.com/">Tuya developer portal</a>.</li><li>Link the existing OEM account if supported. Never reset devices.</li><li>Set credentials and matching region in the hosting environment.</li><li>Set HOMEPILOT_FREE_CONFIRMED=true only after confirming entitlement.</li></ol></section><section><h2>Connection</h2><p>{{ stage }}</p><p>{{ next_action }}</p><form method="get" action="/"><button name="check" value="1">Check connection</button></form></section></div><section><h2>Devices</h2>{% if checked %}{% if error %}<p>{{error}}</p>{% elif inventory %}{% for d in inventory %}<article><strong>{{d.name or 'Unnamed device'}}</strong><p>{{d.category or 'Unknown category'}} · {{'Online' if d.online is sameas true else 'Offline' if d.online is sameas false else 'Unknown status'}}</p></article>{% endfor %}{% else %}<p>No devices discovered.</p>{% endif %}{% else %}<p>Check connection to discover your linked devices.</p>{% endif %}</section></main></html>"""
@app.get("/")
def dashboard():
    checked=request.args.get("check")=="1"
    result=setup_status(free_confirmed()) if checked else {"stage":"Not checked","next":"Run a read-only connection check."}
    inventory=[]; error=None
    if checked and result["stage"]=="discovered":
        try: inventory=list_devices()
        except Exception: error="Device discovery failed."
    elif checked and result["stage"]!="no_devices":
        error="Complete the connection setup first."
    return render_template_string(PAGE,stage=result["stage"],next_action=result["next"],inventory=inventory,error=error,checked=checked)
