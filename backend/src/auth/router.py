from typing import Annotated

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse

from src.auth.config import auth_settings
from src.auth.dependencies import (
    CurrentSession,
    get_auth_service,
    require_csrf_for_unsafe_methods,
)
from src.auth.exceptions import GoogleAuthenticationFailed, LogoutError, UnableToLogout
from src.auth.oauth import oauth
from src.auth.schemas import CSRFTokenResponse
from src.auth.service import AuthService
from src.config import settings
from src.rate_limit import limiter

auth_router = APIRouter()


@auth_router.get("/google/login", status_code=status.HTTP_200_OK)
@limiter.limit("10/minute;50/hour")
async def google_login(request: Request):
    return await oauth.google.authorize_redirect(
        request,
        auth_settings.google_redirect_uri,
    )


@auth_router.get(
    "/google/callback",
    status_code=status.HTTP_303_SEE_OTHER,
)
@limiter.limit("10/minute;50/hour")
async def google_callback(
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as error:
        raise GoogleAuthenticationFailed() from error

    google_user = token["userinfo"]

    session_token = await service.login_with_google(google_user)

    response = RedirectResponse(url=settings.frontend_origin, status_code=303)

    response.set_cookie(
        key="wyc_session",
        value=session_token,
        max_age=auth_settings.session_ttl_seconds,
        path="/",
        secure=False,  # Set to True when I move to production
        httponly=True,
        samesite="lax",
    )

    return response


@auth_router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf_for_unsafe_methods)],
)
async def logout(
    login_session: CurrentSession,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    try:
        await service.logout(login_session)
    except LogoutError as exc:
        raise UnableToLogout() from exc

    response = Response(status_code=204)
    response.delete_cookie(key="wyc_session", path="/")
    return response


@auth_router.get(
    "/csrf-token",
    status_code=status.HTTP_200_OK,
    response_model=CSRFTokenResponse,
)
async def get_csrf(
    response: Response,
    login_session: CurrentSession,
) -> CSRFTokenResponse:
    response.headers["Cache-Control"] = "no-store"

    return CSRFTokenResponse(csrf_token=login_session.csrf_token)
