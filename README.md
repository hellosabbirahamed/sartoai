# 🧵 StitchSpec AI

Chat with an AI pattern maker and download a crewneck T-shirt pattern (SVG, A4 tiled PDF, DXF).

**How it works:** A free LLM (Groq or Gemini, no credit card) gathers and sanity-checks measurements, then calls the `generate_tshirt_pattern` tool.
A deterministic Python engine (shapely + reportlab + ezdxf) computes all curves. The LLM never draws geometry, so a small free model can't produce a broken pattern.

```
app.py                 Streamlit UI + tool-calling loop (OpenAI-compatible API)
system_prompt.md       StitchSpec AI persona and rules (edit freely)
stitchspec/engine.py   validation, Bezier drafting, seam allowances, layout
stitchspec/export.py   SVG / tiled A4 PDF / DXF writers
stitchspec/tool.py     tool JSON schema + runner
tests/                 pytest suite (runs in GitHub Actions)
```

## Get a free AI key (no credit card)
- **Groq (default):** sign up at https://console.groq.com, open **API Keys**, click **Create API Key**. Model: `llama-3.3-70b-versatile`.
- **Google Gemini (backup):** create a key at https://aistudio.google.com/apikey and pick *Google Gemini* in the sidebar.
- **Ollama (offline):** install Ollama, run `ollama pull llama3.1`, pick *Custom / Ollama* in the sidebar. Local only.

Free tiers have rate limits. If you hit one, wait a minute or switch provider. Free models are smaller than Claude,
so if one misunderstands you, just repeat or rephrase. The engine validates every measurement anyway.

## Run locally
```bash
pip install -r requirements.txt
export GROQ_API_KEY=gsk_...              # or paste the key in the sidebar
streamlit run app.py
pytest -q
```

## Push to GitHub
```bash
git init && git add . && git commit -m "StitchSpec AI"
git branch -M main
git remote add origin https://github.com/<you>/stitchspec-ai.git
git push -u origin main
```

## Deploy free on Streamlit Community Cloud
1. Go to https://share.streamlit.io and choose **New app**, then pick this repo, branch `main`, file `app.py`.
2. Under **Advanced settings > Secrets** add: `GROQ_API_KEY = "gsk_..."` (or `GEMINI_API_KEY`)
3. Deploy.

> A public app shares your free quota with every visitor. Keep it private, or let visitors paste their own key in the sidebar.

## Drafting notes
- Dimensions are finished garment measurements in cm. Cut line = stitch line + seam allowance (hem uses the hem allowance, folds have none).
- Sleeve cap height is solved so the cap equals the armhole length plus ease (0.5 to 1.5 cm depending on stretch).
- Neckband is cut shorter than the neck opening by 5 to 25% depending on fabric stretch.
- Always print the PDF at 100% and check the 10 x 10 cm calibration square on the cover page.
