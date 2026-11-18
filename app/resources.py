"""The shared server-side policy layer used by JSON and browser routes."""

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
import sqlite3

from app.models import Assignment, Course, Enrollment, InstructorAssignment, Submission
from app.security import require_role
from app.audit import mutation_event
from app.schemas import SubmissionResponse


def courses_query(identity):
    membership = Enrollment if identity.role == "student" else InstructorAssignment
    member_id = membership.student_id if identity.role == "student" else membership.instructor_id
    return select(Course).where(Course.id.in_(
        select(membership.course_id).where(member_id == identity.id)
    ))


def list_courses(db, identity):
    return list(db.scalars(courses_query(identity).order_by(Course.id)))


def get_course(db, identity, course_id):
    course = db.scalar(courses_query(identity).where(Course.id == course_id))
    if course is None:
        raise HTTPException(404, "Resource not found.")
    return course


def assignments_query(identity):
    return select(Assignment).where(Assignment.course_id.in_(
        courses_query(identity).with_only_columns(Course.id)
    ))


def course_assignments(db, identity, course_id):
    get_course(db, identity, course_id)
    return list(db.scalars(assignments_query(identity).where(
        Assignment.course_id == course_id
    ).order_by(Assignment.id)))


def list_assignments(db, identity):
    return list(db.scalars(assignments_query(identity).order_by(Assignment.id)))


def get_assignment(db, identity, assignment_id):
    assignment = db.scalar(assignments_query(identity).where(Assignment.id == assignment_id))
    if assignment is None:
        raise HTTPException(404, "Resource not found.")
    return assignment


def submissions_query(identity):
    query = select(Submission)
    if identity.role == "student":
        return query.where(Submission.student_id == identity.id)
    return query.where(Submission.assignment_id.in_(
        select(Assignment.id).where(Assignment.course_id.in_(
            select(InstructorAssignment.course_id).where(
                InstructorAssignment.instructor_id == identity.id
            )
        ))
    ))


def list_submissions(db, identity):
    return list(db.scalars(submissions_query(identity).order_by(Submission.id)))


def get_submission(db, identity, submission_id):
    submission = db.scalar(submissions_query(identity).where(Submission.id == submission_id))
    if submission is None:
        raise HTTPException(404, "Resource not found.")
    return submission


def create_submission(db, identity, assignment_id, data):
    require_role(identity, "student")
    try:
        with db.begin():
            assignment = get_assignment(db, identity, assignment_id)
            row = Submission(assignment_id=assignment.id, student_id=identity.id, content=data.content)
            db.add(row)
            db.flush()
            mutation_event(db, identity, "submission.create", row.id)
            result = SubmissionResponse.model_validate(row)
        return result
    except IntegrityError as error:
        # The context rolls back BOTH data and audit writes. Do not turn
        # unrelated FK/check/audit errors into a misleading duplicate response.
        if getattr(error.orig, "sqlite_errorcode", None) == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise HTTPException(409, "A submission already exists for this assignment.") from None
        raise


def edit_submission(db, identity, submission_id, data):
    require_role(identity, "student")
    with db.begin():
        row = get_submission(db, identity, submission_id)
        # Grade is checked at the write, not just when the editor was loaded.
        result = db.execute(update(Submission).where(
            Submission.id == submission_id, Submission.student_id == identity.id,
            Submission.grade.is_(None),
        ).values(content=data.content).execution_options(synchronize_session=False))
        if result.rowcount != 1:
            raise HTTPException(403, "Graded submissions are read-only.")
        db.refresh(row)
        mutation_event(db, identity, "submission.edit", row.id)
        response = SubmissionResponse.model_validate(row)
    return response


def delete_submission(db, identity, submission_id):
    require_role(identity, "student")
    with db.begin():
        get_submission(db, identity, submission_id)
        result = db.execute(delete(Submission).where(
            Submission.id == submission_id, Submission.student_id == identity.id,
            Submission.grade.is_(None),
        ).execution_options(synchronize_session=False))
        if result.rowcount != 1:
            raise HTTPException(403, "Graded submissions are read-only.")
        mutation_event(db, identity, "submission.delete", submission_id)


def grade_submission(db, identity, submission_id, data):
    require_role(identity, "instructor")
    with db.begin():
        row = get_submission(db, identity, submission_id)
        row.grade = data.grade
        if "feedback" in data.model_fields_set:
            row.feedback = data.feedback or None
        mutation_event(db, identity, "grade.change", row.id)
        response = SubmissionResponse.model_validate(row)
    return response
