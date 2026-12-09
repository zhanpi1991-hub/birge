from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError

from app.config import DEV_SECRET, get_settings
from app.routers import activities, auth, children, insights, plans, users


def create_app() -> FastAPI:
    s = get_settings()
    prod = s.environment == "production"
    if prod:
        if s.secret_key == DEV_SECRET or len(s.secret_key) < 32:
            raise RuntimeError("BIRGE_SECRET_KEY must be set to a random value of at least 32 characters in production")
        if not s.cookie_secure:
            raise RuntimeError("BIRGE_COOKIE_SECURE must be true in production (serve the app over HTTPS)")
    app = FastAPI(
        title="BIRGE API",
        version="0.1.0",
        docs_url=None if prod else "/api/docs",
        openapi_url=None if prod else "/api/openapi.json",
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
                return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})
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
    async def validation_handler(_: Request, exc: RequestValidationError):
        # Return field paths and messages only (never echo submitted values).
        errors = [
            {"field": ".".join(str(x) for x in e["loc"] if x != "body"), "message": e["msg"].removeprefix("Value error, ")}
            for e in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": "Validation failed", "errors": errors})

    @app.exception_handler(OverflowError)
    @app.exception_handler(DataError)
    async def out_of_range(_: Request, exc: Exception):
        # e.g. an identifier larger than the database integer range in a path or query parameter
        return JSONResponse(status_code=422, content={"detail": "Value out of range"})

    @app.exception_handler(IntegrityError)
    async def conflict(_: Request, exc: IntegrityError):
        # A database constraint caught what the application checks could not (e.g. a concurrent request).
        return JSONResponse(status_code=409, content={"detail": "The change conflicts with existing data"})

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    @app.get("/api/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    for r in (auth, users, children, plans, activities, insights):
        app.include_router(r.router, prefix="/api")
    return app


app = create_app()
