# TravelOps AI — Day 1 Scaffold

Autonomous AI operations platform for airline disruption management. This is the working
Day 1 build: all four services scaffolded, three of them running and verified end-to-end
(ingestion-service ↔ ai-core ↔ frontend). ops-backend is fully written but needs Mongo +
Maven on your machine to run (this sandbox couldn't reach Maven Central to build/test it).

See `shared/SCHEMA.md` for the data contracts every service follows — read that first if
you're touching more than one service.

## Services

| Service | Stack | Port | Status |
|---|---|---|---|
| `ingestion-service` | Node/Express | 4001 | ✅ built + tested |
| `ai-core` | Python/FastAPI | 4002 | ✅ built + tested (real trained model; LLM agents work with either Ollama or Groq — see below) |
| `ops-backend` | Spring Boot | 8080 | ✅ written, untested (needs Maven+Mongo locally) |
| `frontend` | Angular 18 | 4200 | ✅ built + tested |

## Quick start (Day 1 loop — no Mongo/Java needed yet)

This gets you the live dashboard: simulate a disruption, watch it get risk-scored by
ai-core in real time, drill into the AI's reasoning.

```bash
# Terminal 1 — ingestion-service
cd ingestion-service
npm install
npm start                     # http://localhost:4001

# Terminal 2 — ai-core
cd ai-core
pip install -r requirements.txt
# LLM agents are optional — omit any of this and they run stubbed. Pick ONE:
#   Local (Ollama):  ollama pull qwen2.5:7b   (LLM_PROVIDER=ollama is the default, nothing else to set)
#   Cloud (Groq):     export LLM_PROVIDER=groq && export GROQ_API_KEY=gsk_...
# See "Local vs cloud LLM" below for the trade-offs.
uvicorn app.main:app --port 4002 --reload

# Terminal 3 — frontend
cd frontend
npm install                   # already run once during scaffolding
npm start                     # http://localhost:4200
```

Open http://localhost:4200. Click **"Simulate Disruption"** (optionally type a flight ID
like `AI103` — see `ingestion-service/mockData/flights.json` for valid ones) or
**"⛈ Storm Day"** to flood the dashboard with correlated disruptions. Click any row to see
the AI's real reasoning trace (already live — not mocked) in the drill-down panel.

## Local vs. cloud LLM — same code, one env var

`ai-core/app/llm_client.py` supports two backends behind one interface (`chat_with_tools`
/ `simple_chat`); `agents.py` never knows or cares which one is active. Switch with:

```bash
export LLM_PROVIDER=ollama   # default — nothing else to set besides pulling a model
export LLM_PROVIDER=groq     # + export GROQ_API_KEY=*****
```

Both serve genuinely open-weight models (Llama, Qwen, etc.) — this is a "where does it
run" choice, not "paid vs. open."

| | Ollama (local) | Groq (cloud, free tier) |
|---|---|---|
| Cost | Free, unlimited | Free, rate-limited |
| Setup | `ollama pull qwen2.5:7b` (~4.7GB download) | API key from console.groq.com, no card |
| Speed | ~10-20 tok/s on a 16GB Apple Silicon Mac | ~300-800 tok/s |
| RAM/machine cost | ~5.5GB while a 7B model is loaded — tight alongside the rest of this stack on a 16GB machine, see note below | ~0 (runs on their hardware) |
| Rate limits | None | 30 req/min; ~1,000 req/day on 70B-class models, ~14,400/day on 8B — see note below |
| Needs internet | No | Yes |

**Recommendation: develop on Ollama, demo on Groq.** Iterating on prompts is nicer
free of rate limits; but on a 16GB machine running the full stack (Angular, Spring Boot,
Node, Python, Mongo) simultaneously, a loaded 7B model pushes total memory into the
13–17GB range — workable, but not comfortable, and the Air's fanless design means
sustained load (e.g. Storm Day firing a burst of LLM calls) can thermally throttle
partway through. Groq sidesteps both the memory pressure and gives headroom for screen
recording / other apps during the actual judged demo.

**One thing to design around either way**: Storm Day fires 30-50 disruptions in ~90
seconds, each triggering 2-3 LLM calls — that's 60-150 calls in two minutes against
Groq's 30 req/min cap (Ollama has no such cap, but the same burst will queue up locally
and take a while to drain at ~15 tok/s). Neither backend is built yet to only run the
full LLM pipeline on the top-N incidents by severity during a storm and let the rest
sit on the deterministic risk score alone — that's on the Day 3 list below, and doubles
as good product design (matches the "auto-resolve only what's confident" story), not
just a rate-limit workaround.

## Full stack (once you start Day 2 — persistence + real orchestration)

```bash
# Terminal 4 — Mongo + Redis
docker compose up -d

# Terminal 5 — ops-backend
cd ops-backend
mvn spring-boot:run           # http://localhost:8080
```

Then in `ingestion-service`, set `OPS_BACKEND_URL=http://localhost:8080/api/events` before
starting it, so every event also gets forwarded to ops-backend for persistence. Switch
`frontend/src/environments/environment.ts` → `useOpsBackend: true` once you wire the
dashboard to read from `/api/incidents` instead of polling ingestion-service directly.

## What's real vs stubbed right now

- **Real, trained on real data**: `ai-core/app/route_risk_model.py` is a RandomForest
  classifier trained on the actual US DOT/BTS "Airline Delay Cause" dataset
  (2016–2018 train, 2019 held-out test — see `ai-core/training/`). 42% accuracy on 4
  balanced classes (25% random baseline) — reported honestly, not oversold. It's blended
  with the observed-event heuristic (`ai-core/app/risk_model.py`) in `PrioritizationAgent`:
  70% observed severity + 30% historical route propensity. See `/model/metrics` for the
  full precision/recall/F1/confusion-matrix breakdown — that's your "Model Performance"
  panel data source when you build it into the frontend.
- **Real, out-of-domain and honest about it**: the trained model is US carriers/airports;
  the live event simulator uses Indian carriers/airports. Unseen carrier/airport codes
  fall back to the model's learned "OTHER airport" baseline rather than crashing or
  faking a number — and the reasoning trace says so explicitly. Worth mentioning to
  judges proactively rather than waiting for the question.
- **Real LLM tool-calling, fully open-weight, switchable between local and cloud —
  needs one of the two backends actually reachable to activate**: `ResolutionAgent` and
  `VendorAgent` (`ai-core/app/agents.py`) call an open-weight model (Ollama locally by
  default, or Groq's free cloud tier — flip with `LLM_PROVIDER`, see above) with real
  tool definitions (`ai-core/app/tools.py`) that query live ingestion-service data — no
  invented flight numbers or hotel names, the model can only recommend what's actually
  in the mock schedule/vendor directory. `CommunicationAgent` is a plain (no-tool)
  generation call chained with ResolutionAgent's output as context. Both providers'
  tool-calling loops are mock-tested against their real client libraries' response
  shapes (including a full round-trip through the real `search_alternate_itineraries`
  tool hitting live ingestion-service data) — but **neither has been tested against a
  real running Ollama server or a real Groq API key**, since this sandbox can reach
  neither. Without either configured, all three agents cleanly fall back to a
  clearly-labeled stub instead of erroring, and the fallback message tells you exactly
  which provider/config is missing.
- **Still stubbed**: ops-backend persistence hasn't been exercised against a running
  Mongo yet; the frontend still polls ingestion-service directly rather than reading
  `/api/incidents` from ops-backend.

## Day 3 priorities

1. Run `ai-core` with either backend actually live (Ollama running locally, or a real
   `GROQ_API_KEY`) and sanity-check the three LLM agents' actual output quality — the
   prompts are a first draft, expect to iterate.
2. Add Storm Day's severity-based LLM call budgeting (see "Local vs. cloud LLM" above) —
   needed for both the Groq rate limit and Ollama's local throughput either way.
3. Get ops-backend running against local Mongo; switch the frontend to read
   `/api/incidents` from it instead of polling ingestion-service directly, so incidents
   persist and the full agent trace (not just the risk score) reaches the dashboard.
4. Build the WebSocket-driven live dashboard update and the "AI Reasoning" drill-down
   panel showing the full 5-agent trace (frontend already has a simpler version of this
   for the risk score alone — extend it).
5. Add the RAG ops-assistant chat panel.
6. Build "Storm Day" scale-demo polish + the Model Performance panel using `/model/metrics`.
