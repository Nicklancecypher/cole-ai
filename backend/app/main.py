from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.contacts.router import router as contacts_router
from app.priorities.router import router as priorities_router
from app.personality.router import router as personality_router
from app.whatsapp.router import router as whatsapp_router
from app.approvals.router import router as approvals_router
from app.activity.router import router as activity_router
from app.response_studio.router import router as response_studio_router
from app.core.config import settings
from app.core.security import verify_owner_token


app = FastAPI(
    title="COLE AI",
    description="Personal Intelligence and Communication System",
    version="0.1.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.parsed_allowed_hosts,
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.parsed_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "X-COLE-OWNER-TOKEN",
    ],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = (
        "strict-origin-when-cross-origin"
    )
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )

    if settings.is_production:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )

    return response


app.include_router(contacts_router)
app.include_router(priorities_router)
app.include_router(personality_router)
app.include_router(whatsapp_router)
app.include_router(approvals_router)
app.include_router(activity_router)
app.include_router(response_studio_router)


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "COLE AI",
        "version": "0.1.0",
    }


@app.get("/owner/verify")
async def verify_owner(
    _: None = Depends(verify_owner_token),
):
    return {
        "authenticated": True,
        "message": "Owner authentication successful.",
    }
