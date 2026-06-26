"""SecretIA — Auth Routes"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from models.database import get_db
from services.auth_service import authenticate_user, create_token

router = APIRouter()

class LoginRequest(BaseModel):
    email: str
    password: str

@router.post("/login")
async def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = authenticate_user(body.email, body.password, db)
    if not user:
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect")
    token = create_token(user.id, user.cabinet_id, user.role)
    return {
        "access_token": token,
        "token_type":   "bearer",
        "cabinet_id":   user.cabinet_id,
        "role":         user.role,
    }
