
from fastapi import Depends, FastAPI

from app.contacts.router import router as contacts_router
from app.core.security import verify_owner_token


app = FastAPI(
    title="COLE AI",
    description="Personal Communication Intelligence System",
    version="0.1.0",
)

app.include_router(contacts_router)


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
