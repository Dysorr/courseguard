/* Progressive enhancement: real JSON endpoints, no embedded mock records. */
"use strict";
(() => {
  const state = document.getElementById("portal-data");
  const status = document.getElementById("portal-status");
  if (!state || !status) return;
  let dirty = false;
  const drafts = new Set();
  let loading = false;
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const announce = (message, failed = false) => {
    status.textContent = message;
    status.classList.toggle("form-error", failed);
  };
  async function api(path, options = {}) {
    const response = await fetch(path, { credentials: "same-origin", cache: "no-store", ...options });
    const body = response.status === 204 ? null : await response.json();
    if (!response.ok) {
      if (response.status === 401) document.getElementById("portal-reauth").hidden = false;
      const detail = typeof body?.detail === "string" ? body.detail : "Invalid request. Check your fields.";
      const reference = response.headers.get("X-Request-ID");
      throw new Error(detail + (reference ? ` Request ${reference}.` : ""));
    }
    return body;
  }
  function field(form, name, label, value, multiline, maxLength) {
    const id = `${name}-${crypto.randomUUID()}`;
    const labelNode = el("label", "", label);
    labelNode.htmlFor = id;
    const input = el(multiline ? "textarea" : "input");
    input.id = id;
    input.name = name;
    input.value = value ?? "";
    if (maxLength) input.maxLength = maxLength;
    if (multiline) input.rows = 4;
    form.append(labelNode, input);
    return input;
  }
  function mutation(kind, id) {
    const form = el("form", kind === "delete" ? "delete-form" : "stack-form");
    form.method = "post";
    form.dataset.kind = kind;
    form.dataset.method = kind === "create" ? "POST" : kind === "delete" ? "DELETE" : "PATCH";
    form.dataset.api = kind === "create" ? `/api/assignments/${id}/submissions`
      : `/api/submissions/${id}${kind === "grade" ? "/grade" : ""}`;
    form.action = kind === "create" ? `/portal/assignments/${id}/submissions`
      : `/portal/submissions/${id}/${kind}`;
    const proof = el("input");
    proof.type = "hidden";
    proof.name = "csrf_token";
    proof.value = document.querySelector('input[name="csrf_token"]').value;
    form.append(proof);
    return form;
  }
  function button(form, text, dangerous = false) {
    const node = el("button", dangerous ? "button danger" : "button primary", text);
    node.type = "submit";
    form.append(node);
  }
  function renderAssignments(assignments, submissions, identity) {
    const list = document.getElementById("assignments-list");
    const fragment = document.createDocumentFragment();
    for (const assignment of assignments) {
      const card = el("section", "panel");
      card.append(el("p", "eyebrow", `COURSE ${assignment.course_id} · ASSIGNMENT ${assignment.id}`),
        el("h2", "", assignment.title), el("p", "intro", assignment.description));
      if (identity.role === "student") {
        if (submissions.some(row => row.assignment_id === assignment.id)) {
          card.append(el("p", "intro", "Submitted · Review your work below."));
        } else {
          const form = mutation("create", assignment.id);
          field(form, "content", "Your submission", "", true, 20000).required = true;
          button(form, "Submit assignment");
          card.append(form);
        }
      }
      fragment.append(card);
    }
    if (!assignments.length) fragment.append(el("p", "intro", "No assignments are available for this course."));
    list.replaceChildren(fragment);
  }
  function renderSubmissions(submissions, identity) {
    const list = document.getElementById("submissions-list");
    const fragment = document.createDocumentFragment();
    for (const submission of submissions) {
      const card = el("section", "panel");
      card.append(el("p", "eyebrow", `SUBMISSION ${submission.id} · ASSIGNMENT ${submission.assignment_id}`),
        el("h2", "", submission.grade === null ? "Ungraded" : `Grade: ${submission.grade} / 100`));
      if (identity.role === "student" && submission.grade === null) {
        const edit = mutation("edit", submission.id);
        field(edit, "content", "Submission content", submission.content, true, 20000).required = true;
        button(edit, "Save changes");
        const remove = mutation("delete", submission.id);
        const confirmation = el("label");
        const checkbox = el("input");
        checkbox.type = "checkbox";
        checkbox.required = true;
        confirmation.append(checkbox, " I understand deletion cannot be undone.");
        remove.append(confirmation);
        button(remove, "Delete submission", true);
        card.append(edit, remove);
      } else {
        card.append(el("p", "submission-text", submission.content));
        if (identity.role === "student") card.append(el("p", "intro", "Graded work is read-only."));
      }
      if (identity.role === "instructor") {
        card.append(el("p", "intro", `Student ID: ${submission.student_id}`));
        const grade = mutation("grade", submission.id);
        const input = field(grade, "grade", "Grade (0–100)", submission.grade, false);
        input.type = "number"; input.min = "0"; input.max = "100"; input.step = "1";
        grade.append(el("small", "", "Leave blank to clear a grade."));
        field(grade, "feedback", "Feedback", submission.feedback, true, 4000);
        button(grade, "Save grade");
        card.append(grade);
      } else if (submission.feedback) {
        card.append(el("h3", "feedback-label", "Instructor feedback"),
          el("p", "submission-text", submission.feedback));
      }
      fragment.append(card);
    }
    if (!submissions.length) fragment.append(el("p", "intro", "No submissions are visible to your account."));
    list.replaceChildren(fragment);
  }
  async function loadWorkspace() {
    if (loading) return;
    loading = true;
    try {
      const [identity, courses, submissions] = await Promise.all([
        api("/api/me"), api("/api/courses"), api("/api/submissions")
      ]);
      if (String(identity.id) !== state.dataset.userId) {
        throw new Error("Your signed-in account changed. Reload this page to continue.");
      }
      const selected = state.dataset.courseId;
      const assignments = selected ? await api(`/api/courses/${selected}/assignments`) : [];
      if (dirty) {
        announce("Fresh data is available. Save your draft before refreshing.");
        return;
      }
      const nav = document.getElementById("courses-list");
      const links = courses.map(course => {
        const selectedCourse = String(course.id) === selected;
        const link = el("a", `button${selectedCourse ? " selected-course" : ""}`,
          `${course.code} · ${course.title}`);
        link.href = `/portal?course_id=${course.id}`;
        if (selectedCourse) link.setAttribute("aria-current", "page");
        return link;
      });
      nav.replaceChildren(...(links.length ? links : [el("p", "intro", "No courses are available to your account.")]));
      renderAssignments(assignments, submissions, identity);
      renderSubmissions(submissions, identity);
      document.getElementById("portal-reauth").hidden = true;
      announce("Workspace loaded from the CourseGuard API.");
    } catch (error) {
      announce(error.message || "Could not load your workspace. Your drafts were kept.", true);
    } finally { loading = false; }
  }
  document.addEventListener("input", event => {
    const form = event.target.closest("form[data-api]");
    if (form) { drafts.add(form); dirty = true; }
  });
  window.addEventListener("beforeunload", event => {
    if (dirty) { event.preventDefault(); event.returnValue = ""; }
  });
  document.addEventListener("submit", async event => {
    const form = event.target.closest("form[data-api]");
    if (!form) return;
    event.preventDefault();
    if (!form.reportValidity()) return;
    if (form.dataset.kind === "logout" && dirty &&
        !window.confirm("Signing out will discard your unsaved changes. Continue?")) return;
    const submit = form.querySelector('button[type="submit"]');
    submit.disabled = true;
    try {
      const proof = await api("/auth/csrf");
      const values = new FormData(form);
      const kind = form.dataset.kind;
      const payload = kind === "create" || kind === "edit" ? { content: values.get("content") }
        : kind === "grade" ? {
          grade: values.get("grade") === "" ? null : Number(values.get("grade")),
          feedback: values.get("feedback") || null
        } : undefined;
      await api(form.dataset.api, {
        method: form.dataset.method,
        headers: { "Content-Type": "application/json", "X-CSRF-Token": proof.csrf_token,
          "X-CourseGuard-User": state.dataset.userId },
        ...(payload !== undefined ? { body: JSON.stringify(payload) } : {})
      });
      drafts.delete(form);
      if (kind === "delete") {
        const card = form.closest("section");
        for (const draft of drafts) {
          if (card.contains(draft)) drafts.delete(draft);
        }
        card.remove();
      } else if (kind === "create") {
        form.replaceWith(el("p", "intro", "Submitted. Save any other drafts, then refresh to review."));
      }
      dirty = drafts.size > 0;
      if (kind === "logout") { dirty = false; window.location.assign("/login"); }
      else if (dirty) announce("Changes saved. Your other unsaved drafts were kept.");
      else { announce("Changes saved."); window.location.reload(); }
    } catch (error) {
      announce(error.message || "Could not save. Your draft was kept.", true);
      status.scrollIntoView({ block: "center", behavior: "smooth" });
    } finally { submit.disabled = false; }
  });
  document.getElementById("refresh-workspace").addEventListener("click", () => {
    if (dirty && !window.confirm("Refreshing will discard your unsaved changes. Continue?")) return;
    dirty = false;
    drafts.clear();
    loadWorkspace();
  });
  loadWorkspace();
})();
