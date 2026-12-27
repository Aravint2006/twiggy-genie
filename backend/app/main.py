from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .agent import router as genie_router
from .auth import router as auth_router
from .config import CORS_ORIGINS
from .mcp_server import McpAuth, mcp
from .routes import router as commerce_router
from .seed import seed_if_empty
from .service import CommerceError


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed_if_empty()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
app.add_middleware(McpAuth)  # added first, so CORS stays outermost
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_router)
app.include_router(commerce_router)
app.include_router(genie_router)


@app.exception_handler(CommerceError)
def commerce_error(_, exc: CommerceError):
    return JSONResponse({"error": exc.code, "message": exc.message}, status_code=exc.status)


@app.get("/health")
def health():
    return {"ok": True}


# Mounted last: serves exactly /mcp and leaves the routes above alone.
app.mount("/", mcp.streamable_http_app())
