"""
FastAPI Application Entry Point for TAIKRY AI MARKET INTELLIGENCE PRO
"""
import os
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, FileResponse

from taikry.config import APP_NAME, APP_VERSION, CORS_ALLOWED_ORIGINS, PUBLIC_APP_URL
from taikry.database.session import init_db, SessionLocal
from taikry.api.routes import router as api_router
from taikry.api.saas_routes import saas_router
from taikry.api.market_routes import market_router
from taikry.api.schema_routes import schema_router
from app.payments.routes import payments_router
from taikry.v6.routes import router as v6_router
from taikry.monitoring.engine import market_monitor_247

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize database tables
    init_db()

    # Initialize SaaS default subscription plans and bootstrap admin if needed
    try:
        from taikry.saas.entitlement_service import init_default_plans
        from taikry.saas.admin_service import bootstrap_admin_if_needed
        db_startup = SessionLocal()
        try:
            init_default_plans(db_startup)
            bootstrap_admin_if_needed(db_startup)
        finally:
            db_startup.close()
    except Exception as err:
        import logging
        logging.getLogger("uvicorn.error").warning(f"SaaS bootstrap notice: {err}")

    # Start the monitoring thread in this process when enabled.
    auto_monitor = os.getenv("AUTO_START_MONITORING", "true").lower() in ("true", "1", "yes")
    if auto_monitor:
        market_monitor_247.start_background()

    # Cloud 24/7 Keep-Alive Heartbeat (prevents Render from idling into sleep mode)
    keep_alive_stop = threading.Event()
    def _keep_alive_worker():
        target_url = (PUBLIC_APP_URL or os.getenv("RENDER_EXTERNAL_URL", "")).strip().rstrip("/")
        if not target_url or not target_url.startswith("http"):
            return
        ping_url = f"{target_url}/ping"
        if keep_alive_stop.wait(300):
            return
        while not keep_alive_stop.is_set():
            try:
                import urllib.request
                req = urllib.request.Request(ping_url, headers={"User-Agent": "ZYROX-KeepAlive/2.0"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    pass
            except Exception:
                pass
            if keep_alive_stop.wait(600):
                break

    keep_alive_thread = threading.Thread(target=_keep_alive_worker, name="zyrox-keepalive", daemon=True)
    keep_alive_thread.start()

    yield
    # Shutdown
    keep_alive_stop.set()
    market_monitor_247.stop()

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Market analysis and paper-trading monitor for Gold, Forex, and Crypto. Availability depends on configured providers, market data, and host uptime.",
    lifespan=lifespan
)

cors_origins = [origin.strip().rstrip("/") for origin in CORS_ALLOWED_ORIGINS.split(",") if origin.strip()]
for public_origin in (PUBLIC_APP_URL, os.getenv("RENDER_EXTERNAL_URL", "")):
    public_origin = public_origin.strip().rstrip("/")
    if public_origin and public_origin not in cors_origins:
        cors_origins.append(public_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root landing page for ZYROX AI SaaS Platform
# Prefers modern compiled React Vite app in dist/ if present, falls back to static landing.html
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
dist_dir = os.path.join(PROJECT_ROOT, "dist")
dist_index = os.path.join(dist_dir, "index.html")
dist_assets = os.path.join(dist_dir, "assets")

if os.path.exists(dist_assets):
    app.mount("/assets", StaticFiles(directory=dist_assets), name="react_assets")

web_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web")
from taikry.saas.security import get_authenticated_user_from_request


@app.get("/", include_in_schema=False)
def root_page():
    if os.path.exists(dist_index):
        return FileResponse(dist_index)
    landing_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web", "landing.html")
    if os.path.exists(landing_file):
        return FileResponse(landing_file)
    return RedirectResponse(url="/dashboard/", status_code=307)


@app.get("/dashboard", include_in_schema=False)
@app.get("/dashboard/", include_in_schema=False)
@app.get("/dashboard/index.html", include_in_schema=False)
@app.get("/dashboard/profile", include_in_schema=False)
@app.get("/dashboard/profile/", include_in_schema=False)
@app.get("/profile", include_in_schema=False)
def dashboard_gate(request: Request):
    """
    Server-side authentication gate for the trading terminal dashboard.
    Redirects unauthenticated visitors to login modal/landing page.
    """
    return_path = request.url.path or "/dashboard/"
    if request.url.query:
        return_path = f"{return_path}?{request.url.query}"
    user = get_authenticated_user_from_request(request)
    if not user:
        return RedirectResponse(url=f"/?auth=signin&return_to={return_path}", status_code=303)
    index_file = os.path.join(web_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return RedirectResponse(url="/", status_code=303)


@app.get("/admin", include_in_schema=False)
def admin_page(request: Request):
    user = get_authenticated_user_from_request(request)
    if not user:
        return RedirectResponse(url="/?auth=signin&return_to=/admin", status_code=303)
    db = SessionLocal()
    try:
        from taikry.saas.security import has_role
        if not has_role(db, user.id, ["admin", "super_admin"]) and str(user.role or "").strip().lower() not in ("admin", "super_admin"):
            return RedirectResponse(url="/dashboard/", status_code=303)
    finally:
        db.close()
    admin_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web", "admin.html")
    if os.path.exists(admin_file):
        return FileResponse(admin_file)
    return RedirectResponse(url="/dashboard/", status_code=303)


@app.get("/super-admin", include_in_schema=False)
def super_admin_page(request: Request):
    user = get_authenticated_user_from_request(request)
    if not user:
        return RedirectResponse(url="/?auth=signin&return_to=/super-admin", status_code=303)
    db = SessionLocal()
    try:
        from taikry.saas.security import get_user_roles
        roles = get_user_roles(db, user.id)
        if "super_admin" not in roles and str(user.role or "").strip().lower() != "super_admin":
            return RedirectResponse(url="/dashboard/", status_code=303)
    finally:
        db.close()
    super_admin_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web", "super_admin.html")
    if os.path.exists(super_admin_file):
        return FileResponse(super_admin_file)
    return RedirectResponse(url="/dashboard/", status_code=303)


@app.get("/billing", include_in_schema=False)
def billing_page(request: Request):
    user = get_authenticated_user_from_request(request)
    if not user:
        from urllib.parse import quote
        return_path = request.url.path or "/billing"
        if request.url.query:
            return_path = f"{return_path}?{request.url.query}"
        return RedirectResponse(url=f"/?auth=signin&return_to={quote(return_path, safe='/')}", status_code=303)
    billing_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web", "billing.html")
    if os.path.exists(billing_file):
        return FileResponse(billing_file)
    return RedirectResponse(url="/dashboard/billing.html", status_code=303)


@app.get("/plans", include_in_schema=False)
def plans_redirect_page(request: Request):
    target = f"/billing?{request.url.query}" if request.url.query else "/billing"
    return RedirectResponse(url=target, status_code=307)


# Fast keep-alive ping for cloud free tier monitors (e.g. UptimeRobot, Cron-Job)
@app.get("/ping", tags=["System"])
def ping():
    return {"status": "pong", "app": APP_NAME, "version": APP_VERSION}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    favicon_path = os.path.join(web_dir, "assets", "brand", "favicon.svg")
    if os.path.exists(favicon_path):
        return FileResponse(favicon_path, media_type="image/svg+xml")
    from fastapi import Response
    return Response(status_code=204)


# Include API routes
app.include_router(api_router)
app.include_router(saas_router)
app.include_router(market_router)
app.include_router(schema_router)
app.include_router(payments_router)
app.include_router(v6_router)

# Mount optional commercial-trial kline-orderbook-chart assets before /dashboard
_orderbook_chart_dist = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(web_dir))),
    "node_modules",
    "kline-orderbook-chart",
    "dist",
)
if os.path.exists(_orderbook_chart_dist):
    import mimetypes as _mimetypes

    _mimetypes.add_type("application/wasm", ".wasm")
    _mimetypes.add_type("application/javascript", ".mjs")
    app.mount(
        "/dashboard/vendor/kline-orderbook-chart",
        StaticFiles(directory=_orderbook_chart_dist, html=False),
        name="kline_orderbook_vendor",
    )

# Mount web dashboard static assets (html=False enforces server-side gate on index)
if os.path.exists(web_dir):
    app.mount("/dashboard", StaticFiles(directory=web_dir, html=False), name="dashboard")

