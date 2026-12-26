import asyncio
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import admin, auth, health, matches, stats, predictions, leaderboard, chat, matchlist, ai, admin_ops, push
from app.core.config import settings
from app.websockets import routes as ws_routes
from app.services import redis_service
from app.websockets.manager import manager, redis_listener
from app.workers.simulator_worker import run as run_simulator

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    stop, listener = threading.Event(), None
    if settings.single_instance:  # no Redis in the middle: events go straight to this server's fans
        loop = asyncio.get_running_loop()

        def broadcast(event: dict) -> None:
            try:
                loop.call_soon_threadsafe(manager.publish_local, event["match_id"], event)
            except RuntimeError:  # the server is shutting down
                pass

        redis_service.local_broadcast = broadcast
    else:
        listener = asyncio.create_task(redis_listener())
    if settings.run_simulator:  # one always-on service can serve the API and bowl the balls
        threading.Thread(target=run_simulator, args=(stop,), daemon=True, name="simulator").start()
    yield
    stop.set()
    redis_service.local_broadcast = None
    if listener:
        listener.cancel()


app = FastAPI(title="Krikbuzz Live API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list({settings.frontend_url, "http://localhost:5173"}),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    detail = exc.detail
    if not isinstance(detail, dict):
        detail = {"error": "request_failed", "message": str(detail)}
    return JSONResponse(detail, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    message = f"{first['loc'][-1]}: {first['msg']}"
    return JSONResponse({"error": "invalid_request", "message": message}, status_code=422)


for module in (auth, admin, health, matches, stats, predictions, leaderboard, chat, matchlist, ai, admin_ops, push, ws_routes):
    app.include_router(module.router)
