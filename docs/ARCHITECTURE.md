# ChemVision AI: Architecture

## 1. Overview

```
┌──────────────────────────── Browser (React 19 SPA) ────────────────────────────┐
│ i18n ko/vi/en · zustand session · R3F 3D viewers · SVG reaction animation       │
│ features/: periodic-table, atom-viewer, molecule-viewer, mole-calculator,       │
│ reaction-explorer, ai-tutor, practice, classroom, teacher-dashboard, admin      │
└───────────────────────────────┬─────────────────────────────────────────────────┘
                                │ JSON over HTTPS (/api/v1, JWT bearer)
┌───────────────────────────────▼─────────────────────────────────────────────────┐
│ FastAPI                                                                          │
│  api/v1 ── auth · library · chemistry · ai · teacher · classrooms                │
│  core   ── config · database · security (JWT, bcrypt, RBAC, rate limit, audit)   │
│  services/                                                                       │
│   chemistry/  formula parser → engine (Decimal) → equation (SymPy nullspace)     │
│   ai/         nlp (lang/intent/entities) → retrieval → engine → provider/offline │
│               → pydantic validation → repair or fallback                         │
│   learning/   grading · progress · recommendations · analytics · export          │
│  repositories/datasets.py ── cached JSON datasets                                │
│  prompts/registry.py ── versioned prompts (seeded into ai_prompt_versions)       │
└───────────────┬───────────────────────────────────────┬─────────────────────────┘
                │ SQLAlchemy 2 (SQLite / PostgreSQL)      │ httpx
        ┌───────▼────────┐                       ┌───────▼────────┐
        │ Database        │                       │ OpenAI / Gemini │ (optional)
        └────────────────┘                       └────────────────┘
```

## 2. Design principles

1. **Engine for numbers, AI for language.** `tutor.answer` sends every numerical or reaction question to the Chemistry Engine first. The LLM receives the engine result as context and has to restate it. Any calculation the LLM writes itself is ignored.
2. **Verified fallback.** If no provider is configured, the provider fails, or the output fails validation twice (first attempt plus one repair retry), the user gets an offline answer built only from the curated knowledge base and the engine.
3. **Honest uncertainty.** Topics outside the engine's verified scope, such as pH, are not computed. The answer flags its uncertainty instead.
4. **Balanced is not the same as feasible.** The balancer always states that a balanced equation only shows conservation of atoms. Reactions that appear in the curated library are marked "chemically verified".
5. **Same data everywhere.** The frontend, the engine and the AI all read one set of `datasets/`.

## 3. Tutor request flow

1. **NLP.** `nlp.normalize` converts Unicode subscripts. `nlp.analyze` then detects language, intent, formulas, quantities and equations.
2. **Retrieval.** `KnowledgeRepository.retrieve` does lexical topic matching: word boundaries apply to non-Korean keywords, and keywords shorter than 2 characters are skipped.
3. **Engine.** `run_engine` computes the result: molar mass, mole/mass/particle conversions, concentration, balancing or stoichiometry.
4. **Answer generation:**
   - With a provider: the prompt (version A/B/C) and the context go to the LLM. The JSON reply is validated against `TutorAnswer`. One repair retry is allowed.
   - Offline: `offline_answer` builds the `TutorAnswer` from verified content.
5. **Persistence.** The answer is stored with its conversation, model, prompt version, token usage, latency and validation issues, which supports research logging.

## 4. Frontend structure

| Folder | Contents |
|---|---|
| `src/app` | Layout, i18n setup and lazy routes |
| `src/services/api.ts` | Fetch wrapper that refreshes tokens and normalises errors |
| `src/lib/chem.ts` | CPK colours, covalent radii, formula and scientific-notation formatting |
| `src/components/ui.tsx` | Shared UI: Formula, Equation, Sci, Markdown, Note, Stat, and so on |

Presentation mode (`?present=1`) hides the navigation chrome so teachers can project simulations.

## 5. Deployment

The `docker-compose.yml` stack has three services:

- `db`: PostgreSQL 16.
- `backend`: uvicorn, with Alembic migrations.
- `frontend`: nginx serving the built SPA, which reverse-proxies `/api` to the backend.
