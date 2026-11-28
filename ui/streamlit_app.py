"""Streamlit shell: login + role-based navigation. Each owner fills in their own page function."""
import sys
import json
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
    st.info("TODO (B): score and explanation. TODO (D): interview booking.")


def page_job_chat():  # OWNER C: candidates ask about jobs (RAG over job descriptions)
    st.header("Ask about a job")
    st.info("TODO (C): chat over the job-description collection.")


def page_policy_chat():  # OWNER C: employees ask HR policy questions (Arabic / English) with sources
    st.header("HR policy Q&A")
    st.info("TODO (C): chat over the handbook collection, show document + page sources.")


def page_ranking():  # OWNER B: ranked candidates per job with explanations, compare, approve/reject with reason
    st.header("Ranking")
    rows = client().get("/hr/applications")
    st.dataframe(rows)
    st.info("TODO (B): ranking with score breakdown + evidence, comparison view, approve/reject (reason required).")


def page_dashboard():  # OWNER you (foundation) + D: funnel, time-to-hire, screening volume from status_history
    st.header("Dashboard")
    metrics = client().get("/hr/metrics")
    funnel = metrics.get("funnel", {})
    volume = metrics.get("screening_volume_per_day", {})
    median_hours = metrics.get("median_time_to_hire_hours")

    kpis = st.columns(3)
    kpis[0].metric("Applications", sum(funnel.values()))
    kpis[1].metric("Latest screening volume", volume.get(max(volume, key=volume.get), 0) if volume else 0)
    kpis[2].metric("Median time-to-hire", "N/A" if median_hours is None else f"{median_hours / 24:.1f} days")

    st.subheader("Recruitment funnel")
    st.bar_chart(funnel)

    st.subheader("Screening volume per day")
    if volume:
        st.line_chart(volume)
    else:
        st.info("No screening history yet.")

    st.caption("Live metrics from the HR API.")


def page_audit():
    st.header("Audit log")
    st.dataframe(client().get("/hr/audit", limit=200))


def page_evaluation():  # FOUNDATION: display evaluation outputs as modules B/C are completed
    st.header("Evaluation")
    results_dir = Path(__file__).resolve().parent.parent / "evaluation" / "results"
    files = sorted(results_dir.glob("*.json")) if results_dir.exists() else []
    if not files:
        st.warning("No evaluation results are available yet.")
        return

    names = [path.name for path in files]
    selected = st.selectbox("Result file", names)
    path = results_dir / selected
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not read {selected}: {exc}")
        return

    if selected == "parse_latest.json" and isinstance(data, dict) and isinstance(data.get("summary"), dict):
        summary = data["summary"]
        cols = st.columns(4)
        cols[0].metric("CVs", summary.get("cvs", "-"))
        cols[1].metric("Skill recall", f"{summary.get('skill_recall', 0):.3f}")
        cols[2].metric("Skill precision", f"{summary.get('skill_precision', 0):.3f}")
        cols[3].metric("Education accuracy", f"{summary.get('education_field_accuracy', 0):.3f}")
    elif selected == "mask_leak_latest.json" and isinstance(data, dict):
        cols = st.columns(3)
        cols[0].metric("CVs", data.get("cvs", "-"))
        cols[1].metric("Leaked CVs", data.get("leaked_cvs", "-"))
        cols[2].metric("Total leaks", data.get("total_leaks", "-"))

    st.subheader(selected)
    st.json(data)


def page_admin():  # OWNER you + C: upload handbook / jobs, manage users
    st.header("Admin")
    st.dataframe(client().get("/admin/users"))
    st.info("TODO (C): handbook + job-description upload and indexing.")


PAGES = {
    "candidate": {"My applications": page_my_applications, "Ask about a job": page_job_chat},
    "employee": {"HR policy Q&A": page_policy_chat},
    "hr": {"Ranking": page_ranking, "Dashboard": page_dashboard, "Evaluation": page_evaluation, "Audit log": page_audit},
    "admin": {"Ranking": page_ranking, "Dashboard": page_dashboard, "Evaluation": page_evaluation,
              "Audit log": page_audit, "Admin": page_admin},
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
