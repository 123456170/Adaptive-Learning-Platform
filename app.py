import streamlit as st
import pandas as pd
import numpy as np
import networkx as nx
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import random

st.set_page_config(page_title="Adaptive Learning Platform", layout="wide")

# ----------------------------
# Demo Data + Utilities
# ----------------------------
SCHOOLS = ["Green Valley High", "Riverdale Academy", "Sunrise Public School"]
CLASSES = ["Grade 7 - A", "Grade 7 - B", "Grade 8 - A", "Grade 9 - A"]
SUBJECTS = ["Math", "Science", "English"]
SKILLS = {
    "Math": ["Arithmetic", "Fractions", "Algebra", "Geometry", "Data Handling"],
    "Science": ["Matter", "Forces", "Energy", "Cells", "Ecology"],
    "English": ["Grammar", "Vocabulary", "Reading", "Writing", "Comprehension"]
}

def init_state():
    if "students" not in st.session_state:
        students = []
        rng = np.random.default_rng(42)

        for i in range(1, 61):
            school = random.choice(SCHOOLS)
            cls = random.choice(CLASSES)
            student = {
                "student_id": f"S{i:03d}",
                "name": f"Student {i}",
                "school": school,
                "class": cls,
                "parent_email": f"parent{i}@mail.com",
                "activity_score": int(rng.integers(50, 100)),
                "last_active_days": int(rng.integers(0, 10)),
            }
            # Mastery scores per subject-skill
            mastery = {}
            for subj, skills in SKILLS.items():
                for sk in skills:
                    mastery[f"{subj}:{sk}"] = float(np.clip(rng.normal(0.65, 0.2), 0.05, 0.98))
            student["mastery"] = mastery
            students.append(student)
        st.session_state.students = students

    if "assignments" not in st.session_state:
        st.session_state.assignments = []

    if "quizzes" not in st.session_state:
        st.session_state.quizzes = []

init_state()

def get_students_df():
    rows = []
    for s in st.session_state.students:
        rows.append({
            "student_id": s["student_id"],
            "name": s["name"],
            "school": s["school"],
            "class": s["class"],
            "activity_score": s["activity_score"],
            "last_active_days": s["last_active_days"]
        })
    return pd.DataFrame(rows)

def student_mastery_df(student):
    recs = []
    for k, v in student["mastery"].items():
        subject, skill = k.split(":")
        recs.append({"subject": subject, "skill": skill, "mastery": round(v * 100, 1)})
    return pd.DataFrame(recs)

def get_weak_topics(student, threshold=0.55):
    weak = []
    for k, v in student["mastery"].items():
        if v < threshold:
            subject, skill = k.split(":")
            weak.append((subject, skill, v))
    weak = sorted(weak, key=lambda x: x[2])
    return weak[:6]

def recommend_content(student, n=5):
    weak = get_weak_topics(student, threshold=0.65)
    recommendations = []
    for i, (sub, sk, m) in enumerate(weak[:n], start=1):
        level = "Beginner" if m < 0.4 else "Intermediate"
        recommendations.append({
            "priority": i,
            "subject": sub,
            "skill": sk,
            "recommended_content": f"{sub} - {sk} Practice Set {i}",
            "difficulty": level,
            "estimated_time_min": 20 + i * 5
        })
    if not recommendations:
        recommendations = [{
            "priority": 1, "subject": "All", "skill": "Revision",
            "recommended_content": "Mixed Challenge Quiz", "difficulty": "Advanced", "estimated_time_min": 30
        }]
    return pd.DataFrame(recommendations)

def personalized_path(student):
    weak = get_weak_topics(student, threshold=0.7)
    if not weak:
        return pd.DataFrame([{
            "step": 1, "action": "Take advanced challenge", "focus": "Cross-topic application", "target_mastery": "90%+"
        }])
    steps = []
    for i, (sub, sk, m) in enumerate(weak[:5], start=1):
        steps.append({
            "step": i,
            "action": "Learn → Practice → Quiz",
            "focus": f"{sub} - {sk}",
            "target_mastery": f"{int((m + 0.2) * 100)}%"
        })
    return pd.DataFrame(steps)

def aggregate_skill_mastery(filtered_students):
    rows = []
    for s in filtered_students:
        for k, v in s["mastery"].items():
            subject, skill = k.split(":")
            rows.append({"subject": subject, "skill": skill, "mastery": v * 100})
    df = pd.DataFrame(rows)
    return df.groupby(["subject", "skill"], as_index=False)["mastery"].mean()

def create_skill_graph(subject):
    G = nx.DiGraph()
    skills = SKILLS[subject]
    for sk in skills:
        G.add_node(sk)
    for i in range(len(skills)-1):
        G.add_edge(skills[i], skills[i+1])  # simple dependency chain
    if len(skills) >= 4:
        G.add_edge(skills[0], skills[2])
        G.add_edge(skills[1], skills[3])
    return G

def plot_skill_graph(subject):
    G = create_skill_graph(subject)
    pos = nx.spring_layout(G, seed=7)

    edge_x, edge_y = [], []
    for e in G.edges():
        x0, y0 = pos[e[0]]
        x1, y1 = pos[e[1]]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    node_x, node_y, labels = [], [], []
    for n in G.nodes():
        x, y = pos[n]
        node_x.append(x)
        node_y.append(y)
        labels.append(n)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=edge_x, y=edge_y, mode='lines', line=dict(width=1.5), hoverinfo='none'))
    fig.add_trace(go.Scatter(
        x=node_x, y=node_y, mode='markers+text',
        marker=dict(size=28),
        text=labels, textposition="bottom center", hoverinfo='text'
    ))
    fig.update_layout(
        title=f"{subject} Skill Graph",
        xaxis=dict(showgrid=False, zeroline=False, visible=False),
        yaxis=dict(showgrid=False, zeroline=False, visible=False),
        margin=dict(l=10, r=10, t=40, b=10),
        height=420
    )
    return fig

def generate_assignment(class_name, subject, num_questions=5):
    pool = SKILLS[subject]
    questions = []
    for i in range(1, num_questions + 1):
        sk = random.choice(pool)
        questions.append({
            "Q#": i,
            "Question": f"Solve a {subject} question on {sk}.",
            "Skill": sk,
            "Difficulty": random.choice(["Easy", "Medium", "Hard"])
        })
    return pd.DataFrame(questions)

def parent_report(student):
    mastery_df = student_mastery_df(student)
    avg_mastery = round(mastery_df["mastery"].mean(), 1)
    weak = get_weak_topics(student)
    weak_txt = ", ".join([f"{s}-{k}" for s, k, _ in weak]) if weak else "None"
    engagement = "High" if student["activity_score"] > 80 else "Moderate" if student["activity_score"] > 65 else "Needs Support"

    text = f"""
Parent Progress Report ({datetime.now().strftime('%Y-%m-%d')})

Student: {student['name']} ({student['student_id']})
School/Class: {student['school']} / {student['class']}

Overall Mastery: {avg_mastery}%
Engagement Level: {engagement}
Last Active: {student['last_active_days']} day(s) ago

Strength Areas:
- {", ".join(mastery_df.sort_values('mastery', ascending=False).head(3)['skill'].tolist())}

Weak Topics to Improve:
- {weak_txt}

Recommended Next Steps:
1) 20-minute daily practice on weak topics
2) Weekly quiz and review
3) Parent check-in on assignment completion
"""
    return text.strip()

# ----------------------------
# Sidebar (Multi-tenant Setup)
# ----------------------------
st.sidebar.title("🏫 Multi-Tenant Setup")
selected_school = st.sidebar.selectbox("Select School Tenant", SCHOOLS)
school_classes = CLASSES  # simplified demo mapping
selected_class = st.sidebar.selectbox("Select Class", ["All"] + school_classes)

role = st.sidebar.radio("Login as", ["Admin", "Teacher", "Student", "Parent"])

df_students = get_students_df()
filtered_students = [s for s in st.session_state.students if s["school"] == selected_school]
if selected_class != "All":
    filtered_students = [s for s in filtered_students if s["class"] == selected_class]

st.title("📘 Adaptive Learning Platform")
st.caption("AI-based mastery tracking, personalized learning paths, and school analytics")

# ----------------------------
# Overview Metrics
# ----------------------------
col1, col2, col3, col4 = st.columns(4)
col1.metric("Students", len(filtered_students))
avg_activity = int(np.mean([s["activity_score"] for s in filtered_students])) if filtered_students else 0
col2.metric("Avg Activity Score", avg_activity)
avg_mastery_global = np.mean([
    np.mean(list(s["mastery"].values())) for s in filtered_students
]) * 100 if filtered_students else 0
col3.metric("Avg Mastery", f"{avg_mastery_global:.1f}%")
at_risk = sum(1 for s in filtered_students if s["last_active_days"] >= 5 or np.mean(list(s["mastery"].values())) < 0.55)
col4.metric("At-Risk Learners", at_risk)

tabs = st.tabs([
    "📊 Analytics",
    "👩‍🏫 Teacher Dashboard",
    "🧑‍🎓 Student Dashboard",
    "🧠 Skill Graph",
    "📝 Assignment & Quiz",
    "👨‍👩‍👧 Parent Reports"
])

# ----------------------------
# Tab 1: Analytics
# ----------------------------
with tabs[0]:
    st.subheader("School/Class Analytics")
    if filtered_students:
        skill_agg = aggregate_skill_mastery(filtered_students)
        fig = px.bar(
            skill_agg, x="skill", y="mastery", color="subject",
            title="Average Mastery by Skill",
            labels={"mastery": "Mastery (%)"}
        )
        st.plotly_chart(fig, use_container_width=True)

        risk_df = pd.DataFrame([{
            "student": s["name"],
            "mastery": np.mean(list(s["mastery"].values())) * 100,
            "activity": s["activity_score"],
            "last_active_days": s["last_active_days"]
        } for s in filtered_students])
        st.dataframe(risk_df.sort_values(["mastery", "last_active_days"]).reset_index(drop=True), use_container_width=True)
    else:
        st.info("No students in this selection.")

# ----------------------------
# Tab 2: Teacher Dashboard
# ----------------------------
with tabs[1]:
    st.subheader("Teacher Dashboard")
    if not filtered_students:
        st.warning("No students available.")
    else:
        student_options = {f"{s['name']} ({s['student_id']})": s for s in filtered_students}
        selected_student_label = st.selectbox("Select Student", list(student_options.keys()))
        student = student_options[selected_student_label]

        mdf = student_mastery_df(student)
        st.write("#### Mastery Breakdown")
        st.dataframe(mdf.sort_values(["subject", "mastery"], ascending=[True, False]), use_container_width=True)

        weak = get_weak_topics(student)
        st.write("#### AI Weak-Topic Detection")
        if weak:
            weak_df = pd.DataFrame(weak, columns=["Subject", "Skill", "MasteryRaw"])
            weak_df["Mastery(%)"] = (weak_df["MasteryRaw"] * 100).round(1)
            st.dataframe(weak_df.drop(columns=["MasteryRaw"]), use_container_width=True)
        else:
            st.success("No significant weak topics detected.")

        st.write("#### AI Content Recommendations")
        rec_df = recommend_content(student, n=5)
        st.dataframe(rec_df, use_container_width=True)

# ----------------------------
# Tab 3: Student Dashboard
# ----------------------------
with tabs[2]:
    st.subheader("Student Dashboard")
    if not filtered_students:
        st.warning("No students available.")
    else:
        student_names = {s["name"]: s for s in filtered_students}
        chosen_name = st.selectbox("Choose Profile", list(student_names.keys()), key="student_view")
        student = student_names[chosen_name]

        mdf = student_mastery_df(student)
        subject_avg = mdf.groupby("subject", as_index=False)["mastery"].mean()
        fig = px.pie(subject_avg, names="subject", values="mastery", title="Mastery Share by Subject")
        st.plotly_chart(fig, use_container_width=True)

        st.write("#### Personalized Learning Path (AI)")
        path_df = personalized_path(student)
        st.dataframe(path_df, use_container_width=True)

# ----------------------------
# Tab 4: Skill Graph
# ----------------------------
with tabs[3]:
    st.subheader("Skill Graph & Dependency View")
    subj = st.selectbox("Select Subject", SUBJECTS)
    st.plotly_chart(plot_skill_graph(subj), use_container_width=True)

# ----------------------------
# Tab 5: Assignment & Quiz
# ----------------------------
with tabs[4]:
    st.subheader("Assignment Generation + Quiz")
    colA, colB, colC = st.columns(3)
    with colA:
        cls = st.selectbox("Class", school_classes, key="assign_class")
    with colB:
        subj = st.selectbox("Subject", SUBJECTS, key="assign_subject")
    with colC:
        n_q = st.slider("Questions", 3, 15, 5)

    if st.button("Generate Assignment"):
        assign_df = generate_assignment(cls, subj, n_q)
        st.session_state.assignments.append({
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "class": cls,
            "subject": subj,
            "questions": assign_df.to_dict(orient="records")
        })
        st.success("Assignment generated.")
        st.dataframe(assign_df, use_container_width=True)

    st.write("#### Recent Assignments")
    if st.session_state.assignments:
        recent = pd.DataFrame([{
            "created_at": a["created_at"],
            "class": a["class"],
            "subject": a["subject"],
            "num_questions": len(a["questions"])
        } for a in st.session_state.assignments]).sort_values("created_at", ascending=False)
        st.dataframe(recent, use_container_width=True)
    else:
        st.info("No assignments generated yet.")

# ----------------------------
# Tab 6: Parent Reports
# ----------------------------
with tabs[5]:
    st.subheader("Parent Progress Reports")
    if not filtered_students:
        st.warning("No students found.")
    else:
        student_map = {f"{s['name']} ({s['student_id']})": s for s in filtered_students}
        picked = st.selectbox("Select Student for Parent Report", list(student_map.keys()), key="parent_student")
        student = student_map[picked]
        report_text = parent_report(student)

        st.text_area("Report Preview", report_text, height=320)
        st.download_button(
            "Download Report",
            data=report_text,
            file_name=f"parent_report_{student['student_id']}.txt",
            mime="text/plain"
        )

st.markdown("---")
st.caption("Demo AI logic uses heuristic scoring and recommendations (no external API key needed).")