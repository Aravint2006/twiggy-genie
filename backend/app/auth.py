from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import get_db
from .models import Restaurant, User
from .security import current_user, hash_password, issue_token, verify_password

router = APIRouter(prefix="/api")

CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
# Map common spellings to dataset labels, so an allergy is never silently missed.
ALLERGEN_ALIASES = {
    "peanuts": ["peanut"], "groundnut": ["peanut"], "groundnuts": ["peanut"],
    "tree_nuts": ["tree_nut"], "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"],
    "milk": ["dairy"], "eggs": ["egg"], "wheat": ["gluten"], "soya": ["soy"],
}


class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = []
    city: str
    budget: int = Field(500, gt=0)
    address: str = ""
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def known_city(cls, value: str) -> str:
        for city in CITIES:
            if city.lower() == value.strip().lower():
                return city
        raise ValueError(f"city must be one of {', '.join(CITIES)}")

    @field_validator("allergens")
    @classmethod
    def normalise(cls, values: list[str]) -> list[str]:
        out = set()
        for value in values:
            key = "_".join(value.lower().replace("-", " ").split())
            if key:
                out.update(ALLERGEN_ALIASES.get(key, [key]))
        return sorted(out)


class Signup(Profile):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


class Login(BaseModel):
    email: str
    password: str = Field(max_length=128)


def profile_values(db: Session, profile: Profile) -> dict:
    values = profile.model_dump(include=set(Profile.model_fields))
    if values["lat"] is None or values["lng"] is None:
        # No address given: use the centre of the city's restaurants for ETA.
        values["lat"], values["lng"] = db.execute(
            select(func.avg(Restaurant.lat), func.avg(Restaurant.lng))
            .where(Restaurant.city == profile.city)).one()
    return values


def create_user(db: Session, profile: Profile, **credentials) -> str:
    user = User(**profile_values(db, profile), **credentials)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return issue_token(db, user.id)


@router.post("/eval/token")
def eval_token(profile: Profile, db: Session = Depends(get_db)):
    return {"token": create_user(db, profile)}


@router.post("/auth/signup", status_code=201)
def signup(body: Signup, db: Session = Depends(get_db)):
    return {"token": create_user(db, body, email=body.email.lower(),
                                 password_hash=hash_password(body.password))}


@router.post("/auth/login")
def login(body: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": issue_token(db, user.id)}


def public_profile(user: User) -> dict:
    return {field: getattr(user, field) for field in Profile.model_fields}


@router.get("/me")
def get_me(user: User = Depends(current_user)):
    return public_profile(user)


@router.put("/me")
def update_me(body: Profile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user = db.merge(user)
    for key, value in profile_values(db, body).items():
        setattr(user, key, value)
    db.commit()
    return public_profile(user)
