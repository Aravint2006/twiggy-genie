from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .auth import router as auth_router
from .config import CORS_ORIGINS
from .routes import router as commerce_router
from .seed import seed_if_empty
from .service import CommerceError


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed_if_empty()
    yield


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_router)
app.include_router(commerce_router)


@app.exception_handler(CommerceError)
def commerce_error(_, exc: CommerceError):
    return JSONResponse({"error": exc.code, "message": exc.message}, status_code=exc.status)


@app.get("/health")
def health():
    return {"ok": True}
