from fastapi import APIRouter
router = APIRouter()

@router.get("/")
async def root():
    return {"status": "ok", "service": "SecretIA API"}

@router.get("/health")
async def health():
    return {"status": "ok", "service": "SecretIA API"}