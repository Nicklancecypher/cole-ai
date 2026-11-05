from fastapi import FastAPI

app = FastAPI(
    title="COLE AI",
    description="Personal Communication Intelligence System",
    version="0.1.0",
)


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "COLE AI",
        "version": "0.1.0",
    }
