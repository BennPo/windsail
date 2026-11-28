"""Request bodies for the WindSail API (Pydantic validates the ranges; messages come back as 422)."""
from pydantic import BaseModel, Field


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class CourseRequest(BaseModel):
    """A race: start, then marks rounded in order. The last mark is the finish."""
    boat_id: str
    start: Point
    marks: list[Point] = Field(min_length=1, max_length=20)
    opponent: bool = True


class CheckPointsRequest(BaseModel):
    points: list[Point] = Field(max_length=50)
