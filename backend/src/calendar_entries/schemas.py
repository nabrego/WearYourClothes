from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CalendarEntriesCreate(BaseModel):
    outfit_id: int = Field(gt=0)
    calendar_date: date


class CalendarEntriesUpdate(BaseModel):
    outfit_id: int | None = Field(default=None, gt=0)
    calendar_date: date | None = None

    @field_validator("outfit_id", "calendar_date")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class CalendarEntriesResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    outfit_id: int = Field(gt=0)
    calendar_date = date
