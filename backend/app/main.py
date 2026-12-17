import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, errors, storage
from .providers import registry
from .routers import api

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("fitmirror")


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.clean_all()  # Req 11.5: remove leftovers from previous runs
    log.info("providers: %s", registry.MODES)
    yield


app = FastAPI(title="FitMirror API", version=api.VERSION, lifespan=lifespan)
errors.register(app)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(api.router)
