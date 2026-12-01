# Autonomous AI War Room: India Launch Simulator

A standalone, local-first startup and product simulator for the Indian market. It needs no API keys,
`.env` file, Ollama server, or external LLM. Four deterministic specialist
workflows create an India-focused competitor brief, a locally generated product
concept image, INR unit economics and three-year projections, a regulatory and
operational risk review, and a Bharat Reach & Viral Growth Playbook.

## Run on Windows

Python 3.13 is tested; the declared packages target Python 3.10 and newer:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Enter an idea or click a quick-launch chip to run a complete simulation. Retail
price and unit economics are modeled in rupees; quarterly financial charts use
₹ lakhs and the market sizing view uses ₹ crores. GST, market size, pricing, and
projections are directional assumptions, not financial or tax advice. Verify
competitors, live prices, demand, GST classification, compliance, and supplier
quotes before making business decisions.

The report and locally rendered Pillow concept card are saved to:

- `outputs/product_mockup.png`
- `outputs/startup_war_room_report.pdf`

The app attempts a short, unauthenticated DuckDuckGo search with India-focused
terms. If there is no internet connection or the search service is unavailable,
the market brief uses clearly labeled offline Indian category benchmarks.
Search, the simulation, image, financial projections, risk audit, and PDF
generation all work without LLM/API credentials.
