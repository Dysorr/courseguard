from contextlib import asynccontextmanager

import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.database import ROOT, Base, build_engine
from app.config import Settings
from app.schemas import HealthResponse
from app.security import Security
from app import api_routes, auth_routes, web_routes
from app.audit import audit_response
from app.documentation import render_document

DOCUMENTS = {
    "authorization-matrix": ("Authorization matrix", "authorization-matrix.md"),
    "findings": ("Security findings", "findings.md"),
    "case-study": ("Case study", "case-study.md"),
    "authentication": ("Authentication & sessions", "authentication.md"),
    "auditing": ("Security audit events", "auditing.md"),
    "api": ("API reference", "api.md"),
    "validation": ("Validation results", "validation.md"),
    "demo-script": ("Demonstration script", "demo-script.md"),
    "portfolio-materials": ("Portfolio materials", "portfolio-materials.md"),
    "intentional-lab-guide": ("Authorization regression guide", "intentional-lab-guide.md"),
    "authorization-test-results": ("Authorization tests", "authorization-test-results.md"),
}
EVIDENCE_FILES = {
    f"{exercise}-fixed.txt"
    for exercise in ("ownership", "grading-role", "protected-grade")
}


def create_app(engine=None, settings=None, clock=time.time):
    owned_engine = engine is None
    engine = engine or build_engine()

    @asynccontextmanager
    async def lifespan(_):
        yield
        if owned_engine:
            engine.dispose()

    application = FastAPI(
        title="CourseGuard", version="0.3.0", lifespan=lifespan,
        docs_url=None, redoc_url=None,
        description="Session authentication and server-enforced course/submission authorization.",
    )
    application.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")
    templates = Jinja2Templates(directory=ROOT / "app/templates")
    application.state.engine = engine
    application.state.templates = templates
    application.state.security = Security(engine, settings or Settings.from_env(), clock)
    for router in (auth_routes.router, api_routes.router, web_routes.router):
        application.include_router(router)

    def ready():
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return set(Base.metadata.tables).issubset(inspect(engine).get_table_names())
        except SQLAlchemyError:
            return False

    @application.middleware("http")
    async def security_headers(request, call_next):
        security = application.state.security
        request.state.request_id = uuid.uuid4().hex
        request.state.identity = None
        path = request.url.path
        try:
            if path.startswith(("/api", "/portal", "/auth")) or path in {"/", "/login"}:
                security.transport_allowed(request)
                request.state.identity = security.identity(request)
            protected = path == "/api" or path.startswith(("/api/", "/portal/")) or path == "/auth/logout"
            if protected and request.state.identity is None:
                raise HTTPException(401, "Authentication required.")
            if protected and request.method not in {"GET", "HEAD", "OPTIONS"}:
                page_user = request.headers.get("x-courseguard-user")
                if page_user is not None and page_user != str(request.state.identity.id):
                    raise HTTPException(403, "Signed-in account changed. Reload before submitting.")
                token = request.headers.get("x-csrf-token")
                if not token and request.headers.get("content-type", "").startswith(
                    "application/x-www-form-urlencoded"
                ):
                    # Cache body for downstream parsing after middleware.
                    await request.body()
                    token = (await request.form()).get("csrf_token")
                security.check_csrf(request, token)
            response = await call_next(request)
        except HTTPException as error:
            response = JSONResponse({"detail": error.detail}, status_code=error.status_code,
                                    headers=error.headers)
        try:
            await audit_response(request, response)
        except SQLAlchemyError:
            # Never silently drop a required security event. Successful data
            # mutations log atomically inside their own transaction.
            response = JSONResponse({"detail": "Security audit storage unavailable."}, status_code=503)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'self'; form-action 'self'; base-uri 'none'"
        response.headers["Cache-Control"] = "no-store"
        if security.settings.secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @application.exception_handler(RequestValidationError)
    async def invalid_body(request, error):
        # Do not echo passwords, CSRF tokens, or submission text in validation errors.
        return JSONResponse({"detail": [
            {"loc": item["loc"], "type": item["type"], "msg": item["msg"]}
            for item in error.errors()
        ]}, status_code=422)

    @application.exception_handler(HTTPException)
    async def forbidden(request, error):
        if request.url.path.startswith("/portal") and error.status_code != 401:
            return templates.TemplateResponse(request=request, name="error.html",
                                             context={"status": error.status_code, "message": error.detail},
                                             status_code=error.status_code)
        return JSONResponse({"detail": error.detail}, status_code=error.status_code, headers=error.headers)

    @application.get("/healthz", response_model=HealthResponse)
    def health():
        is_ready = ready()
        body = HealthResponse(status="ok" if is_ready else "unavailable",
                              database="ready" if is_ready else "not_initialized")
        return JSONResponse(body.model_dump(), status_code=200 if is_ready else 503)

    @application.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home(request: Request):
        is_ready = ready()
        return templates.TemplateResponse(request=request, name="index.html", context={
            "ready": is_ready, "documents": DOCUMENTS,
        })

    @application.get("/documentation/{slug}", response_class=HTMLResponse, include_in_schema=False)
    def documentation(request: Request, slug: str):
        from fastapi import HTTPException

        if slug not in DOCUMENTS:
            raise HTTPException(404, "Document not found")
        title, filename = DOCUMENTS[slug]
        routes = {name: f"/documentation/{key}" for key, (_, name) in DOCUMENTS.items()}
        routes.update({f"evidence/intentional-labs/{name}": f"/evidence/{name}"
                       for name in EVIDENCE_FILES})
        return templates.TemplateResponse(request=request, name="document.html", context={
            "title": title, "content": render_document((ROOT / "docs" / filename).read_text(encoding="utf-8"), routes),
        })

    @application.get("/evidence/{filename}", include_in_schema=False)
    def evidence(filename: str):
        if filename not in EVIDENCE_FILES:
            raise HTTPException(404, "Document not found")
        return FileResponse(ROOT / "docs/evidence/intentional-labs" / filename,
                            media_type="text/plain")

    return application


app = create_app()
