"""Streamlit shell: login + role-based navigation. Each owner fills in their own page function."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from ui.api_client import APIClient, APIError  # noqa: E402

st.set_page_config(page_title="TawzeefAI", page_icon="🧭", layout="wide")


def client() -> APIClient:
    return APIClient(st.session_state.get("token"))


# ----------------------------------------------------------------------------- pages (replace the bodies)
def page_my_applications():  # OWNER A: upload CV (done) + score and explanation (B) + interview booking (D)
    st.header("My applications")
    jobs = client().get("/jobs")
    titles = {j["job_id"]: j["title"] for j in jobs}
    mine = {a["job_id"]: a for a in client().get("/applications/mine")}
    with st.form("apply", clear_on_submit=True):
        job_id = st.selectbox("Job", list(titles), format_func=lambda j: titles[j])
        file = st.file_uploader("Your CV (PDF or DOCX, up to 5 MB)", type=["pdf", "docx"])
        if st.form_submit_button("Submit application"):
            if file is None:
                st.warning("Please choose a CV file first.")
            else:
                try:
                    app = mine.get(job_id) or client().post("/applications", json={"job_id": job_id})
                    res = client().post(f"/applications/{app['id']}/cv", files={"file": (file.name, file.getvalue())})
                    st.success(f"Application received. Status: {res['status']}")
                    st.rerun()
                except APIError as exc:
                    detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
                    st.error(detail.get("message", "Something went wrong."))
    st.subheader("Status of my applications")
    for a in client().get("/applications/mine"):
        st.write(f"#{a['id']} - {titles.get(a['job_id'], a['job_id'])} - **{a['status']}**")
        if a["status"] == "shortlisted":
            slots = client().get("/slots")
            if slots:
                slot_id = st.selectbox(f"Interview slot for #{a['id']}",
                                       [slot["id"] for slot in slots],
                                       format_func=lambda value: next(
                                           f"{slot['start_at']} - {slot['end_at']}"
                                           for slot in slots if slot["id"] == value),
                                       key=f"slot_{a['id']}")
                if st.button("Book interview", key=f"book_{a['id']}"):
                    try:
                        result = client().post(f"/applications/{a['id']}/book",
                                               json={"slot_id": slot_id})
                        st.success(f"Interview booked: {result['start_at']}")
                        st.rerun()
                    except APIError as exc:
                        st.error(exc.detail)
    st.info("TODO (B): score and explanation. TODO (D): interview booking.")


def page_job_chat():  # OWNER C: candidates ask about jobs (RAG over job descriptions)
    st.header("Ask about a job")
    question = st.text_input("Question")
    job_id = st.text_input("Job ID (optional)")
    if st.button("Ask") and question.strip():
        answer = client().post("/jobs/ask", json={"question": question, "job_id": job_id or None})
        st.write(answer["answer"])
        st.json(answer["sources"])


def page_policy_chat():  # OWNER C: employees ask HR policy questions (Arabic / English) with sources
    st.header("HR policy Q&A")
    question = st.text_input("Policy question")
    if st.button("Ask policy") and question.strip():
        answer = client().post("/policy/ask", json={"question": question})
        st.write(answer["answer"])
        st.json(answer["sources"])


def page_ranking():  # OWNER B: ranked candidates per job with explanations, compare, approve/reject with reason
    st.header("Ranking")
    jobs = client().get("/jobs")
    if not jobs:
        st.info("No jobs are available.")
        return
    titles = {job["job_id"]: job["title"] for job in jobs}
    job_id = st.selectbox("Job", list(titles), format_func=lambda value: titles[value])
    rows = client().get(f"/hr/jobs/{job_id}/ranking")
    st.dataframe(rows, use_container_width=True)
    if not rows:
        st.info("No scored applications for this job.")
        return

    options = {row["application_id"]: f"#{row['application_id']} - {row['total']:.1f}" for row in rows}
    app_id = st.selectbox("Candidate", list(options), format_func=lambda value: options[value])
    selected = next(row for row in rows if row["application_id"] == app_id)
    st.subheader("Score breakdown")
    st.json({"breakdown": selected["breakdown"], "evidence": selected["evidence"], "flags": selected["flags"]})

    if len(rows) > 1:
        other_id = st.selectbox("Compare with",
                                [row["application_id"] for row in rows if row["application_id"] != app_id])
        if st.button("Compare"):
            st.json(client().get("/hr/applications/compare",
                                 application_id=app_id, other_application_id=other_id))

    approve_col, reject_col = st.columns(2)
    if approve_col.button("Approve"):
        try:
            st.success(client().post(f"/hr/applications/{app_id}/approve"))
        except APIError as exc:
            st.error(exc.detail)
    reason = reject_col.text_input("Rejection reason")
    if reject_col.button("Reject"):
        if not reason.strip():
            st.warning("A written rejection reason is required.")
        else:
            try:
                st.success(client().post(f"/hr/applications/{app_id}/reject",
                                         json={"reason": reason}))
            except APIError as exc:
                st.error(exc.detail)


def page_dashboard():  # OWNER you (foundation) + D: funnel, time-to-hire, screening volume from status_history
    st.header("Dashboard")
    st.info("TODO: pipeline funnel, time-to-hire and screening volume from the database.")


def page_audit():
    st.header("Audit log")
    st.dataframe(client().get("/hr/audit", limit=200))


def page_admin():  # OWNER you + C: upload handbook / jobs, manage users
    st.header("Admin")
    st.dataframe(client().get("/admin/users"))
    st.info("TODO (C): handbook + job-description upload and indexing.")


PAGES = {
    "candidate": {"My applications": page_my_applications, "Ask about a job": page_job_chat},
    "employee": {"HR policy Q&A": page_policy_chat},
    "hr": {"Ranking": page_ranking, "Dashboard": page_dashboard, "Audit log": page_audit},
    "admin": {"Ranking": page_ranking, "Dashboard": page_dashboard, "Audit log": page_audit, "Admin": page_admin},
}


def login_view():
    st.title("TawzeefAI")
    st.caption("HR & Recruitment Screening Assistant: the AI recommends, HR decides.")
    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in"):
            try:
                data = APIClient().login(email, password)
                st.session_state.update(token=data["access_token"], user=data["user"])
                st.rerun()
            except APIError as exc:
                st.error(exc.detail)
            except Exception:
                st.error("Cannot reach the API. Is it running?")


def main():
    if "token" not in st.session_state:
        return login_view()
    user = st.session_state["user"]
    pages = PAGES[user["role"]]
    st.sidebar.write(f"**{user['full_name']}** ({user['role']})")
    choice = st.sidebar.radio("Navigate", list(pages))
    if st.sidebar.button("Log out"):
        st.session_state.clear()
        st.rerun()
    try:
        pages[choice]()
    except APIError as exc:
        st.error(f"{exc.status}: {exc.detail}")


main()
