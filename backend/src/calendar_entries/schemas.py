from pydantic import BaseModel, ConfigDict


class CalendarEntriesCreate(BaseModel):
    pass

class CalendarEntriesUpdate(BaseModel):
    pass

class CalendarEntriesResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
