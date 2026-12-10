from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import i18n
from app.config import ENVIRONMENTS, demo_config_errors, get_settings, production_config_errors
from app.routers import activities, auth, child, children, demo, family, family_hub, insights, intelligence, plans, reports, users


def create_app() -> FastAPI:
    s = get_settings()
    if s.environment not in ENVIRONMENTS:
        raise RuntimeError(f"BIRGE_ENVIRONMENT must be one of {', '.join(ENVIRONMENTS)} (got an unknown value)")
    prod = s.environment == "production"
    hosted = s.environment in ("production", "demo")  # hardened: no API docs, strict start-up checks
    if prod:
        problems = production_config_errors(s)
    elif s.environment == "demo":
        problems = demo_config_errors(s)
    else:
        problems = []
    if problems:
        raise RuntimeError(problems[0])
    app = FastAPI(
        title="BIRGE API",
        version="0.1.0",
        docs_url=None if hosted else "/api/docs",
        openapi_url=None if hosted else "/api/openapi.json",
        redoc_url=None,
    )
    origins = [o.strip() for o in s.cors_origins.split(",") if o.strip()]

    @app.middleware("http")
    async def harden(request: Request, call_next):
        # CSRF defence in depth for the cookie session: browsers always send Origin on cross-site
        # state-changing requests, so refuse any that is not one of our own origins. (Non-browser
        # clients send no Origin and are authenticated by cookie/bearer as usual.)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("origin")
            if origin is not None and origin not in origins:
                return JSONResponse(
                    status_code=403, content={"detail": i18n.translate("Origin not allowed", i18n.request_language(request))}
                )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"  # API responses contain case data
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        # Return field paths and localized messages only (never echo submitted values).
        lang = i18n.request_language(request)
        errors = [
            {"field": ".".join(str(x) for x in e["loc"] if x != "body"), "message": i18n.validation_message(e, lang)}
            for e in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": i18n.translate("Validation failed", lang), "errors": errors})

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        detail = exc.detail
        if isinstance(detail, str):
            detail = i18n.translate(detail, i18n.request_language(request))
        return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=getattr(exc, "headers", None))

    @app.exception_handler(OverflowError)
    @app.exception_handler(DataError)
    async def out_of_range(request: Request, exc: Exception):
        # e.g. an identifier larger than the database integer range in a path or query parameter
        return JSONResponse(
            status_code=422, content={"detail": i18n.translate("Value out of range", i18n.request_language(request))}
        )

    @app.exception_handler(IntegrityError)
    async def conflict(request: Request, exc: IntegrityError):
        # A database constraint caught what the application checks could not (e.g. a concurrent request).
        return JSONResponse(
            status_code=409,
            content={"detail": i18n.translate("The change conflicts with existing data", i18n.request_language(request))},
        )

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    @app.get("/api/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    for r in (auth, users, children, plans, activities, insights, child, family, demo, intelligence, reports, family_hub):
        app.include_router(r.router, prefix="/api")
    return app


app = create_app()
