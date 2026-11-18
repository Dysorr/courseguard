"""Boundary contracts for the scaffold and future assignment API."""

from typing import Annotated, Literal

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field

Grade = Annotated[int, Field(strict=True, ge=0, le=100)]
ResourceID = Annotated[int, Path(ge=1, le=9223372036854775807)]


class HealthResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["ready", "not_initialized"]
    milestone: int = 3


class SubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=20000)


class SubmissionEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=20000)


class GradeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    grade: Grade | None
    feedback: str | None = Field(default=None, max_length=4000)


class SubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    assignment_id: int
    student_id: int
    content: str
    grade: Grade | None
    feedback: str | None


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    password: str = Field(min_length=1, max_length=1024)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    display_name: str
    role: Literal["student", "instructor"]


class AssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    course_id: int
    title: str
    description: str


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    title: str


class LogoutResponse(BaseModel):
    detail: Literal["Logged out."] = "Logged out."
