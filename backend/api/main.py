
"""CodeGuard AI web API.  Run from the backend folder:

    uvicorn api.main:app --reload

It also serves the ../frontend folder, so http://127.0.0.1:8000 is the whole app.
"""

import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .db import BACKEND_DIR, init_db

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from .routes_analysis import router as analysis_router
from .routes_auth import router as auth_router
from .routes_chat import router as chat_router

FRONTEND_DIR = os.path.join(os.path.dirname(BACKEND_DIR), "frontend")


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="CodeGuard AI", lifespan=lifespan)

# Only needed if the frontend is opened from another address (e.g. Live Server).
origins = [o.strip() for o in os.environ.get("CODEGUARD_CORS", "*").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"],
                   allow_headers=["*"])

app.include_router(auth_router)
app.include_router(analysis_router)
app.include_router(chat_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
