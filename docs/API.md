# ChemVision AI: REST API (v1)

- **Base URL:** `/api/v1`
- **Interactive docs:** OpenAPI at `/docs` while the backend is running.
- **Authentication:** `Authorization: Bearer <access_token>`.
- **Error format:** `{"error": {"code", "message", "details"}}`.

Auth column:

- **–**: public.
- **opt**: optional. Logged-in calls are saved to the user's progress or history.
- **user**: any logged-in user.
- **T**: teacher or institution admin.
- **A**: institution admin.

## Auth and users

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/register` | – | `{email, password, display_name, role, preferred_language}` returns tokens and the user |
| POST | `/auth/login` | – | `{email, password}` returns tokens |
| POST | `/auth/refresh` | – | `{refresh_token}` returns a new token pair |
| GET | `/auth/me` | user | Current user |
| PATCH | `/users/me` | user | Update name, language or level |
| POST | `/organizations/join` | user | Join an organisation by code |
| GET | `/organizations/me/overview` | A | Organisation members and usage |
| DELETE | `/organizations/me/members/{user_id}` | A | Remove a member |

## Library (periodic table, molecules, reactions)

| Method | Path | Description |
|---|---|---|
| GET | `/elements` | All 118 elements (filters: `category`, `period`, `group`, `block`) |
| GET | `/elements/search?q=` | Search by name (ko/vi/en), symbol or number |
| GET | `/elements/categories` | Category list |
| GET | `/elements/{z}` | Element detail and electron configuration |
| GET | `/molecules`, `/molecules/search?q=` | Molecule library |
| GET | `/molecules/{id}` and `/molecules/{id}/structure` | Metadata and 3D atoms/bonds |
| POST | `/molecules/validate-formula` | `{formula}` returns validity and composition |
| GET | `/reactions` | Curated reaction library |

## Chemistry Engine (`/chemistry`, public)

| Method | Path | Body |
|---|---|---|
| POST | `/chemistry/molar-mass` | `{formula}` |
| POST | `/chemistry/moles/from-mass` | `{formula, mass, mass_unit}` |
| POST | `/chemistry/mass/from-moles` | `{formula, moles, amount_unit}` |
| POST | `/chemistry/particles/from-moles` | `{moles, formula?}` (also supports the reverse conversion) |
| POST | `/chemistry/concentration` | `{volume, volume_unit, moles? or (formula, mass)}` |
| POST | `/chemistry/equation/balance` | `{equation}` returns coefficients, steps, type and validity |
| POST | `/chemistry/stoichiometry` | `{equation, known_formula, amount, unit}` |
| POST | `/chemistry/limiting-reagent` | `{equation, reactants: [{formula, amount, unit}]}` |

Every response includes `formula_used`, `steps[]`, `inputs` and `rounding_policy`.

## AI and learning

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/ai/status` | – | Active provider and model, or offline |
| POST | `/ai/tutor/chat` | opt | `{message, language, level, conversation_id?, prompt_version?, context?}` returns `{answer, structured, calculation, mode, model, …}` (rate-limited) |
| GET | `/ai/conversations` and `/ai/conversations/{id}` | user | Tutor history |
| GET | `/topics` | – | Topics available for practice and generation |
| POST | `/practice/generate` | opt | `{topic, language, level, count}` returns a quiz |
| POST | `/practice/submit` | opt | Returns grade and feedback, and updates progress |
| GET | `/progress/me` | user | Mastery by topic and recommendations |

## Teacher (`/teacher`, role T)

| Method | Path | Description |
|---|---|---|
| POST | `/teacher/lessons/generate` | `{topic, language, level, duration_minutes, objectives?}` (rate-limited) |
| GET / PATCH / DELETE | `/teacher/lessons[/{id}]` | List, edit and delete lessons |
| POST | `/teacher/lessons/{id}/export` | Printable HTML (save as PDF) |
| POST | `/teacher/quizzes/generate` | `{topic, language, level, count, difficulty}` (rate-limited) |
| GET / PATCH / DELETE | `/teacher/quizzes[/{id}]` | List, edit and delete quizzes |
| POST | `/teacher/quizzes/{id}/export` | Printable HTML, with an optional answer key |

## Classrooms (`/classrooms`)

| Method | Path | Auth | Description |
|---|---|---|---|
| POST / GET | `/classrooms` | T / user | Create a class; list own classes |
| POST | `/classrooms/join` | user | `{join_code}` |
| GET | `/classrooms/{id}` | member | Detail, members and assignments |
| POST / DELETE | `/classrooms/{id}/members[/{sid}]` | T | Add or remove a student |
| POST | `/classrooms/{id}/assignments` | T | Assign a quiz, lesson or simulation |
| GET | `/classrooms/{id}/assignments/{aid}` | member | Assignment (answers hidden from students) |
| POST | `/classrooms/{id}/assignments/{aid}/submit` | student | Auto-graded submission |
| GET | `/classrooms/{id}/analytics` | T | Scores, topic mastery and students who need support |
| GET | `/classrooms/{id}/report` | T | Printable class report |
