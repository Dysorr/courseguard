from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app import resources
from app.schemas import (
    AssignmentResponse, CourseResponse, GradeUpdate, ResourceID,
    SubmissionCreate, SubmissionEdit, SubmissionResponse, UserResponse,
)
from app.security import get_db, require_identity, require_role

router = APIRouter(prefix="/api", dependencies=[Depends(require_identity)])


def student(request: Request):
    require_role(require_identity(request), "student")


def instructor(request: Request):
    require_role(require_identity(request), "instructor")


@router.get("/me", response_model=UserResponse)
def me(identity=Depends(require_identity)):
    return UserResponse(id=identity.id, username=identity.username,
                        display_name=identity.display_name, role=identity.role)


@router.get("/courses", response_model=list[CourseResponse])
def courses(db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.list_courses(db, identity)


@router.get("/courses/{course_id}/assignments", response_model=list[AssignmentResponse])
def course_assignments(course_id: ResourceID, db: Session = Depends(get_db),
                       identity=Depends(require_identity)):
    return resources.course_assignments(db, identity, course_id)


@router.get("/assignments", response_model=list[AssignmentResponse])
def assignments(db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.list_assignments(db, identity)


@router.get("/assignments/{assignment_id}", response_model=AssignmentResponse)
def assignment(assignment_id: ResourceID, db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.get_assignment(db, identity, assignment_id)


@router.get("/submissions", response_model=list[SubmissionResponse])
def submissions(db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.list_submissions(db, identity)


@router.get("/submissions/{submission_id}", response_model=SubmissionResponse)
def submission(submission_id: ResourceID, db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.get_submission(db, identity, submission_id)


@router.post("/assignments/{assignment_id}/submissions", status_code=201,
             response_model=SubmissionResponse, dependencies=[Depends(student)])
def create_submission(assignment_id: ResourceID, data: SubmissionCreate,
                      db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.create_submission(db, identity, assignment_id, data)


@router.patch("/submissions/{submission_id}", response_model=SubmissionResponse,
              dependencies=[Depends(student)])
def edit_submission(submission_id: ResourceID, data: SubmissionEdit,
                    db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.edit_submission(db, identity, submission_id, data)


@router.delete("/submissions/{submission_id}", status_code=204, dependencies=[Depends(student)])
def delete_submission(submission_id: ResourceID, db: Session = Depends(get_db), identity=Depends(require_identity)):
    resources.delete_submission(db, identity, submission_id)
    return Response(status_code=204)


@router.patch("/submissions/{submission_id}/grade", response_model=SubmissionResponse,
              dependencies=[Depends(instructor)])
def grade_submission(submission_id: ResourceID, data: GradeUpdate,
                     db: Session = Depends(get_db), identity=Depends(require_identity)):
    return resources.grade_submission(db, identity, submission_id, data)
