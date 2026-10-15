import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class LoginSessionCreate(BaseModel):
    token_hash: str = Field(max_length=64)
    user_id: uuid.UUID
    expires_at: datetime
    csrf_token: str = Field(max_length=64)


class CSRFTokenResponse(BaseModel):
    csrf_token: str = Field(max_length=64)
