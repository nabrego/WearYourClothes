import time

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.routing import APIRouter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.sessions import SessionMiddleware

from src.auth.config import auth_settings
from src.auth.dependencies import get_current_user, require_csrf_for_unsafe_methods
from src.auth.router import auth_router, sign_in_error_redirect
from src.calendar_entries.router import calendar_entries_router
from src.clothing_items.router import clothing_items_router
from src.config import settings
from src.images.router import images_router
from src.outfits.router import outfits_router
from src.rate_limit import limiter
from src.trips.router import trips_router
from src.users.router import users_router

app = FastAPI(
    title="WearYourClothes API",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time = time.perf_counter() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=auth_settings.oauth_session_secret.get_secret_value(),
    https_only=auth_settings.cookie_secure,
    same_site="lax",
)


def rate_limit_exceeded(request: Request, exc: RateLimitExceeded) -> Response:
    if request.url.path.startswith("/auth/google/"):
        return sign_in_error_redirect("rate_limited")
    return _rate_limit_exceeded_handler(request, exc)


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded)  # pyright: ignore[reportArgumentType]
app.add_middleware(SlowAPIMiddleware)

@app.get("/health", include_in_schema=False)
async def health() -> dict[str, str]:
    return {"status": "ok"}

protected_API = APIRouter(
    prefix="/api/v1",
    dependencies=[
        Depends(get_current_user),
        Depends(require_csrf_for_unsafe_methods),
    ],
)

protected_API.include_router(
    users_router,
    prefix="/users",
    tags=["users"],
)
protected_API.include_router(
    clothing_items_router,
    prefix="/clothing-items",
    tags=["clothing-items"],
)
protected_API.include_router(
    images_router,
    prefix="/images",
    tags=["images"],
)
protected_API.include_router(
    outfits_router,
    prefix="/outfits",
    tags=["outfits"],
)
protected_API.include_router(
    calendar_entries_router,
    prefix="/calendar-entries",
    tags=["calendar-entries"],
)

protected_API.include_router(
    trips_router,
    prefix="/trips",
    tags=["trips"],
)

app.include_router(protected_API)
app.include_router(auth_router, prefix="/auth")
