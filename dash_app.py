import logging
import os
import threading
import webbrowser
from dash import Dash, Input, Output, dcc, html
import dash_auth
from werkzeug.security import generate_password_hash

from port_config import settings
from dnb_tracker import (
    build_tracker_layout,
    df as tracker_df,
    register_tracker_callbacks,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# 1. VALIDATE SECRETS & CREDENTIALS
# -----------------------------------------------------------------------------
secret_key = (settings.dash_secret_key or "").strip()
dash_user = (settings.dash_user or "").strip()
dash_password = settings.dash_password or ""

if not secret_key or len(secret_key) < 32:
    raise RuntimeError(
        "dash_secret_key must be set and at least 32 characters long."
    )
if not dash_user or not dash_password:
    raise RuntimeError("dash_user and dash_password must be set.")

# Support either a pre-hashed Werkzeug password (scrypt:/pbkdf2:) or plain env value
stored_password_hash = (
    dash_password
    if dash_password.startswith(("scrypt:", "pbkdf2:"))
    else generate_password_hash(dash_password)
)

# Ensure url_base_pathname starts and ends with "/"
base_path = (settings.url_base_pathname or "/").strip()
if not base_path.startswith("/"):
    base_path = f"/{base_path}"
if not base_path.endswith("/"):
    base_path = f"{base_path}/"

# -----------------------------------------------------------------------------
# 2. APP & SECURITY CONFIGURATION
# -----------------------------------------------------------------------------
app = Dash(
    __name__,
    url_base_pathname=base_path,
    suppress_callback_exceptions=True,
)
server = app.server
server.secret_key = secret_key

server.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=not settings.debug,
    PERMANENT_SESSION_LIFETIME=3600,
)

# dash-auth >= 2.0 expects Werkzeug password hashes in the users dict
from werkzeug.security import check_password_hash

def verify_credentials(username: str, password: str) -> bool:
    if username != dash_user:
        return False
    return check_password_hash(stored_password_hash, password)

dash_auth.BasicAuth(app, auth_func=verify_credentials)



@server.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if not settings.debug:
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response


# -----------------------------------------------------------------------------
# 3. LAYOUT & CALLBACKS
# -----------------------------------------------------------------------------
register_tracker_callbacks(app, tracker_df)

app.layout = html.Div(
    style={"fontFamily": "sans-serif"},
    children=[
        dcc.Location(id="url", refresh=False),
        html.Div(
            style={
                "display": "flex",
                "gap": "12px",
                "padding": "12px 24px 0",
            },
            children=[
                dcc.Link("Page 1: Milestone Tracker", href=base_path),
            ],
        ),
        html.Div(id="page-content"),
    ],
)


@app.callback(Output("page-content", "children"), Input("url", "pathname"))
def render_page(pathname: str):
    root = base_path.rstrip("/") or "/"
    normalized = (pathname or base_path).rstrip("/") or "/"

    if normalized in (root, f"{root}/page-1"):
        return build_tracker_layout(tracker_df)

    logger.warning("Requested unknown dashboard path: %s", pathname)
    return html.Div("Page not found.", style={"padding": "24px"})


# if __name__ == "__main__":
#     if settings.debug:
#         logger.warning("Running Dash with debug=True; disable in production.")
#     app.run(
#         host=settings.host,
#         port=settings.port,
#         debug=settings.debug,
#     )


import logging
import os
import threading
import webbrowser
from dash import Dash, Input, Output, dcc, html
import dash_auth
from werkzeug.security import generate_password_hash

from port_config import settings
from dnb_tracker import (
    build_tracker_layout,
    df as tracker_df,
    register_tracker_callbacks,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# 1. VALIDATE SECRETS & CREDENTIALS
# -----------------------------------------------------------------------------
secret_key = (settings.dash_secret_key or "").strip()
dash_user = (settings.dash_user or "").strip()
dash_password = settings.dash_password or ""

if not secret_key or len(secret_key) < 32:
    raise RuntimeError(
        "dash_secret_key must be set and at least 32 characters long."
    )
if not dash_user or not dash_password:
    raise RuntimeError("dash_user and dash_password must be set.")

# Support either a pre-hashed Werkzeug password (scrypt:/pbkdf2:) or plain env value
stored_password_hash = (
    dash_password
    if dash_password.startswith(("scrypt:", "pbkdf2:"))
    else generate_password_hash(dash_password)
)

# Ensure url_base_pathname starts and ends with "/"
base_path = (settings.url_base_pathname or "/").strip()
if not base_path.startswith("/"):
    base_path = f"/{base_path}"
if not base_path.endswith("/"):
    base_path = f"{base_path}/"

# -----------------------------------------------------------------------------
# 2. APP & SECURITY CONFIGURATION
# -----------------------------------------------------------------------------
app = Dash(
    __name__,
    url_base_pathname=base_path,
    suppress_callback_exceptions=True,
)
server = app.server
server.secret_key = secret_key

server.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=not settings.debug,
    PERMANENT_SESSION_LIFETIME=3600,
)

# dash-auth >= 2.0 expects Werkzeug password hashes in the users dict
from werkzeug.security import check_password_hash

def verify_credentials(username: str, password: str) -> bool:
    if username != dash_user:
        return False
    return check_password_hash(stored_password_hash, password)

dash_auth.BasicAuth(app, auth_func=verify_credentials)



@server.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if not settings.debug:
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response


# -----------------------------------------------------------------------------
# 3. LAYOUT & CALLBACKS
# -----------------------------------------------------------------------------
register_tracker_callbacks(app, tracker_df)

app.layout = html.Div(
    style={"fontFamily": "sans-serif"},
    children=[
        dcc.Location(id="url", refresh=False),
        html.Div(
            style={
                "display": "none",
                "gap": "12px",
                "padding": "12px 24px 0",
            },
            children=[
                dcc.Link("Page 1: Milestone Tracker", href=base_path),
            ],
        ),
        html.Div(id="page-content"),
    ],
)


@app.callback(Output("page-content", "children"), Input("url", "pathname"))
def render_page(pathname: str):
    root = base_path.rstrip("/") or "/"
    normalized = (pathname or base_path).rstrip("/") or "/"

    if normalized in (root, f"{root}/page-1"):
        return build_tracker_layout(tracker_df)

    logger.warning("Requested unknown dashboard path: %s", pathname)
    return html.Div("Page not found.", style={"padding": "24px"})


if __name__ == "__main__":
    if settings.debug:
        logger.warning("Running Dash with debug=True; disable in production.")

    if not settings.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        browser_host = "127.0.0.1" if settings.host in ("0.0.0.0", "::") else settings.host
        url = f"http://{browser_host}:{settings.port}{base_path}"
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    app.run(
        host=settings.host,
        port=settings.port,
        debug=settings.debug,
    )