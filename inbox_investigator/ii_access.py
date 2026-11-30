"""
ii_access.py — connects the Inbox Investigator Flask app to the
Inbox Investigators storefront (GitHub Pages).

What it does
------------
* Only people sent here by the storefront with a valid access pass
  (active subscription or unexpired one-time demo) can use the app.
* Remembers their access end date in the Flask session.
* Checks the end date on EVERY request, re-checks with the store
  every hour (every minute in test mode), and also reloads open pages
  the moment it passes, so access is cut off right on time.
* When access runs out, sends the user back to the storefront's
  launch page. If their subscription renewed, they get a fresh pass
  and come straight back; if not, they land on their account page.

How to use (already wired into inbox_investigator/app.py)
---------------------------------------------------------
    from .ii_access import protect
    ...
    protect(app)

The lock only switches on when II_STORE_URL is set, so run.bat on
your own PC and the tests keep working exactly as before.

Environment variables to set on your host (e.g. Render):
    II_STORE_URL       https://YOUR-USERNAME.github.io/inbox-investigators/
    II_HANDOFF_SECRET  same value as appHandoffSecret in the store's js/config.js
    FLASK_SECRET_KEY   any long random text (keeps sign-ins working)
"""
import base64
import hashlib
import hmac
import json
import os
import time

from urllib.parse import quote

from flask import redirect, request, session

PASS_MAX_AGE_SECONDS = 10 * 60          # a pass must be used within 10 minutes
ALWAYS_OPEN = ("/ii-access", "/static/", "/favicon.ico", "/healthz")


def _b64url_decode(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _verify(pass_text, secret):
    """Return the pass contents if the signature is valid, otherwise None."""
    try:
        body, sig = pass_text.split(".", 1)
        expected = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64url_decode(sig)):
            return None
        return json.loads(_b64url_decode(body))
    except Exception:
        return None


def _page(title, message, store_url, button="Back to Inbox Investigators"):
    return (f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title></head><body style="font-family:system-ui,sans-serif;background:#f7f4ec;color:#0f1b2d;display:grid;place-items:center;min-height:100vh;margin:0;text-align:center;padding:1rem">
<div><div style="font-size:3rem">🔍</div><h2>{title}</h2><p>{message}</p>
<a href="{store_url}account.html" style="display:inline-block;background:#f2a516;color:#0f1b2d;padding:.7rem 1.2rem;border-radius:10px;font-weight:700;text-decoration:none">{button}</a></div></body></html>""")


def protect(app):
    store_url = os.environ.get("II_STORE_URL", "").strip()
    secret = os.environ.get("II_HANDOFF_SECRET", "").strip()
    if not store_url:
        # Not hosted (e.g. run.bat on your own PC or the tests): no store, no lock.
        return app
    if not store_url.endswith("/"):
        store_url += "/"
    # Online, sessions must be signed with a real secret so access can't be faked.
    app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(32)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config.setdefault("SESSION_COOKIE_SECURE", store_url.startswith("https"))

    @app.route("/ii-access")
    def ii_access():
        if not secret:
            return _page("Setup needed", "II_HANDOFF_SECRET is not set on the server.", store_url), 500
        data = _verify(request.args.get("pass", ""), secret)
        now_ms = time.time() * 1000
        if not data:
            return _page("Access pass not valid", "Please open Inbox Investigator from your account on our store.", store_url), 403
        if now_ms - data.get("i", 0) > PASS_MAX_AGE_SECONDS * 1000:
            return redirect(store_url + "launch.html")            # stale link: get a fresh pass
        if now_ms >= data.get("u", 0):
            return _page("Your access has ended", "Choose a plan to keep using Inbox Investigator.", store_url, "Choose a plan"), 403
        session.clear()
        session["ii_email"] = data.get("e")
        session["ii_name"] = data.get("n")
        session["ii_kind"] = data.get("k")
        session["ii_until"] = data.get("u")
        session["ii_recheck"] = now_ms + int(data.get("r", 3600)) * 1000
        nxt = request.args.get("next", "/")
        if not nxt.startswith("/") or nxt.startswith("//") or "\\" in nxt:
            nxt = "/"                                              # only paths on this app
        return redirect(nxt)

    @app.route("/ii-logout")
    def ii_logout():
        session.clear()
        return redirect(store_url or "/")

    @app.route("/healthz")
    def healthz():
        return "ok"

    @app.before_request
    def require_access():
        if request.path.startswith(ALWAYS_OPEN):
            return None
        until = session.get("ii_until")
        now_ms = time.time() * 1000
        wants_json = request.is_json or "application/json" in request.headers.get("Accept", "")
        if until and now_ms < until:
            # Every so often, quietly ask the store again (catches sign-outs,
            # cancellations and Test-mode fast-forwards). Only on normal page
            # visits, so a form the user is submitting is never lost.
            if (request.method == "GET" and not wants_json
                    and now_ms >= session.get("ii_recheck", 0)):
                return redirect(store_url + "launch.html?next=" + quote(request.full_path.rstrip("?"), safe="/?=&"))
            return None
        session.clear()
        # API / fetch calls get a clear error instead of an HTML redirect
        if wants_json:
            return {"error": "access_ended", "store": store_url + "launch.html"}, 401
        return redirect(store_url + "launch.html")

    @app.after_request
    def add_status_badge(response):
        """Adds a small 'access ends …' badge to every HTML page and
        reloads the page when the access end time arrives."""
        until = session.get("ii_until")
        if (until and response.status_code == 200
                and response.mimetype == "text/html" and not response.direct_passthrough):
            label = "Free demo" if session.get("ii_kind") == "demo" else "Subscribed"
            badge = f"""
<div id="ii-badge" style="position:fixed;right:12px;bottom:12px;z-index:99999;background:#0f1b2d;color:#fff;font:600 13px system-ui,sans-serif;padding:8px 12px;border-radius:999px;border:2px solid #f2a516;box-shadow:0 6px 18px rgba(0,0,0,.25)">
🔍 {label} · until <span id="ii-until"></span> · <a href="{store_url}account.html" style="color:#f2a516">My account</a></div>
<script>(function(){{var u={int(until)};document.getElementById('ii-until').textContent=new Date(u).toLocaleString();
var left=u-Date.now();setTimeout(function(){{location.reload();}},Math.max(0,Math.min(left+1000,2147483000)));}})();</script>"""
            html = response.get_data(as_text=True)
            if "</body>" in html:
                response.set_data(html.replace("</body>", badge + "</body>", 1))
        return response

    return app
