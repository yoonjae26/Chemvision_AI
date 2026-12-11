# ChemVision AI

ChemVision AI is a multilingual (한국어 / Tiếng Việt / English) chemistry learning platform. It combines:

- interactive 3D visualisation of atoms and molecules;
- a deterministic **Chemistry Engine** for every number the app shows;
- an AI tutor;
- AI lesson and quiz generation for teachers;
- classroom analytics.

The core rule is **AI explains, the engine calculates**. The LLM never produces numeric results itself. Every calculation comes from exact decimal arithmetic over IUPAC atomic weights and is validated before it is shown.

| Area | What is included |
|---|---|
| Learning tools | Periodic table (118 elements, ko/vi/en names), Bohr and electron-shell atom viewer, 3D molecule viewer (PubChem 3D coordinates), mole calculator with particle simulation, reaction balancer and stoichiometry with an animated reaction |
| AI | Tutor chat (OpenAI / Gemini / offline verified mode), structured and schema-validated answers, prompt versions A/B/C, lesson and quiz generators, PDF/print export |
| Classroom | Roles (student, teacher, institution admin), classes with join codes, assignments, auto-grading, progress tracking, recommendations, class analytics and report |
| Research | AI evaluation set (32 items), engine accuracy benchmark, learning-gain analysis script, experiment design |

## Quick start (local)

**Requirements:** Python 3.11+ and Node 20+.

```bash
# 1) Backend: http://127.0.0.1:8000  (API docs at /docs)
cd backend
python -m venv .venv
.venv/Scripts/activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head              # optional: tables are also created on startup
uvicorn app.main:app --port 8000

# 2) Frontend: http://localhost:5173  (proxies /api to :8000)
cd frontend
npm install
npm run dev
```

The app works **without any API key**: the tutor answers from curated content and the Chemistry Engine. To use an LLM, copy `.env.example` to `backend/.env` and set `OPENAI_API_KEY` or `GEMINI_API_KEY`.

## Docker

```bash
cp .env.example .env         # set JWT_SECRET, optionally an AI key
docker compose up --build    # http://localhost:8080
```

This starts PostgreSQL, the FastAPI backend and an nginx-served frontend.

## Tests and evaluation

```bash
cd backend
.venv/Scripts/python -m pytest -q                         # 110 tests: engine, datasets, AI, API
.venv/Scripts/python ../research/evaluation/engine_accuracy.py
.venv/Scripts/python ../research/evaluation/ai_eval.py --offline
.venv/Scripts/python ../research/evaluation/ai_eval.py --prompts A B C   # needs an LLM key
python ../research/evaluation/learning_gain.py research/datasets/pilot_scores.csv   # after collecting pilot data
```

```bash
cd frontend
npm run build
```

## Repository layout

```
backend/    FastAPI app (api/, services/chemistry, services/ai, services/learning, models, prompts), tests, alembic
frontend/   React 19 + TypeScript + Vite + Tailwind v4 + React Three Fiber; i18n in src/locales/{ko,vi,en}
datasets/   elements, molecules, reactions, knowledge base, question bank (with SOURCES)
research/   evaluation scripts, datasets, results, experiment design
docs/       PRD, architecture, technical spec, API reference, Korean final report
docker/     Dockerfiles and nginx config
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): system design and data flow
- [docs/TECHNICAL_SPEC.md](docs/TECHNICAL_SPEC.md): engine, AI pipeline, data model, security
- [docs/API.md](docs/API.md): REST endpoints
- [docs/REPORT_KO.md](docs/REPORT_KO.md): 최종 보고서 (Korean final report)
- [research/experiment_design/EXPERIMENT_DESIGN.md](research/experiment_design/EXPERIMENT_DESIGN.md): pilot study design

## Data sources and licences

| Data | Source |
|---|---|
| Element properties | `mendeleev` (IUPAC / NIST-derived) |
| Molecule 3D coordinates | PubChem (public domain) |
| Explanations | Written for this project, with references to OpenStax Chemistry 2e (CC BY 4.0) |

Details are in `datasets/*/SOURCES.md`.
