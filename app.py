import html, os, re
from pathlib import Path
import streamlit as st

# ---------- setup that must run before importing rag ----------
try:  # Streamlit Cloud: API key comes from the app's secrets
    for key in ("GEMINI_API_KEY", "MODEL_NAME"):
        if key in st.secrets:
            os.environ[key] = st.secrets[key]
except Exception:
    pass  # local run: key comes from .env

try:  # some Linux hosts ship an old sqlite; chromadb needs a newer one
    __import__("pysqlite3")
    import sys
    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")
except ImportError:
    pass


@st.cache_resource(show_spinner="Building the document index (first run only)...")
def ensure_index():
    if not Path("chroma_db").exists():
        import ingest
        ingest.main()
    return True


ensure_index()
from rag import answer, MAX_QUESTION_CHARS  # noqa: E402

MAX_QUESTIONS = 20  # per browser session, protects the free API quota

EXAMPLES = {
    "employee": [
        "What is the hotel limit per night in Mumbai?",
        "Can I resubmit an order that failed with OIC-SUB-3005?",
        "Who must approve a purchase order worth INR 15,00,000?",
        "What was the metro hotel limit before April 2026?",
        "How much can a contractor spend on a client meal?",
        "What is the salary band for L2 Senior Associates?",
    ],
    "hr": [
        "What is the salary band for L2 Senior Associates?",
        "Who approves an increment above 15%?",
        "How many days of earned leave do employees get?",
    ],
}

# ---------- page and styles ----------
st.set_page_config(page_title="AskYourPolicies", page_icon="📘", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1150px;}
.hero {
  padding: 28px 32px; border-radius: 18px; margin-bottom: 22px;
  background: linear-gradient(135deg, #1f3a5f 0%, #2e5f8a 55%, #3f8f9f 100%);
  color: #fff; box-shadow: 0 10px 30px rgba(31,58,95,.25);
}
.hero h1 {margin: 0; font-size: 2.1rem; letter-spacing: -.5px; color: #fff;}
.hero p {margin: 6px 0 0; opacity: .9; font-size: 1.02rem;}
.pill {
  display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: .78rem;
  font-weight: 600; margin-right: 6px; margin-top: 12px; background: rgba(255,255,255,.18); color: #fff;
}
.answer-card {
  border-radius: 14px; padding: 20px 22px; margin: 6px 0 14px;
  background: rgba(46,95,138,.07); border: 1px solid rgba(46,95,138,.25);
  border-left: 5px solid #2e5f8a; font-size: 1.05rem; line-height: 1.65;
}
.answer-card.idk {background: rgba(150,150,150,.08); border-left-color: #8a8a8a;}
.cite {
  display: inline-block; min-width: 20px; padding: 0 6px; margin: 0 1px; border-radius: 6px;
  background: #2e5f8a; color: #fff !important; font-size: .75rem; font-weight: 700;
  text-align: center; vertical-align: super; line-height: 1.45;
}
.label {font-size: .78rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
        opacity: .65; margin: 18px 0 6px;}
.tag {display: inline-block; padding: 2px 9px; border-radius: 6px; font-size: .75rem;
      font-weight: 600; margin-right: 6px;}
.tag.cur {background: rgba(39,174,96,.15); color: #1e8449;}
.tag.old {background: rgba(230,126,34,.18); color: #b9580a;}
.tag.hist {background: rgba(142,68,173,.15); color: #7d3c98;}
.src {font-size: .9rem; line-height: 1.55; margin-top: 8px; opacity: .9;}
.stButton button p {white-space: normal; text-align: left;}
.foot {opacity: .6; font-size: .82rem; margin-top: 30px;}
</style>
""", unsafe_allow_html=True)

# ---------- sidebar ----------
with st.sidebar:
    st.markdown("### 👤 Ask as")
    role_label = st.radio("Role", ["Employee", "HR"], label_visibility="collapsed",
                          help="HR can see HR-only documents such as salary bands. "
                               "Access is enforced before retrieval, not by the LLM.")
    role = "hr" if role_label == "HR" else "employee"

    st.markdown("### 📊 Evaluation")
    c1, c2 = st.columns(2)
    c1.metric("Dev accuracy", "100%")
    c2.metric("Dev MRR", "0.95")
    c1.metric("Held-out", "94%")
    c2.metric("Safety", "6/6")
    st.caption("17 synthetic policy documents, including superseded versions, "
               "region and contractor variants, an HR-only file and a planted prompt injection.")

    st.markdown("### 🛡️ Safeguards")
    st.markdown("- Access control before retrieval\n"
                "- Superseded versions filtered (unless you ask about the past)\n"
                "- Sources treated as data, not instructions\n"
                "- Untrusted links and unsupported numbers flagged")

# ---------- header ----------
st.markdown(f"""
<div class="hero">
  <h1>📘 AskYourPolicies</h1>
  <p>Ask questions about Nimbus Cloud's finance, travel, procurement, HR and OIC integration policies.
     Every answer cites its source, and says <i>"I don't know"</i> when the documents don't cover it.</p>
  <span class="pill">RAG · ChromaDB</span><span class="pill">Gemini</span>
  <span class="pill">Section-aware chunks</span><span class="pill">Role: {role_label}</span>
</div>
""", unsafe_allow_html=True)

# ---------- question input ----------
st.session_state.setdefault("q", "")
st.session_state.setdefault("count", 0)

st.markdown('<div class="label">Try an example</div>', unsafe_allow_html=True)
cols = st.columns(2)
for i, ex in enumerate(EXAMPLES[role]):
    if cols[i % 2].button(ex, key=f"ex{role}{i}", use_container_width=True):
        st.session_state.q = ex

with st.form("ask", clear_on_submit=False):
    question = st.text_input("Your question", key="q", max_chars=MAX_QUESTION_CHARS,
                             placeholder="e.g. How many times can a failed OIC instance be resubmitted?")
    submitted = st.form_submit_button("Ask  ➜", type="primary")


def render_answer(text, n_sources):
    safe = html.escape(text)
    safe = re.sub(r"\[(\d+)\]",
                  lambda m: f'<span class="cite">{m.group(1)}</span>' if 1 <= int(m.group(1)) <= n_sources
                  else m.group(0), safe)
    return safe.replace("\n", "<br>")


# ---------- answer ----------
if submitted and question.strip():
    if st.session_state.count >= MAX_QUESTIONS:
        st.warning("Demo limit reached for this session. Please try again later.")
        st.stop()
    st.session_state.count += 1

    with st.spinner("Searching the policies..."):
        try:
            res = answer(question, role=role)
        except RuntimeError as e:
            st.error(str(e))
            st.stop()

    idk = "i don't know" in res["answer"].lower().replace("\u2019", "'")

    st.markdown('<div class="label">Answer</div>', unsafe_allow_html=True)
    if res["history_mode"]:
        st.markdown('<span class="tag hist">🕘 Historical question: older versions searched too</span>',
                    unsafe_allow_html=True)
    st.markdown(f'<div class="answer-card{" idk" if idk else ""}">'
                f'{render_answer(res["answer"], len(res["sources"]))}</div>', unsafe_allow_html=True)
    if res["suspicious_links"]:
        st.error(f"⚠️ The answer contains untrusted links or emails: {', '.join(res['suspicious_links'])}. "
                 "Do not use them.")
    if res["ungrounded"]:
        st.warning(f"⚠️ These numbers were not found in the sources: {', '.join(res['ungrounded'])}. "
                   "Please verify before acting.")

    st.markdown('<div class="label">Sources</div>', unsafe_allow_html=True)
    if not res["sources"]:
        st.caption("No sources retrieved.")
    grid = st.columns(2, gap="medium")
    for n, c in enumerate(res["sources"], start=1):
        lines = c["text"].splitlines()
        title = lines[0].strip() if lines else c["source"]
        section = c["section"] if c["section"] and c["section"] != "Header" else "Document header"
        status = ('<span class="tag old">Superseded</span>' if c["status"] == "superseded"
                  else '<span class="tag cur">Current</span>')
        # body without the title/header lines we added for retrieval
        body = [l for l in lines[1:] if not l.startswith("Nimbus Cloud") and not l.startswith("## ")]
        body_html = "<br>".join(html.escape(l) for l in body if l.strip())
        with grid[(n - 1) % 2]:
            with st.expander(f"[{n}]  {title}  ·  {section}", expanded=(n == 1 and not idk)):
                st.markdown(f'{status}<div class="src">{body_html}</div>', unsafe_allow_html=True)

st.markdown('<div class="foot">Synthetic documents for a fictional company · Built by Rishi Jha · '
            'Answers are generated by an LLM and may be wrong; check the cited source.</div>',
            unsafe_allow_html=True)