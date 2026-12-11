"""Owner-only read-only dashboard. Secrets are supplied by the server environment."""
import os, hmac, secrets
from datetime import timedelta
from urllib.parse import urlsplit
from authlib.integrations.flask_client import OAuth
from flask import Flask, request, jsonify, Response, render_template_string, session, redirect, url_for
from setup_wizard import setup_status
from homepilot import list_devices
from owner_store import owner_subject, claim_owner, is_owner
app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("AUTH_SECRET"),SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_NAME="__Host-homepilot",PERMANENT_SESSION_LIFETIME=timedelta(hours=4))
oauth=OAuth(app)
def auth_issuer():
    value=os.environ.get("AUTH0_ISSUER","")
    u=urlsplit(value)
    if u.scheme=="https" and u.hostname and u.hostname.endswith(".auth0.com") and u.netloc==u.hostname and u.path=="/" and not u.query and not u.fragment:
        return value
    return ""
oauth.register(name="auth0",client_id=os.environ.get("AUTH0_CLIENT_ID"),client_secret=os.environ.get("AUTH0_CLIENT_SECRET"),server_metadata_url=auth_issuer()+".well-known/openid-configuration",client_kwargs={"scope":"openid email","code_challenge_method":"S256","token_endpoint_auth_method":"client_secret_post"})
def configured():
    base=os.environ.get("AUTH_BASE_URL","")
    u=urlsplit(base)
    return bool(len(app.secret_key or "")>=32 and auth_issuer() and os.environ.get("AUTH0_CLIENT_ID") and os.environ.get("AUTH0_CLIENT_SECRET") and os.environ.get("DATABASE_URL","").strip() and u.scheme=="https" and u.netloc and not u.username and not u.password and not u.path and not u.query and not u.fragment)
def verified(info):
    return bool(info and auth_issuer() and info.get("iss")==auth_issuer() and info.get("email_verified") is True and isinstance(info.get("sub"),str) and info["sub"].startswith("google-oauth2|") and len(info["sub"])>len("google-oauth2|"))
def identity_key(info):
    return info["iss"]+"#"+info["sub"]
def authorized(info):
    return verified(info) and is_owner(identity_key(info))
def establish_owner(info):
    session.clear()
    session.permanent=True
    session["owner"]={"sub":info["sub"],"iss":info["iss"],"email_verified":True}
    session["logout_csrf"]=secrets.token_urlsafe(32)
@app.before_request
def protect():
    if not configured():
        return Response("Google owner access not configured",503)
    if request.host != urlsplit(os.environ["AUTH_BASE_URL"]).netloc:
        return redirect(os.environ["AUTH_BASE_URL"]+"/login")
    if request.endpoint in {"login","callback","bootstrap"}:
        return
    try:
        allowed=authorized(session.get("owner"))
    except Exception:
        return Response("Owner storage unavailable",503)
    if not allowed:
        return (jsonify(error="Owner authentication required"),401) if request.path.startswith("/api/") else redirect("/login")
@app.get("/login")
def login():
    if request.args.get("start")!="1":
        return render_template_string('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>HomePilot</title><main style="max-width:400px;margin:15vh auto;padding:24px;font:18px system-ui"><h1>HomePilot</h1><p>Private smart home dashboard</p><a href="/login?start=1">Sign in with Google</a></main>')
    session.clear()
    return oauth.auth0.authorize_redirect(os.environ["AUTH_BASE_URL"]+"/auth/callback",connection="google-oauth2",prompt="login")
@app.get("/auth/callback")
def callback():
    try:
        if not request.args.get("state") or not request.args.get("code"):
            return Response("Invalid Google callback",401)
        token=oauth.auth0.authorize_access_token()
        info=token.get("userinfo")
        if not token.get("id_token") or not verified(info):
            session.clear()
            return Response("Account not authorized",403)
        current=owner_subject()
        if current is None:
            session.clear()
            session["pending_owner"]={"sub":info["sub"],"iss":info["iss"],"email_verified":True}
            session["bootstrap_csrf"]=secrets.token_urlsafe(32)
            session["bootstrap_deadline"]=int(__import__("time").time())+300
            return redirect("/bootstrap")
        if current!=identity_key(info):
            session.clear()
            return Response("Account not authorized",403)
        establish_owner(info)
        return redirect("/")
    except Exception:
        session.clear()
        return Response("Google sign-in failed",401)
@app.route("/bootstrap",methods=["GET","POST"])
def bootstrap():
    info=session.get("pending_owner")
    if not verified(info) or session.get("bootstrap_deadline",0)<__import__("time").time():
        session.clear()
        return redirect("/login")
    try:
        if owner_subject() is not None:
            session.clear()
            return Response("Ownership already registered",403)
        if request.method=="GET":
            return render_template_string('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><title>HomePilot setup</title><main style="max-width:400px;margin:12vh auto;padding:24px;font:18px system-ui"><h1>Register owner</h1><p>Enter your private one-time setup token.</p><form method="post"><input type="hidden" name="csrf" value="{{session.bootstrap_csrf}}"><label>Setup token <input type="password" name="token" required autocomplete="off"></label><button>Register owner</button></form></main>')
        expected=session.get("bootstrap_csrf","")
        if not expected or not hmac.compare_digest(expected.encode(),request.form.get("csrf","").encode()):
            return Response("Invalid setup request",403)
        if not claim_owner(identity_key(info),request.form.get("token","")):
            session.clear()
            return Response("Owner registration denied; sign in again",403)
        establish_owner(info)
        return redirect("/")
    except Exception:
        session.clear()
        return Response("Owner storage unavailable",503)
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
