from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.ai.utils.schemas import PackingRecommendation
from src.trips.constants import (
    MAX_EVENT_NOTES_LENGTH,
    MAX_TRIP_BAGS,
    MAX_TRIP_DAYS,
    MAX_TRIP_EVENTS,
    MAX_TRIP_NOTES_LENGTH,
    ActivityType,
    BagType,
    DressCode,
    EventSetting,
)


def validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Timezone must be a recognized IANA timezone") from exc
    return value


def trip_length_days(arrival_date: date, departure_date: date) -> int:
    return (departure_date - arrival_date).days + 1


TRIP_TOO_LONG_MESSAGE = f"Trips can be at most {MAX_TRIP_DAYS} days long"


class TripBagCreate(BaseModel):
    bag_type: BagType


class TripBagUpdate(BaseModel):
    bag_type: BagType | None = None

    @field_validator("bag_type")
    @classmethod
    def required_fields_cannot_be_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class TripBagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    bag_type: BagType


class TripEventCreate(BaseModel):
    name: str = Field(max_length=100)
    event_date: date | None = None
    activity_type: ActivityType = ActivityType.GENERAL
    dress_code: DressCode | None = None
    setting: EventSetting = EventSetting.UNKNOWN
    notes: str | None = Field(default=None, max_length=MAX_EVENT_NOTES_LENGTH)


class TripEventUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    event_date: date | None = None
    activity_type: ActivityType | None = None
    dress_code: DressCode | None = None
    setting: EventSetting | None = None
    notes: str | None = Field(default=None, max_length=MAX_EVENT_NOTES_LENGTH)

    @field_validator("name", "activity_type", "setting")
    @classmethod
    def required_fields_cannot_be_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class TripEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    name: str = Field(max_length=100)
    event_date: date | None = None
    activity_type: ActivityType
    dress_code: DressCode | None = None
    setting: EventSetting
    notes: str | None = None


class TripCreate(BaseModel):
    name: str = Field(max_length=100)
    destination_name: str = Field(max_length=255)
    latitude: Decimal = Field(ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal = Field(ge=-180, le=180, max_digits=9, decimal_places=6)
    timezone: str = Field(max_length=64)
    arrival_date: date
    departure_date: date
    laundry_available: bool | None = None
    laundry_interval_days: int | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=MAX_TRIP_NOTES_LENGTH)
    bags: list[TripBagCreate] = Field(default_factory=list, max_length=MAX_TRIP_BAGS)
    events: list[TripEventCreate] = Field(
        default_factory=list, max_length=MAX_TRIP_EVENTS
    )

    @field_validator("timezone")
    @classmethod
    def timezone_must_be_valid(cls, value: str) -> str:
        return validate_timezone(value)

    @model_validator(mode="after")
    def validate_trip(self) -> Self:
        if self.departure_date < self.arrival_date:
            raise ValueError("Departure date must be on or after arrival date")
        if trip_length_days(self.arrival_date, self.departure_date) > MAX_TRIP_DAYS:
            raise ValueError(TRIP_TOO_LONG_MESSAGE)
        if (
            self.laundry_interval_days is not None
            and self.laundry_available is not True
        ):
            raise ValueError("Laundry interval requires laundry availability")
        for event in self.events:
            if event.event_date is not None and not (
                self.arrival_date <= event.event_date <= self.departure_date
            ):
                raise ValueError("Event dates must fall within the trip dates")
        return self


class TripUpdate(BaseModel):
    """Partial trip fields; update individual bags and events separately.

    The service must validate changes merged with stored dates, laundry settings,
    and existing events before persisting the update.
    """

    name: str | None = Field(default=None, max_length=100)
    destination_name: str | None = Field(default=None, max_length=255)
    latitude: Decimal | None = Field(
        default=None, ge=-90, le=90, max_digits=9, decimal_places=6
    )
    longitude: Decimal | None = Field(
        default=None, ge=-180, le=180, max_digits=9, decimal_places=6
    )
    timezone: str | None = Field(default=None, max_length=64)
    arrival_date: date | None = None
    departure_date: date | None = None
    laundry_available: bool | None = None
    laundry_interval_days: int | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=MAX_TRIP_NOTES_LENGTH)

    @field_validator(
        "name",
        "destination_name",
        "latitude",
        "longitude",
        "timezone",
        "arrival_date",
        "departure_date",
    )
    @classmethod
    def required_fields_cannot_be_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null")
        return value

    @field_validator("timezone")
    @classmethod
    def timezone_must_be_valid(cls, value: str) -> str:
        return validate_timezone(value)

    @model_validator(mode="after")
    def validate_supplied_fields(self) -> Self:
        if (
            self.arrival_date is not None
            and self.departure_date is not None
            and self.departure_date < self.arrival_date
        ):
            raise ValueError("Departure date must be on or after arrival date")
        if (
            self.arrival_date is not None
            and self.departure_date is not None
            and trip_length_days(self.arrival_date, self.departure_date) > MAX_TRIP_DAYS
        ):
            raise ValueError(TRIP_TOO_LONG_MESSAGE)
        if (
            self.laundry_interval_days is not None
            and "laundry_available" in self.model_fields_set
            and self.laundry_available is not True
        ):
            raise ValueError("Laundry interval requires laundry availability")
        return self


class TripResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(max_length=100)
    destination_name: str = Field(max_length=255)
    latitude: Decimal = Field(ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal = Field(ge=-180, le=180, max_digits=9, decimal_places=6)
    timezone: str = Field(max_length=64)
    arrival_date: date
    departure_date: date
    duration_days: int = Field(gt=0)
    laundry_available: bool | None = None
    laundry_interval_days: int | None = Field(default=None, gt=0)
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    bags: list[TripBagResponse] = Field(default_factory=list)
    events: list[TripEventResponse] = Field(default_factory=list)


class PackingRecommendationResponse(BaseModel):
    """The public outcome of one packing run; internal graph state stays private."""

    model_config = ConfigDict(from_attributes=True)

    created_at: datetime | None = None
    status: Literal["needs_input", "complete", "partial", "failed"]
    missing_inputs: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    result: PackingRecommendation | None = None
