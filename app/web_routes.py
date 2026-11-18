from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app import resources
from app.auth_routes import login_page, payload
from app.schemas import (
    AssignmentResponse, CourseResponse, GradeUpdate, ResourceID,
    SubmissionCreate, SubmissionEdit, SubmissionResponse,
)
from app.security import get_db, require_identity, require_role

router = APIRouter()


@router.get("/portal", include_in_schema=False)
def portal(request: Request,
           course_id: Annotated[int | None, Query(ge=1, le=9223372036854775807)] = None,
           db: Session = Depends(get_db)):
    identity = request.state.identity
    if not identity:
        response = login_page(request)
        response.status_code = 401
        return response
    courses = [CourseResponse.model_validate(row) for row in resources.list_courses(db, identity)]
    selected_course = course_id if course_id is not None else (courses[0].id if courses else None)
    assignments = [] if selected_course is None else [
        AssignmentResponse.model_validate(row)
        for row in resources.course_assignments(db, identity, selected_course)
    ]
    submissions = [
        SubmissionResponse.model_validate(row) for row in resources.list_submissions(db, identity)
    ]
    return request.app.state.templates.TemplateResponse(
        request=request, name="portal.html", context={
            "identity": identity, "submissions": submissions,
            "courses": courses, "selected_course": selected_course, "assignments": assignments,
            "submitted_assignments": {row.assignment_id for row in submissions},
            "csrf_token": request.app.state.security.csrf_token(request),
        },
    )


async def form_data(request):
    data, is_form = await payload(request)
    if not is_form:
        raise HTTPException(422, "Invalid request body.")
    data.pop("csrf_token", None)
    return data


@router.post("/portal/assignments/{assignment_id}/submissions", include_in_schema=False)
async def create_submission(request: Request, assignment_id: ResourceID, db: Session = Depends(get_db)):
    identity = require_identity(request)
    require_role(identity, "student")
    try:
        data = SubmissionCreate.model_validate(await form_data(request))
    except ValidationError:
        raise HTTPException(422, "Invalid request body.") from None
    await run_in_threadpool(resources.create_submission, db, identity, assignment_id, data)
    return RedirectResponse("/portal", status_code=303)


@router.post("/portal/submissions/{submission_id}/{action}", include_in_schema=False)
async def change_submission(request: Request, submission_id: ResourceID, action: str,
                            db: Session = Depends(get_db)):
    identity = require_identity(request)
    if action not in {"edit", "delete", "grade"}:
        raise HTTPException(404, "Resource not found.")
    require_role(identity, "instructor" if action == "grade" else "student")
    values = await form_data(request)
    try:
        if action == "grade":
            raw = values.get("grade")
            if isinstance(raw, str):
                # HTML inputs are strings. Coerce only canonical integer text;
                # JSON contracts remain strict and never coerce floats/bools.
                values["grade"] = None if raw == "" else int(raw)
            data = GradeUpdate.model_validate(values)
            await run_in_threadpool(resources.grade_submission, db, identity, submission_id, data)
        elif action == "edit":
            data = SubmissionEdit.model_validate(values)
            await run_in_threadpool(resources.edit_submission, db, identity, submission_id, data)
        else:
            if values:
                raise ValueError
            await run_in_threadpool(resources.delete_submission, db, identity, submission_id)
    except (ValidationError, ValueError):
        raise HTTPException(422, "Invalid request body.") from None
    return RedirectResponse("/portal", status_code=303)
