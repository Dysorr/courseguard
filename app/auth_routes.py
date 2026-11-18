from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.models import AuthSession, User
from app.passwords import DUMMY_HASH, hash_password, needs_rehash, verify_password
from app.schemas import LoginRequest, LogoutResponse, UserResponse
from app.security import require_identity
from app.audit import add_event

router = APIRouter()


async def payload(request):
    """Parse only supported bodies; never echo submitted passwords in errors."""
    content_type = request.headers.get("content-type", "").split(";")[0]
    try:
        if content_type == "application/json":
            data = await request.json()
            if not isinstance(data, dict):
                raise ValueError
            return data, False
        if content_type == "application/x-www-form-urlencoded":
            form = await request.form()
            if len(form.multi_items()) != len(form):
                raise ValueError
            return dict(form), True
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Invalid request body.") from None
    raise HTTPException(422, "Invalid request body.")


@router.get("/auth/csrf")
def csrf(request: Request):
    response = JSONResponse({})
    token = request.app.state.security.challenge(request, response)
    response.body = JSONResponse({"csrf_token": token}).body
    response.headers["content-length"] = str(len(response.body))
    return response


@router.get("/login", response_class=HTMLResponse, include_in_schema=False)
def login_page(request: Request):
    if request.state.identity:
        try:
            request.app.state.security.csrf_token(request)
        except HTTPException:
            pass  # Allow reauthentication when the session CSRF cookie is lost.
        else:
            return RedirectResponse("/portal", status_code=303)
    response = request.app.state.templates.TemplateResponse(
        request=request, name="login.html", context={"csrf_token": ""},
    )
    token = request.app.state.security.challenge(request, response, login=True)
    # Render a second time with the generated challenge, preserving Set-Cookie.
    rendered = request.app.state.templates.TemplateResponse(
        request=request, name="login.html", context={"csrf_token": token},
    )
    rendered.raw_headers.extend(
        (key, value) for key, value in response.raw_headers if key == b"set-cookie"
    )
    return rendered


def login_user(request, credentials, challenge):
    security = request.app.state.security
    client_ip = request.client.host if request.client else "unknown"
    security.limiter.check(client_ip, credentials.username)
    with Session(request.app.state.engine) as db:
        user = db.scalar(select(User).where(User.username == credentials.username))
        request.state.audit_actor_id = user.id if user else None
        valid = verify_password(user.password_hash if user else DUMMY_HASH, credentials.password)
        if not valid or not user:
            raise HTTPException(401, "Invalid username or password.")
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(credentials.password)
            db.commit()
        response_user = UserResponse.model_validate(user)
    token, csrf_token = security.new_session(
        response_user.id, request.state.identity, challenge, request.state.request_id,
    )
    return response_user, token, csrf_token


@router.post("/auth/login", response_model=UserResponse, openapi_extra={
    "requestBody": {"required": True, "content": {"application/json": {
        "schema": LoginRequest.model_json_schema(),
    }}},
    "parameters": [{"in": "header", "name": "X-CSRF-Token", "required": True,
                    "schema": {"type": "string"},
                    "description": "Pre-authentication proof from /auth/csrf; preserve its cookie."}],
})
async def login(request: Request):
    data, is_form = await payload(request)
    challenge = request.headers.get("x-csrf-token") or data.pop("csrf_token", None)
    request.app.state.security.check_csrf(request, challenge, login=True)
    try:
        credentials = LoginRequest.model_validate(data)
    except ValidationError:
        raise HTTPException(422, "Invalid request body.") from None
    try:
        user, token, csrf_token = await run_in_threadpool(login_user, request, credentials, challenge)
    except HTTPException as error:
        if is_form and error.status_code in {401, 429}:
            return request.app.state.templates.TemplateResponse(
                request=request, name="login.html",
                context={"csrf_token": challenge, "error": error.detail},
                status_code=error.status_code, headers=error.headers,
            )
        raise
    response = RedirectResponse("/portal", status_code=303) if is_form else JSONResponse(user.model_dump())
    security = request.app.state.security
    security.set_cookie(response, "session", token, security.settings.session_seconds)
    security.set_cookie(response, "csrf", csrf_token, security.settings.session_seconds)
    security.clear_cookie(response, "preauth")
    return response


@router.post("/auth/logout", response_model=LogoutResponse)
async def logout(request: Request):
    identity = require_identity(request)
    # CSRF has already been checked by the common unsafe-request middleware.
    with Session(request.app.state.engine) as db, db.begin():
        row = db.get(AuthSession, identity.token_hash)
        if row:
            row.revoked_at = int(request.app.state.security.clock())
        add_event(db, actor_id=identity.id, action="logout.success",
                  resource_type="session", resource_id=None,
                  outcome="success", request_id=request.state.request_id)
    response = (
        RedirectResponse("/login", status_code=303)
        if request.headers.get("content-type", "").startswith("application/x-www-form-urlencoded")
        else JSONResponse(LogoutResponse().model_dump())
    )
    for suffix in ("session", "csrf", "preauth"):
        request.app.state.security.clear_cookie(response, suffix)
    return response
