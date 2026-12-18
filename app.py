"""StitchSpec AI: chat with a FREE LLM (Groq, Gemini, Ollama...) and download a T-shirt pattern."""
import base64
import json
import os
from pathlib import Path

import openai
import streamlit as st

from stitchspec.tool import TOOL, run_tool

st.set_page_config(page_title="StitchSpec AI", page_icon="🧵", layout="wide")

SYSTEM_PROMPT = (Path(__file__).parent / "system_prompt.md").read_text(encoding="utf-8")
GREETING = (
    "Hi, I'm **StitchSpec AI**. Tell me a size (XS to XXL) and fit (slim, regular, oversized), your fabric "
    "(stretchy jersey or rigid cotton), and the export you want (SVG preview, A4 tiled PDF, or DXF). "
    "Or give me exact measurements in cm or inches."
)
PROVIDERS = {
    "Groq (free, recommended)": dict(
        base_url="https://api.groq.com/openai/v1", model="llama-3.3-70b-versatile", env="GROQ_API_KEY",
        help="Free key, no credit card: console.groq.com/keys"),
    "Google Gemini (free)": dict(
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/", model="gemini-flash-latest",
        env="GEMINI_API_KEY", help="Free key, no credit card: aistudio.google.com/apikey"),
    "Custom / Ollama (your own PC)": dict(
        base_url="http://localhost:11434/v1", model="llama3.1", env="LLM_API_KEY",
        help="Any OpenAI-compatible server. Ollama is free and runs locally (not on Streamlit Cloud)."),
}
TOOLS = [{"type": "function", "function": {"name": TOOL["name"], "description": TOOL["description"],
                                           "parameters": TOOL["input_schema"]}}]

ss = st.session_state
ss.setdefault("chat", [("assistant", GREETING)])   # what the user sees
ss.setdefault("api", [])                           # what the model sees (OpenAI message format)
ss.setdefault("pattern", None)                     # latest generated files


def secret(name: str, default: str = "") -> str:
    if os.getenv(name):
        return os.environ[name]
    try:
        return st.secrets[name]
    except Exception:
        return default


with st.sidebar:
    st.title("🧵 StitchSpec AI")
    name = st.selectbox("Free AI provider", list(PROVIDERS))
    prov = PROVIDERS[name]
    custom = name.startswith("Custom")
    key = secret(prov["env"]) or secret("LLM_API_KEY") or st.text_input("API key", type="password")
    key = key or ("not-needed" if custom else "")
    base_url = st.text_input("Base URL", prov["base_url"]) if custom else prov["base_url"]
    model = st.text_input("Model", prov["model"], key=f"model_{name}")
    st.caption(prov["help"])
    if st.button("New pattern / reset chat"):
        for k in ("chat", "api", "pattern"):
            ss.pop(k, None)
        st.rerun()
    st.caption("Geometry is computed by a deterministic engine, never by the AI. "
               "The AI only gathers and validates measurements, then calls the pattern tool.")


def call_llm(client: openai.OpenAI):
    for attempt in range(3):
        try:
            return client.chat.completions.create(
                model=model, temperature=0.2, max_tokens=1500, tools=TOOLS, tool_choice="auto",
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, *ss.api])
        except openai.BadRequestError as e:
            if "tool_use_failed" in str(e) and attempt < 2:   # small models sometimes botch a call: retry
                continue
            raise


def run_agent(client: openai.OpenAI) -> None:
    for _ in range(6):                             # safety cap on tool round-trips
        msg = call_llm(client).choices[0].message
        entry = {"role": "assistant", "content": msg.content or (None if msg.tool_calls else "")}
        if msg.tool_calls:
            entry["tool_calls"] = []
            for tc in msg.tool_calls:
                d = {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"}}
                extra = (tc.model_extra or {}).get("extra_content")   # Gemini needs this echoed back
                if extra:
                    d["extra_content"] = extra
                entry["tool_calls"].append(d)
        ss.api.append(entry)
        if msg.content and msg.content.strip():
            ss.chat.append(("assistant", msg.content))
        if not msg.tool_calls:
            return
        for tc in entry["tool_calls"]:
            files = {}
            try:
                if tc["function"]["name"] != TOOL["name"]:
                    raise ValueError(f"unknown tool {tc['function']['name']}")
                summary, files = run_tool(json.loads(tc["function"]["arguments"]))
            except (ValueError, TypeError) as e:   # bad JSON etc: tell the model so it can retry
                summary = {"status": "error", "errors": [f"Invalid tool call: {e}. Call the tool again with valid JSON."]}
            if files:
                ss.pattern = {"files": files, "summary": summary}
            ss.api.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(summary)})


if prompt := st.chat_input("e.g. Size M regular fit, cotton jersey, give me an A4 PDF"):
    if not key:
        st.warning(f"Paste a free API key in the sidebar first. {prov['help']}")
    else:
        n_api, n_chat = len(ss.api), len(ss.chat)
        ss.chat.append(("user", prompt))
        ss.api.append({"role": "user", "content": prompt})
        try:
            with st.spinner("Drafting..."):
                run_agent(openai.OpenAI(api_key=key, base_url=base_url))
        except openai.APIError as e:               # roll back so the history stays valid
            del ss.api[n_api:], ss.chat[n_chat:]
            if isinstance(e, openai.RateLimitError):
                st.error("Free-tier rate limit reached. Wait about a minute and send your message again.")
            elif isinstance(e, openai.AuthenticationError):
                st.error("The provider rejected your API key. Check that you copied it fully.")
            else:
                st.error(f"AI provider error: {e}")

left, right = st.columns([5, 6], gap="large")
with left:
    for role, text in ss.chat:
        with st.chat_message(role):
            st.markdown(text)

with right:
    pat = ss.pattern
    if not pat:
        st.info("Your pattern preview and downloads will appear here once you confirm the measurements.")
    else:
        f, info = pat["files"], pat["summary"]
        b64 = base64.b64encode(f["svg"].encode()).decode()
        st.markdown(f'<img src="data:image/svg+xml;base64,{b64}" '
                    'style="width:100%;background:#fff;border:1px solid #ddd;border-radius:8px">',
                    unsafe_allow_html=True)
        for w in info["warnings"]:
            st.warning(w)
        d = info["derived"]
        st.caption(f"Armhole depth {d['armhole_depth_cm']} cm | sleeve cap height {d['sleeve_cap_height_cm']} cm | "
                   f"neck opening {d['neck_opening_cm']} cm | neckband {d['neckband_stitched_length_cm']} cm")
        cols = st.columns(3)
        cols[0].download_button("⬇ SVG", f["svg"], "tshirt_pattern.svg", "image/svg+xml")
        if "pdf" in f:
            cols[1].download_button(f"⬇ A4 PDF ({info['pdf_pages']} pages)", f["pdf"], "tshirt_pattern_a4.pdf", "application/pdf")
        if "dxf" in f:
            cols[2].download_button("⬇ DXF", f["dxf"], "tshirt_pattern.dxf", "application/dxf")
