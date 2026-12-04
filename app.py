import json
import os
import uuid
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

NOTES_FILE = "notes.json"
MODELS = {
    "OpenAI GPT-OSS 120B (best quality)": "openai/gpt-oss-120b",
    "OpenAI GPT-OSS 20B (fastest)": "openai/gpt-oss-20b",
}

AI_ACTIONS = {
    "📝 Summarize": "Summarize these notes in 5-7 short bullet points.",
    "✨ Improve writing": "Rewrite these notes with better grammar, clarity and structure. Keep the original meaning and do not add new facts.",
    "🔑 Key points": "Extract the key points, important terms and definitions from these notes.",
    "🃏 Flashcards": "Create 8 flashcards from these notes in the format: Q: ... / A: ...",
    "❓ Quiz (MCQ)": "Create 5 multiple choice questions from these notes with 4 options each. Give the correct answers at the end.",
    "🇮🇳 Translate to Hindi": "Translate these notes into simple Hindi.",
}

SYSTEM = (
    "You are a helpful note-taking assistant for students. "
    "Use only the information in the notes. Do not invent facts. Use markdown."
)


def get_api_key():
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY")


def load_notes():
    if os.path.exists(NOTES_FILE):
        try:
            with open(NOTES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_notes(notes):
    with open(NOTES_FILE, "w", encoding="utf-8") as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)


def stream_ai(client, model, instruction, text):
    stream = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"{instruction}\n\nNOTES:\n{text[:12000]}"},
        ],
        temperature=0.3,
        stream=True,
    )
    for chunk in stream:
        d = chunk.choices[0].delta.content
        if d:
            yield d


st.set_page_config(page_title="AI Smart Notepad", page_icon="🗒️", layout="wide")
st.title("🗒️ AI Smart Notepad")
st.caption("Write notes and let AI summarize, improve and quiz you.")

if "notes" not in st.session_state:
    st.session_state.notes = load_notes()
if "current" not in st.session_state:
    st.session_state.current = None

notes = st.session_state.notes

# ---------------- Sidebar ----------------
with st.sidebar:
    st.header("Settings")
    api_key = get_api_key() or st.text_input("Groq API key", type="password")
    model_label = st.selectbox("Model", list(MODELS.keys()))

    st.divider()
    st.header("My Notes")
    if st.button("➕ New note", use_container_width=True):
        st.session_state.current = None
        st.rerun()

    search = st.text_input("🔍 Search notes")
    for n in sorted(notes, key=lambda x: x["updated"], reverse=True):
        if search.lower() in (n["title"] + n["content"]).lower():
            if st.button(f"📄 {n['title'] or 'Untitled'}", key=n["id"], use_container_width=True):
                st.session_state.current = n["id"]
                st.rerun()

    st.divider()
    st.download_button(
        "⬇️ Backup all notes",
        json.dumps(notes, ensure_ascii=False, indent=2),
        file_name="notes_backup.json",
        use_container_width=True,
    )
    backup = st.file_uploader("Restore backup", type=["json"])
    if backup is not None and st.button("Restore now", use_container_width=True):
        try:
            st.session_state.notes = json.load(backup)
            save_notes(st.session_state.notes)
            st.rerun()
        except Exception:
            st.error("Invalid backup file.")

# ---------------- Editor ----------------
current = next((n for n in notes if n["id"] == st.session_state.current), None)

title = st.text_input("Title", value=current["title"] if current else "", key=f"title_{st.session_state.current}")
content = st.text_area(
    "Write your note here...",
    value=current["content"] if current else "",
    height=300,
    key=f"content_{st.session_state.current}",
)

c1, c2, c3 = st.columns([1, 1, 4])
with c1:
    if st.button("💾 Save", type="primary"):
        if not (title.strip() or content.strip()):
            st.warning("Note is empty.")
        else:
            now = datetime.now().strftime("%Y-%m-%d %H:%M")
            if current:
                current.update(title=title, content=content, updated=now)
            else:
                new = {"id": str(uuid.uuid4()), "title": title, "content": content, "updated": now}
                notes.append(new)
                st.session_state.current = new["id"]
            save_notes(notes)
            st.success("Saved!")
            st.rerun()
with c2:
    if current and st.button("🗑️ Delete"):
        st.session_state.notes = [n for n in notes if n["id"] != current["id"]]
        save_notes(st.session_state.notes)
        st.session_state.current = None
        st.rerun()

st.caption(f"{len(content.split())} words")

# ---------------- AI tools ----------------
st.divider()
st.subheader("🤖 AI Tools")
action = st.selectbox("Choose an action", list(AI_ACTIONS.keys()))

if st.button("Run AI"):
    if not api_key:
        st.error("Please add your Groq API key in the sidebar.")
    elif len(content.strip()) < 20:
        st.warning("Write a little more in your note first.")
    else:
        try:
            client = Groq(api_key=api_key)
            with st.spinner("Thinking..."):
                st.write_stream(stream_ai(client, MODELS[model_label], AI_ACTIONS[action], content))
        except Exception as e:
            st.error(f"Something went wrong: {e}")
