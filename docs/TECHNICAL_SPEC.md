# ChemVision AI: Technical Specification

## 1. Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, pydantic v2 / pydantic-settings, SymPy, httpx, bcrypt, PyJWT |
| Database | SQLite (development); PostgreSQL 16 in Docker, with JSONB variants for JSON columns |
| Frontend | React 19, TypeScript (strict), Vite, Tailwind CSS v4, react-router 7, zustand, i18next, three.js with @react-three/fiber and drei |
| AI | OpenAI Chat Completions (default `gpt-4o-mini`), Gemini (`gemini-2.0-flash`), offline verified mode |

## 2. Chemistry Engine (`backend/app/services/chemistry`)

### Formula parser

The parser accepts:

- nested `()` and `[]` groups;
- hydrates (`CuSO4·5H2O` or `CuSO4*5H2O`);
- Unicode subscripts.

It rejects unknown elements, unbalanced parentheses and empty groups. Each rejection raises a typed `ChemistryError` with a code, a message and the error position.

### Arithmetic

- Calculations use `Decimal` and IUPAC conventional atomic weights.
- Molar mass is shown to 3 decimal places.
- Results are shown to 4 significant figures.
- `value_exact` keeps the unrounded value.
- Avogadro's constant is the exact value 6.02214076 × 10²³ mol⁻¹.

### Operations

- `molar_mass`
- `moles_from_mass` and `mass_from_moles`
- `particles_from_moles` and `moles_from_particles`
- `concentration`

Every operation returns:

- `formula_used`;
- localisable `steps`, each with a key, an expression and a value;
- `inputs`;
- `rounding_policy`.

### Equations

`balance` works in three steps:

1. Build the element-by-species matrix.
2. Take its SymPy nullspace.
3. Reduce the result to the smallest positive integers.

`stoichiometry` and `limiting_reagent` use those coefficients. `classify` identifies the reaction type: synthesis, decomposition, combustion, single or double displacement, or neutralisation. A balanced result is looked up in the curated reaction library to decide `chemically_verified`.

### Measured performance (`research/results/engine_accuracy.json`)

| Measure | Result |
|---|---|
| Mole calculation latency | median 0.08 ms, p95 0.25 ms |
| KMnO₄ + HCl balancing latency | median 1.8 ms |
| Molar masses vs PubChem (13 compounds) | all within PubChem's rounding, maximum difference 0.008 g/mol |

## 3. AI pipeline (`backend/app/services/ai`)

| Module | Responsibility |
|---|---|
| `providers.py` | OpenAI and Gemini over httpx, JSON mode, token usage, timeouts. Provider is chosen by `AI_PROVIDER` (`auto` / `openai` / `gemini` / `offline`). |
| `nlp.py` | Rule-based language detection (Hangul, Vietnamese diacritics), intent detection (concept, numerical, reaction, molecular, practice), extraction of formulas, quantities and units (including decimal commas) and equations. |
| `tutor.py` | Orchestration, element-grounded answers (`context.element`), offline answers, prompt A/B/C selection. |
| `generators.py` | Lesson and quiz generation. Calculation questions always come from the engine. Concept MCQs come from the LLM (validated) or from the question bank. |
| `prompts/registry.py` | Versioned prompts. Tutor: A = basic, B = structured, C = verified-context (default). Lesson 1.0 and Quiz 1.0. |

**Validation.** Output is parsed into a pydantic schema (`TutorAnswer`, `LessonPlan`, `Quiz`). If parsing fails, a single repair retry is sent, and after that the request falls back to offline mode. MCQs must have exactly one correct option, and its index must be in range.

## 4. Data model (main tables)

| Group | Tables |
|---|---|
| Accounts | `users` (role: student / teacher / institution_admin, preferred language and level), `organizations`, `organization_members` |
| Classes | `classrooms` (join_code), `classroom_members`, `assignments`, `assignment_submissions` |
| Teaching content | `ai_generated_lessons`, `ai_generated_quizzes` (teacher-editable, with status) |
| Tutor | `ai_conversations`, `ai_messages` (model, prompt_version, tokens, latency, validation issues) |
| Learning records | `learning_progress` (per topic mastery), `chemistry_calculation_logs` |
| AI and audit | `ai_prompt_versions`, `audit_logs` |

The migration lives in `backend/alembic/versions/`.

## 5. Security

- **Passwords:** hashed with bcrypt.
- **Tokens:** JWT access tokens last 60 minutes and refresh tokens 7 days, each with a `type` claim.
- **Access control:** RBAC through `require_role`. Teachers can access only their own classes and content. Institution admins are scoped to their organisation.
- **Rate limiting:** per user or IP on AI endpoints (`AI_RATE_LIMIT_PER_MINUTE`).
- **Audit:** sign-up, logins, class and member changes, and generated content are written to `audit_logs`.
- **Secrets:** read only from environment variables. API keys never reach the frontend.

## 6. Internationalisation

- UI strings live in `frontend/src/locales/{ko,vi,en}/translation.json`.
- Engine step texts are localised by key.
- The knowledge base, question bank and element names exist in all three languages.
- AI answers follow the user's language, or the detected language of the question.

## 7. Accessibility

- Focus is always visible.
- Interactive elements have aria labels.
- Each 3D view has a text alternative (a data panel).
- Colour is never the only signal: badges carry text.
- Reaction animations have play/pause controls.
