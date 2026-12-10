from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.contacts.router import router as contacts_router
from app.priorities.router import router as priorities_router
from app.personality.router import router as personality_router
from app.whatsapp.router import router as whatsapp_router
from app.approvals.router import router as approvals_router
from app.activity.router import router as activity_router
from app.core.security import verify_owner_token


app = FastAPI(
    title="COLE AI",
    description="Personal Intelligence and Communication System",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "X-COLE-OWNER-TOKEN",
    ],
)

app.include_router(contacts_router)
app.include_router(priorities_router)
app.include_router(personality_router)
app.include_router(whatsapp_router)
app.include_router(approvals_router)
app.include_router(activity_router)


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
