from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import DEV_SECRET, get_settings
from app.routers import activities, auth, children, insights, plans, users


def create_app() -> FastAPI:
    s = get_settings()
    if s.environment == "production" and s.secret_key == DEV_SECRET:
        raise RuntimeError("BIRGE_SECRET_KEY must be set in production")
    app = FastAPI(title="BIRGE API", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        # Return field paths and messages only (never echo submitted values).
        errors = [
            {"field": ".".join(str(x) for x in e["loc"] if x != "body"), "message": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": "Validation failed", "errors": errors})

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
