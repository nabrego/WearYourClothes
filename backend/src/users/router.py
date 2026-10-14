from fastapi import APIRouter

from src.auth.dependencies import CurrentUser
from src.users.schemas import UserResponse

users_router = APIRouter()

@users_router.get('/me', response_model=UserResponse)
async def get_me(
    current_user: CurrentUser
) -> UserResponse:
    return UserResponse.model_validate(current_user)
