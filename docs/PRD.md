# ChemVision AI
## Product Requirements Document (PRD) & Technical Specification

**Version:** 1.0  
**Project Type:** AI-powered EdTech SaaS  
**Target Platforms:** Web Application  
**Supported Languages:** Korean, Vietnamese, English  
**Target Users:** Students, Teachers, Educational Institutions  
**Product Vision:** See Chemistry. Understand Chemistry. Teach Chemistry.

---

# PART I. PRODUCT REQUIREMENTS DOCUMENT

## 1. Project Overview

### 1.1. Project Background

Chemistry is a fundamental scientific subject, but many students struggle to understand abstract concepts such as atoms, molecules, chemical bonds, chemical reactions, molar mass, and stoichiometry.

Traditional learning methods often rely heavily on textbooks, formulas, numerical calculations, and two-dimensional illustrations.

These approaches do not always help students visualize what happens at the microscopic level.

Teachers also spend considerable time preparing diagrams, presentations, exercises, and visual teaching materials.

ChemVision AI aims to address these challenges through a combination of:

- Generative Artificial Intelligence.
- Interactive 3D molecular visualization.
- Scientific chemistry calculations.
- Chemical reaction simulations.
- Personalized AI tutoring.
- AI-assisted lesson preparation.
- Student learning analytics.

### 1.2. Product Vision

ChemVision AI is a multilingual, interactive chemistry learning and teaching platform that transforms abstract chemical concepts into visual, understandable, and interactive learning experiences.

The platform will provide two primary environments:

**Student Mode**
- Explore chemical elements.
- Visualize atoms and molecules.
- Understand chemical bonding.
- Simulate chemical reactions.
- Learn mole concepts through visualization.
- Interact with an AI chemistry tutor.
- Complete exercises and receive personalized explanations.

**Teacher Mode**
- Generate lesson plans using AI.
- Create educational presentations.
- Select and customize simulations.
- Generate quizzes and exercises.
- Assign learning activities.
- Monitor student progress.
- Analyze common learning difficulties.

### 1.3. Product Objectives

1. Improve students' understanding of abstract chemistry concepts through visualization.
2. Reduce teachers' lesson preparation time.
3. Provide scientifically accurate chemistry calculations.
4. Make chemistry learning accessible across different educational levels.
5. Provide multilingual educational content.
6. Establish a scalable SaaS platform for individual users and educational institutions.

### 1.4. Target Educational Levels

| Level | Target Users | Main Learning Topics |
|---|---|---|
| Middle School | Grades 6–9 | Elements, atoms, molecules, simple reactions |
| High School | Grades 10–12 | Chemical bonding, moles, stoichiometry, acids and bases, equilibrium |
| University | Undergraduate students | Molecular structures, thermodynamics, kinetics, electrochemistry, advanced chemistry |

The platform must support different explanation depths for the same scientific concept.

For example, the concept of a chemical bond can be explained through simple visual analogies for middle school students, electron interactions for high school students, and molecular orbital theory for university students.

---

## 2. Target Users and User Personas

### 2.1. Student Persona

**User:** High school chemistry student.

**Problems:**
- Difficulty understanding abstract concepts.
- Memorizes formulas without understanding their meaning.
- Struggles with mole calculations.
- Cannot visualize molecular structures.
- Needs immediate explanations when making mistakes.

**Expected Experience:**
- Visual learning.
- Interactive experiments.
- Personalized AI explanations.
- Immediate feedback.
- Progress tracking.

### 2.2. Teacher Persona

**User:** Middle school or high school chemistry teacher.

**Problems:**
- Time-consuming lesson preparation.
- Difficulty finding suitable visual teaching materials.
- Limited access to laboratory equipment.
- Needs exercises for different student abilities.
- Needs an overview of student understanding.

**Expected Experience:**
- AI lesson generation.
- Ready-to-use 3D simulations.
- Presentation mode.
- Quiz generation.
- Classroom management.
- Learning analytics.

### 2.3. Institution Persona

**User:** School administrator, private academy owner, or university department.

**Problems:**
- Need centralized educational resources.
- Need classroom and user management.
- Need measurable learning outcomes.
- Need secure user management.

**Expected Experience:**
- Organization dashboard.
- Teacher and student management.
- Usage analytics.
- Subscription management.
- Institutional reporting.

---

## 3. Functional Requirements

### 3.1. Authentication and User Management

**FR-001:** Users can register and log in.

**FR-002:** Users can select their preferred interface language.

**FR-003:** The platform supports three roles:
- Student
- Teacher
- Institution Administrator

**FR-004:** Users can manage their profile and educational level.

**FR-005:** Teachers can create classrooms and invite students.

**FR-006:** Institution administrators can manage organizational accounts.

### 3.2. Periodic Table Module

**FR-007:** Display all 118 chemical elements.

**FR-008:** Support element search by:
- Element name.
- Chemical symbol.
- Atomic number.

**FR-009:** Display detailed information for each element:
- Atomic number.
- Atomic mass.
- Element symbol.
- Element name.
- Element category.
- Electron configuration.
- Group and period.
- Common oxidation states.
- Physical properties.
- Chemical properties.
- Discovery information.

**FR-010:** Provide interactive element filtering.

**FR-011:** Provide an element detail page.

**FR-012:** Display an educational atomic model.

**FR-013:** Provide AI-generated explanations based on verified element data.

### 3.3. Atomic Visualization Module

**FR-014:** Display a simplified 3D atomic model.

**FR-015:** Allow users to inspect protons, neutrons, and electrons.

**FR-016:** Display atomic number and mass number.

**FR-017:** Allow users to switch between educational atomic representations.

Supported representations:
- Simplified Bohr model.
- Electron shell representation.
- Orbital visualization for supported advanced content.

Important scientific limitation:

The Bohr model is an educational simplification, not a fully accurate representation of modern quantum mechanics. The interface must label simplified models clearly.

### 3.4. Molecular Visualization Module

**FR-018:** Display common molecular structures in 3D.

**FR-019:** Support molecular rotation, zoom, and inspection.

**FR-020:** Display molecular formulas.

**FR-021:** Display molecular weight.

**FR-022:** Display atom and bond information.

**FR-023:** Support multiple visualization styles:
- Ball-and-stick.
- Space-filling.
- Stick model.
- Wireframe.

**FR-024:** Support searching molecules by name or formula.

**FR-025:** Provide AI explanations of molecular structures.

Initial molecule library:
- H2O
- CO2
- O2
- N2
- H2
- NH3
- CH4
- C2H5OH
- C6H12O6
- HCl
- NaCl
- H2SO4
- CH3COOH

The library must be expandable.

### 3.5. Mole Concept and Chemistry Calculator

**FR-026:** Users can calculate the number of moles from mass.

Formula:

n = m / M

Where:
- n = amount of substance in mol.
- m = mass in grams.
- M = molar mass in g/mol.

**FR-027:** Users can calculate mass from the number of moles.

m = n × M

**FR-028:** Users can calculate the number of particles.

N = n × NA

Avogadro constant:

NA = 6.02214076 × 10^23 mol^-1

**FR-029:** Users can calculate molar concentration.

C = n / V

**FR-030:** Users can switch between supported units.

**FR-031:** Display calculation steps.

**FR-032:** Display visual particle representations.

**FR-033:** Allow students to change mass and observe changes in particle count.

**FR-034:** AI Tutor explains the calculation process.

**FR-035:** Every calculation must be performed by the deterministic Chemistry Engine.

### 3.6. Chemical Equation and Reaction Module

**FR-036:** Users can enter chemical equations.

**FR-037:** The platform can balance supported chemical equations.

**FR-038:** Display reactants and products.

**FR-039:** Provide reaction classification for supported reactions.

**FR-040:** Display balanced coefficients.

**FR-041:** Provide step-by-step explanations.

**FR-042:** Provide reaction visualization for curated reaction types.

Initial reaction categories:
- Synthesis.
- Decomposition.
- Single displacement.
- Double displacement.
- Combustion.
- Acid-base neutralization.

The reaction library must use verified reaction data.

The platform must not claim that every balanced equation represents a chemically feasible reaction under all conditions.

### 3.7. AI Chemistry Tutor

**FR-043:** Students can ask chemistry questions.

**FR-044:** AI Tutor can explain chemistry concepts.

**FR-045:** AI Tutor adjusts explanations according to educational level.

**FR-046:** AI Tutor supports Korean, Vietnamese, and English.

**FR-047:** AI Tutor can explain calculations generated by the Chemistry Engine.

**FR-048:** AI Tutor can generate examples.

**FR-049:** AI Tutor can generate practice questions.

**FR-050:** AI Tutor provides feedback on student answers.

**FR-051:** AI Tutor must distinguish verified scientific information from simplified analogies.

**FR-052:** AI Tutor must indicate uncertainty when the available information is insufficient.

### 3.8. Teacher Assistant

**FR-053:** Teachers can generate lesson plans.

**FR-054:** Teachers can select educational levels.

**FR-055:** Teachers can select lesson topics.

**FR-056:** Teachers can define learning objectives.

**FR-057:** AI can generate teaching explanations.

**FR-058:** AI can recommend appropriate visualizations.

**FR-059:** AI can generate quizzes.

**FR-060:** Teachers can edit generated materials.

**FR-061:** Teachers can save lesson plans.

**FR-062:** Teachers can export lesson materials to PDF.

### 3.9. Classroom and Learning Analytics

**FR-063:** Teachers can create classrooms.

**FR-064:** Teachers can assign exercises.

**FR-065:** Students can submit answers.

**FR-066:** Teachers can view student performance.

**FR-067:** Display class-level progress.

**FR-068:** Identify frequently misunderstood concepts.

**FR-069:** Generate learning reports.

### 3.10. Multilingual Support

**FR-070:** Support Korean, Vietnamese, and English.

**FR-071:** All UI text must use localization keys.

**FR-072:** Scientific symbols and formulas must remain consistent across languages.

**FR-073:** AI explanations must use the selected language.

**FR-074:** Teachers can create multilingual teaching materials.

---

## 4. Non-Functional Requirements

### Performance

- Initial application loading target: under 3 seconds under normal network conditions.
- Standard chemistry calculations: under 100 ms, excluding network latency.
- AI response target: under 10 seconds for typical short explanations, subject to provider performance.
- 3D molecular viewer should target smooth interaction on supported desktop and mobile devices.

### Reliability

- Chemistry calculations must be deterministic.
- Invalid chemical formulas must return clear errors.
- AI failures must not interrupt basic chemistry tools.
- Failed API requests must be logged.

### Security

- Passwords must be securely hashed.
- API keys must remain on the server.
- Role-based access control must be enforced.
- Classroom data must be isolated by organization.
- Uploaded documents must be validated.
- Student information must be protected.
- Avoid storing unnecessary personal information.

### Accessibility

- Responsive interface.
- Keyboard navigation.
- Readable scientific notation.
- Color-independent indicators.
- Captions and text alternatives for visual learning materials.

### Scalability

The system must support future expansion into:
- More educational levels.
- Additional languages.
- More chemistry topics.
- Institutional subscriptions.
- External LMS integration.
- Third-party educational APIs.

---

# PART II. TECHNICAL SPECIFICATION

## 5. System Architecture

### 5.1. Architecture Overview

ChemVision will use a modular monolithic architecture for the initial implementation.

This is preferred over microservices because:
- The initial team is small.
- The project has a short development deadline.
- A modular structure is easier to maintain.
- Modules can be separated into services later.

### 5.2. Architecture Diagram

User Interface
    |
    v
React + TypeScript
    |
    v
FastAPI Backend
    |
    +--------------------------+
    |                          |
    v                          v
Chemistry Engine          AI Orchestrator
    |                          |
    |                     LLM Provider
    |                          |
    |                     RAG Knowledge Base
    |
    +--------------------------+
    |
    v
Domain Services
    |
    +-- Periodic Table
    +-- Molecular Library
    +-- Reaction Library
    +-- Learning Management
    +-- Teacher Assistant
    +-- Analytics
    |
    v
PostgreSQL + Redis (optional)

### 5.3. Recommended Technology Stack

Frontend:
- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- Three.js.
- React Three Fiber.
- 3Dmol.js.
- Zustand or TanStack Query.

Backend:
- Python 3.12.
- FastAPI.
- Pydantic.
- SQLAlchemy.
- Alembic.

Chemistry:
- RDKit.
- SymPy.
- Pint.
- SciPy.
- Curated scientific datasets.

AI:
- OpenAI API or Gemini API.
- LangGraph when multi-step orchestration is required.
- Embedding model for educational knowledge retrieval.
- ChromaDB for the initial RAG implementation.

Database:
- PostgreSQL.
- pgvector as an optional future extension.

Deployment:
- Docker.
- Docker Compose.
- Nginx.
- Cloud hosting.

The MVP should avoid unnecessary infrastructure. Redis, Celery, Kubernetes, and microservices should only be introduced when justified by actual requirements.

---

## 6. Frontend Architecture

### 6.1. Application Structure

The frontend will have two primary workspaces.

Student Workspace:

- Dashboard.
- Periodic Table.
- Element Details.
- Atomic Viewer.
- Molecular Viewer.
- Mole Calculator.
- Reaction Explorer.
- AI Tutor.
- Practice Exercises.
- Learning Progress.

Teacher Workspace:

- Teacher Dashboard.
- Lesson Generator.
- Simulation Library.
- Quiz Generator.
- Classroom Management.
- Assignment Management.
- Student Analytics.
- Lesson Export.

### 6.2. UI/UX Design Principles

Design direction:

- Modern scientific interface.
- Clean educational layout.
- Interactive 3D visualization.
- Clear scientific notation.
- Minimal unnecessary decoration.
- Responsive design.

Suggested color direction:
- Deep Navy: scientific interface background.
- Cyan: visualization and interactive elements.
- Purple: AI-related functions.
- Green: correct answers and verified information.
- Orange: warnings and important scientific notes.

The interface should use consistent visual language across Student Mode and Teacher Mode.

### 6.3. 3D Visualization Implementation

Use React Three Fiber for custom atomic and educational visualizations.

Use 3Dmol.js for molecular structure rendering where its supported representations meet the requirements.

RDKit will provide molecular parsing and cheminformatics capabilities.

Visualization models:

1. Atomic model:
   - Nucleus.
   - Proton representation.
   - Neutron representation.
   - Electron shell visualization.

2. Molecular model:
   - Atom positions.
   - Bond representation.
   - Molecular geometry.
   - Molecular formula.

3. Educational simulation:
   - Particle count representation.
   - Reaction animation.
   - Concentration visualization.

Scientific disclaimer:

A molecular model is a representation of a scientific structure, not a photograph of an atom or molecule.

The application must distinguish between:
- Real scientific data.
- Simplified educational models.
- Illustrative animations.

---

## 7. Chemistry Engine

This is one of the most important components of ChemVision.

The Chemistry Engine is responsible for all numerical chemistry calculations and validated chemical operations.

Generative AI must not independently determine authoritative numerical results.

### 7.1. Element Database

Each element must contain:

- Atomic number.
- Symbol.
- Name in Korean.
- Name in Vietnamese.
- Name in English.
- Standard atomic weight.
- Element category.
- Period.
- Group.
- Electron configuration.
- Common oxidation states.
- Physical properties.
- Selected chemical properties.

Data sources should be traceable to authoritative scientific references.

### 7.2. Molecular Formula Parser

The parser must support:
- Simple formulas.
- Parentheses.
- Nested groups where supported.
- Element counts.
- Hydrates where supported.
- Formula validation.

Examples:

H2O
CO2
Ca(OH)2
Al2(SO4)3

The parser returns a structured representation:

{
  "formula": "H2O",
  "elements": {
    "H": 2,
    "O": 1
  }
}

The parser must reject malformed or unsupported formulas with clear error messages.

### 7.3. Molar Mass Calculator

Formula:

M = Σ (atomic_mass_i × atom_count_i)

Example:

H2O

Hydrogen:
1.008 × 2 = 2.016

Oxygen:
15.999 × 1 = 15.999

Total:
18.015 g/mol

### 7.4. Mole Calculator

Supported operations:

Mass to moles:

n = m / M

Moles to mass:

m = n × M

Moles to particles:

N = n × NA

Particles to moles:

n = N / NA

Concentration:

C = n / V

The unit system must explicitly distinguish liters from milliliters.

### 7.5. Stoichiometry Engine

The engine should support:

1. Chemical equation parsing.
2. Element conservation checks.
3. Equation balancing for supported equations.
4. Reactant and product coefficient extraction.
5. Mole-ratio calculations.
6. Limiting reagent calculations in a later phase.
7. Theoretical yield calculations in a later phase.

The engine must distinguish between:
- Mathematically balanced equations.
- Chemically valid reactions.
- Reactions feasible under specified conditions.

### 7.6. Unit and Precision Management

Use decimal-safe numerical representations where appropriate.

All calculation outputs must include:
- Input values.
- Units.
- Formula used.
- Intermediate steps.
- Final result.
- Rounding policy.

The application should explain significant figures and measurement precision at appropriate educational levels.

---

## 8. Molecular Data and Visualization Pipeline

### 8.1. Data Sources

Potential sources:

1. PubChem:
   - Molecular identifiers.
   - Molecular formulas.
   - Molecular weights.
   - Chemical properties.
   - 2D and 3D structure records where available.

2. RDKit:
   - Molecular parsing.
   - Structure handling.
   - Molecular descriptors.
   - 2D coordinate generation.
   - Conformer generation for supported molecules.

3. Curated educational datasets:
   - Common classroom molecules.
   - Validated chemical examples.
   - Teaching-specific metadata.

Every imported dataset must include provenance and licensing information.

### 8.2. Molecular Data Model

A molecule should include:

- Molecule ID.
- Common name.
- Chemical formula.
- Molecular weight.
- PubChem CID when available.
- SMILES when available.
- Structure data.
- Educational description.
- Supported visualization formats.
- Source and license.

### 8.3. 3D Rendering Process

1. User selects a molecule.
2. Backend retrieves molecular data.
3. Structure data is validated.
4. Frontend receives supported coordinates or structure representation.
5. 3D viewer renders atoms and bonds.
6. User interacts with the model.

Rendering must not invent scientifically accurate coordinates when verified structures are available.

For generated conformations, the application must label them as computationally generated models.

---

## 9. Generative AI Architecture

### 9.1. AI Components

The initial system will use four AI capabilities.

**A. AI Chemistry Tutor**

Responsibilities:
- Explain concepts.
- Answer chemistry questions.
- Generate examples.
- Adjust explanation difficulty.
- Explain verified calculations.

**B. AI Lesson Generator**

Responsibilities:
- Generate lesson outlines.
- Define learning objectives.
- Generate explanations.
- Recommend visualizations.
- Create teaching activities.

**C. AI Quiz Generator**

Responsibilities:
- Generate multiple-choice questions.
- Generate short-answer questions.
- Generate calculation problems.
- Generate explanations.
- Provide answer keys.

**D. AI Learning Assistant**

Responsibilities:
- Identify common misconceptions from learning records.
- Recommend suitable exercises.
- Suggest review topics.
- Generate personalized learning recommendations.

### 9.2. AI Request Workflow

User Input
    |
    v
Language Detection
    |
    v
Educational Level Detection
    |
    v
Intent Classification
    |
    +-- Concept Explanation
    +-- Numerical Calculation
    +-- Molecular Question
    +-- Reaction Question
    +-- Lesson Generation
    +-- Quiz Generation
    |
    v
Retrieve Verified Chemistry Data
    |
    v
Call Chemistry Engine if required
    |
    v
LLM Explanation Generation
    |
    v
Output Validation
    |
    v
Response to User

### 9.3. AI Scientific Accuracy Rules

The AI must follow these rules:

1. Never invent atomic masses.
2. Never invent chemical formulas.
3. Never change validated calculation results.
4. Use the Chemistry Engine for numerical calculations.
5. Use verified knowledge sources for scientific explanations.
6. Distinguish scientific facts from simplified analogies.
7. Indicate uncertainty when necessary.
8. Never claim a chemical reaction is experimentally verified unless supporting data exists.
9. Do not provide unsafe real-world chemical experimentation instructions.
10. Provide educational explanations appropriate to the selected level.

### 9.4. System Prompt

Example system prompt for AI Chemistry Tutor:

You are ChemVision AI, an educational chemistry assistant.

Your mission is to help students understand chemistry through scientifically accurate and accessible explanations.

Rules:

1. Explain concepts based on verified scientific knowledge.
2. Adapt explanations to the student's educational level.
3. Use the user's selected language: Korean, Vietnamese, or English.
4. Do not invent scientific data.
5. Do not independently calculate authoritative numerical chemistry results.
6. Use supplied Chemistry Engine results whenever available.
7. Explain formulas and calculation steps.
8. Distinguish educational simplifications from scientifically precise descriptions.
9. Use examples and analogies when helpful.
10. If information is insufficient, explicitly state the limitation.

Output structure:

- Short explanation.
- Scientific concept.
- Example.
- Formula if applicable.
- Step-by-step calculation if applicable.
- Common misunderstanding.
- Follow-up learning question.

### 9.5. Prompt for AI Lesson Generation

You are an expert chemistry teaching assistant.

Generate a chemistry lesson based on:

Topic: {topic}
Educational level: {level}
Language: {language}
Lesson duration: {duration}
Learning objectives: {objectives}

Return structured JSON containing:

- lesson_title
- learning_objectives
- prerequisite_knowledge
- introduction
- core_concepts
- scientific_explanations
- visualizations
- interactive_activities
- assessment_questions
- answer_key
- teacher_notes

Requirements:

- Use scientifically accurate information.
- Adapt explanations to the specified level.
- Recommend existing supported ChemVision simulations.
- Do not invent unavailable simulation features.
- Include common student misconceptions.
- Clearly distinguish verified facts from simplified analogies.

### 9.6. Structured Output and Validation

AI-generated content must use structured JSON.

Example:

{
  "topic": "Mole Concept",
  "level": "high_school",
  "language": "en",
  "learning_objectives": [
    "Understand the mole concept",
    "Calculate the amount of substance"
  ],
  "activities": [
    {
      "type": "mole_simulation",
      "parameters": {
        "substance": "H2O"
      }
    }
  ]
}

Use Pydantic schemas to validate generated outputs.

Invalid outputs must be rejected or repaired through a controlled retry mechanism.

### 9.7. AI Evaluation

Evaluate AI responses using:

- Scientific correctness.
- Explanation relevance.
- Educational appropriateness.
- Citation or source traceability where applicable.
- Structured output validity.
- Response latency.
- API cost.

Human expert review should be used for a representative subset of scientific answers.

---

## 10. Database Design

Use PostgreSQL as the primary relational database.

### 10.1. Core Tables

**users**
- id
- email
- password_hash
- display_name
- role
- preferred_language
- educational_level
- created_at
- updated_at

**organizations**
- id
- name
- organization_type
- subscription_plan
- created_at

**organization_members**
- id
- organization_id
- user_id
- role
- joined_at

**classrooms**
- id
- organization_id
- teacher_id
- name
- educational_level
- subject
- created_at

**classroom_members**
- id
- classroom_id
- student_id
- joined_at

### 10.2. Chemistry Tables

**elements**
- id
- atomic_number
- symbol
- name_ko
- name_vi
- name_en
- atomic_mass
- category
- period
- group_number
- electron_configuration
- properties_json
- source_reference

**molecules**
- id
- name_ko
- name_vi
- name_en
- formula
- molecular_weight
- pubchem_cid
- smiles
- structure_data
- description_json
- source_reference

**chemical_reactions**
- id
- name
- reaction_type
- reactants_json
- products_json
- balanced_equation
- conditions_json
- educational_explanation
- source_reference
- validation_status

**chemistry_calculation_logs**
- id
- user_id
- calculation_type
- input_json
- output_json
- created_at

### 10.3. AI Tables

**ai_conversations**
- id
- user_id
- conversation_type
- language
- educational_level
- created_at

**ai_messages**
- id
- conversation_id
- role
- content
- model
- token_usage
- created_at

**ai_generated_lessons**
- id
- teacher_id
- topic
- educational_level
- language
- content_json
- status
- created_at

**ai_generated_quizzes**
- id
- teacher_id
- topic
- questions_json
- answer_key_json
- created_at

**ai_prompt_versions**
- id
- prompt_name
- version
- prompt_template
- created_at

### 10.4. Learning Management Tables

**assignments**
- id
- classroom_id
- teacher_id
- title
- description
- due_date
- created_at

**assignment_submissions**
- id
- assignment_id
- student_id
- answers_json
- score
- feedback_json
- submitted_at

**learning_progress**
- id
- student_id
- topic
- mastery_score
- attempts
- last_activity_at

**audit_logs**
- id
- organization_id
- user_id
- action
- metadata_json
- created_at

### 10.5. Database Design Principles

- Use UUID primary keys.
- Add indexes to frequently queried fields.
- Use foreign keys.
- Store structured scientific information in normalized tables.
- Use JSONB for flexible educational metadata.
- Keep organization-level data isolated.
- Avoid storing unnecessary student personal information.
- Record source provenance for scientific datasets.

---

## 11. API Specification

Base URL:

/api/v1

All endpoints must use JSON unless otherwise specified.

### 11.1. Authentication

POST /auth/register

POST /auth/login

POST /auth/refresh

GET /auth/me

PATCH /users/me

### 11.2. Periodic Table

GET /elements

GET /elements/{atomic_number}

GET /elements/search?q={query}

GET /elements/categories

Example response:

{
  "atomic_number": 8,
  "symbol": "O",
  "name": {
    "ko": "산소",
    "vi": "Oxy",
    "en": "Oxygen"
  },
  "atomic_mass": 15.999,
  "category": "nonmetal"
}

### 11.3. Molecular Library

GET /molecules

GET /molecules/{id}

GET /molecules/search?q={query}

GET /molecules/{id}/structure

POST /molecules/validate-formula

### 11.4. Chemistry Calculations

POST /chemistry/molar-mass

POST /chemistry/moles/from-mass

POST /chemistry/mass/from-moles

POST /chemistry/particles/from-moles

POST /chemistry/concentration

POST /chemistry/equation/balance

POST /chemistry/stoichiometry

Example request:

{
  "formula": "H2O",
  "mass_g": 18
}

Example response:

{
  "formula": "H2O",
  "molar_mass_g_mol": 18.015,
  "mass_g": 18,
  "moles": 0.999,
  "steps": [
    {
      "description": "Calculate molar mass",
      "value": 18.015
    },
    {
      "description": "Divide mass by molar mass",
      "value": 0.999
    }
  ]
}

### 11.5. AI Tutor

POST /ai/tutor/chat

Request:

{
  "message": "Explain the mole concept",
  "language": "en",
  "educational_level": "high_school",
  "context": {
    "topic": "mole_concept"
  }
}

Response:

{
  "answer": "A mole represents...",
  "language": "en",
  "sources": [],
  "related_topics": [
    "Avogadro constant",
    "Molar mass"
  ]
}

### 11.6. Teacher Assistant

POST /teacher/lessons/generate

GET /teacher/lessons

GET /teacher/lessons/{id}

PATCH /teacher/lessons/{id}

POST /teacher/quizzes/generate

POST /teacher/lessons/{id}/export

### 11.7. Classroom

POST /classrooms

GET /classrooms

GET /classrooms/{id}

POST /classrooms/{id}/members

POST /classrooms/{id}/assignments

GET /classrooms/{id}/analytics

### 11.8. API Standards

- Use consistent HTTP status codes.
- Validate input with Pydantic.
- Include pagination.
- Apply authentication.
- Apply role-based permissions.
- Rate-limit AI endpoints.
- Log errors without exposing sensitive information.
- Version APIs through `/api/v1`.

---

## 12. Project Directory Structure

Recommended repository:

chemvision-ai/
│
├── frontend/
│   ├── public/
│   │   ├── icons/
│   │   └── assets/
│   │
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── periodic-table/
│   │   │   ├── atom-viewer/
│   │   │   ├── molecule-viewer/
│   │   │   ├── mole-calculator/
│   │   │   ├── reaction-explorer/
│   │   │   ├── ai-tutor/
│   │   │   ├── teacher-dashboard/
│   │   │   └── classroom/
│   │   │
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── stores/
│   │   ├── locales/
│   │   │   ├── ko/
│   │   │   ├── vi/
│   │   │   └── en/
│   │   │
│   │   ├── types/
│   │   └── main.tsx
│   │
│   └── package.json
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── chemistry/
│   │   │   ├── molecular/
│   │   │   ├── visualization/
│   │   │   ├── ai/
│   │   │   ├── learning/
│   │   │   └── analytics/
│   │   ├── repositories/
│   │   ├── prompts/
│   │   ├── data/
│   │   └── main.py
│   │
│   ├── tests/
│   ├── alembic/
│   └── requirements.txt
│
├── datasets/
│   ├── elements/
│   ├── molecules/
│   ├── reactions/
│   └── educational_content/
│
├── research/
│   ├── experiment_design/
│   ├── datasets/
│   ├── evaluation/
│   └── results/
│
├── docs/
│   ├── PRD.md
│   ├── TECHNICAL_SPEC.md
│   ├── API.md
│   └── ARCHITECTURE.md
│
├── docker/
├── docker-compose.yml
├── .env.example
└── README.md

---

# PART III. RESEARCH AND EXPERIMENTAL DESIGN

## 13. Research Objectives

The initial research will investigate whether combining interactive scientific visualization with Generative AI explanations can improve students' understanding of abstract chemistry concepts.

### Research Question 1

Does interactive molecular visualization improve students' understanding of abstract chemistry concepts?

### Research Question 2

Can level-adaptive Generative AI explanations improve the accessibility of chemistry learning?

### Research Question 3

Does the combination of visualization and AI explanations improve learning outcomes compared with traditional text-based learning?

## 14. Research Hypotheses

H1: Students using interactive chemistry visualization will demonstrate greater improvement in conceptual understanding than students using text-based materials alone.

H2: Level-adaptive AI explanations will improve students' ability to explain chemistry concepts.

H3: Combining visualization and AI tutoring will produce better learning outcomes than using either method independently.

These are hypotheses to test, not established results.

## 15. Experimental Design

### 15.1. Selected Topic

Mole Concept and Avogadro's Number.

This topic is selected because:
- It contains abstract numerical concepts.
- Students often memorize formulas without understanding particle quantities.
- It can be represented visually.
- It allows objective numerical assessment.

### 15.2. Experimental Groups

Group A – Traditional Learning:
- Text-based explanation.
- Standard formulas.
- Numerical exercises.

Group B – ChemVision Visualization:
- Interactive particle visualization.
- Mole calculator.
- Visual changes based on input values.

Group C – ChemVision Full Experience:
- Interactive visualization.
- AI Tutor.
- Personalized explanations.
- Interactive exercises.

A three-group design is preferred if sufficient participants are available. Otherwise, use a smaller pilot with two groups and clearly state the limitations.

### 15.3. Experimental Procedure

1. Recruit participants with appropriate consent.
2. Explain the study and its educational purpose.
3. Conduct a pre-test.
4. Assign participants to learning conditions.
5. Deliver the same core learning objectives and comparable study time.
6. Conduct a post-test.
7. Collect user feedback.
8. Analyze learning outcomes.

For a university course demonstration, a small pilot can be used to evaluate feasibility and usability. It should not be presented as conclusive evidence of educational effectiveness.

### 15.4. Evaluation Metrics

**Learning Gain**

Post-test score minus pre-test score.

**Normalized Learning Gain**

g = (Post-test - Pre-test) / (Maximum Score - Pre-test)

**Completion Time**

Time required to complete the learning activities.

**Conceptual Understanding**

Score on questions that require explaining the scientific concept rather than only calculating an answer.

**User Satisfaction**

Questionnaire-based evaluation.

**AI Scientific Accuracy**

Percentage of AI-generated explanations judged scientifically correct by a qualified reviewer.

### 15.5. AI Evaluation Dataset

Create a chemistry question set covering:
- Atomic structure.
- Periodic table.
- Molecular formulas.
- Molar mass.
- Mole calculations.
- Chemical equations.
- Chemical reactions.

For each question, prepare:
- Expected answer.
- Verified explanation.
- Educational level.
- Scientific source.
- Common misconception.

Evaluate AI responses against this reference set.

### 15.6. Ablation Study

Compare:

1. Traditional learning.
2. Visualization only.
3. AI explanation only.
4. Visualization + AI explanation.

This allows the study to examine the contribution of each component.

### 15.7. Statistical Analysis

Use Python with:
- pandas.
- NumPy.
- SciPy.
- Matplotlib.
- Plotly.

Possible analyses:
- Descriptive statistics.
- Mean learning gain.
- Standard deviation.
- Confidence intervals.
- Appropriate group comparison tests.

Choose statistical tests based on the sample size, study design, and data distribution.

---

# PART IV. GENERATIVE AI PROMPT ENGINEERING

## 16. Prompt Design Strategy

The platform must use different prompt templates for different educational tasks.

### 16.1. Tutor Prompt

Input:
- Topic.
- Educational level.
- Language.
- Student question.
- Verified chemistry context.

Output:
- Explanation.
- Example.
- Formula.
- Common misconception.
- Practice question.

### 16.2. Lesson Generation Prompt

Input:
- Topic.
- Educational level.
- Lesson duration.
- Learning objectives.
- Available simulations.

Output:
- Lesson structure.
- Teacher notes.
- Student activities.
- Recommended visualizations.
- Assessment questions.

### 16.3. Quiz Generation Prompt

Input:
- Topic.
- Difficulty.
- Educational level.
- Question count.
- Language.

Output:
- Questions.
- Answer options.
- Correct answers.
- Explanations.
- Difficulty labels.

### 16.4. Prompt Evaluation

Evaluate different prompt versions.

Version A:
- Basic instruction.

Version B:
- Role-based instruction.
- Educational-level context.
- Structured output.

Version C:
- Role-based instruction.
- Educational-level context.
- Verified chemistry context.
- Explicit scientific accuracy constraints.
- Structured output validation.

Compare:
- Accuracy.
- Relevance.
- Educational appropriateness.
- JSON validity.
- Response time.

All prompt versions must be stored for reproducibility.

---

# PART V. B2B BUSINESS MODEL

## 17. Target Markets

### 17.1. B2C – Individual Students

Target:
- Middle school students.
- High school students.
- University students.

Revenue:
- Freemium.
- Monthly subscription.
- Annual subscription.

### 17.2. B2C – Individual Teachers

Target:
- Independent teachers.
- Private tutors.
- Chemistry educators.

Revenue:
- Teacher Pro subscription.
- AI lesson generation credits.
- Export and teaching tools.

### 17.3. B2B – Schools

Target:
- Middle schools.
- High schools.
- International schools.
- Private schools.

Revenue:
- Annual institutional licensing.
- Teacher seat licensing.
- Student seat licensing.
- Custom deployment.

### 17.4. B2B – Private Academies

Target:
- Chemistry academies.
- University entrance examination preparation centers.
- Science tutoring centers.

Revenue:
- Academy subscriptions.
- Classroom licenses.
- Custom teaching material packages.

### 17.5. B2B2C – Educational Publishers

Target:
- Textbook publishers.
- Digital learning content providers.
- LMS providers.

Revenue:
- API licensing.
- White-label licensing.
- Content integration.
- Enterprise contracts.

### 17.6. University Market

Target:
- Chemistry departments.
- Science education departments.
- Teacher training programs.

Revenue:
- University licenses.
- Educational simulation packages.
- Custom learning modules.

## 18. Proposed Pricing Strategy

These are initial hypotheses for market validation, not verified competitor prices.

| Plan | Target | Proposed Price |
|---|---|---:|
| Free | Students | $0 |
| Student Premium | Students | $4.99/month |
| Teacher Pro | Teachers | $12.99/month |
| Academy | Small academies | $99/month |
| School Enterprise | Schools | Custom pricing |
| API Enterprise | Publishers | Custom pricing |

### 18.1. Freemium Strategy

Free:
- Periodic table.
- Basic molecular viewer.
- Limited chemistry calculations.
- Limited AI questions.

Premium:
- Advanced simulations.
- Unlimited or higher AI usage allowance.
- Personalized learning.
- Advanced exercises.

Teacher Pro:
- AI lesson generation.
- Quiz generation.
- Presentation tools.
- Classroom management.

Enterprise:
- Organization dashboard.
- User management.
- Usage analytics.
- Administrative controls.
- API integration.
- Custom educational content.

### 18.2. Market Entry Strategy

Phase 1:
- Individual students.
- Individual teachers.
- Free product testing.

Phase 2:
- Private academies.
- Teacher subscriptions.
- Small educational organizations.

Phase 3:
- Schools.
- Universities.
- Institutional contracts.

Phase 4:
- Educational publishers.
- LMS providers.
- International partnerships.

### 18.3. Competitive Differentiation

ChemVision must not compete only on the number of available molecules or simulations.

Its main differentiation should be:

1. A shared scientific engine.
2. Interactive 3D learning.
3. AI explanations adapted to educational level.
4. Teacher-oriented lesson creation.
5. Multilingual content.
6. Learning analytics.
7. Integration between calculations, visualization, and explanations.

---

# PART VI. DEVELOPMENT ROADMAP

## 19. Phase 0 – Planning and Foundation

Duration: 1–2 days.

Tasks:
- Define product scope.
- Create repository.
- Design architecture.
- Select technologies.
- Establish UI design system.
- Prepare element datasets.
- Prepare initial molecule datasets.

Deliverables:
- PRD.
- Technical Specification.
- Repository.
- Architecture diagram.
- Initial UI prototype.

## 20. Phase 1 – Chemistry Core

Duration: 2–3 days.

Tasks:
- Implement periodic table.
- Implement element details.
- Implement molecular formula parser.
- Implement molar mass calculator.
- Implement mole calculator.
- Add unit handling.
- Write automated tests.

Deliverables:
- Functional chemistry engine.
- Element database.
- Calculation API.
- Unit tests.

## 21. Phase 2 – Visualization

Duration: 2–3 days.

Tasks:
- Build atomic viewer.
- Integrate molecular viewer.
- Add molecule library.
- Implement model interaction.
- Implement mole particle visualization.
- Connect calculations to visualization.

Deliverables:
- 3D molecular viewer.
- Atomic educational viewer.
- Interactive mole simulation.

## 22. Phase 3 – Generative AI

Duration: 2 days.

Tasks:
- Integrate LLM provider.
- Implement AI Tutor.
- Create multilingual prompt templates.
- Add educational-level adaptation.
- Connect Chemistry Engine results.
- Validate structured AI outputs.

Deliverables:
- AI Tutor.
- AI explanation workflow.
- Prompt versioning.

## 23. Phase 4 – Teacher Mode

Duration: 1–2 days.

Tasks:
- Build teacher dashboard.
- Implement lesson generation.
- Implement quiz generation.
- Allow teachers to edit generated content.
- Add PDF export.

Deliverables:
- Teacher Mode.
- Lesson generator.
- Quiz generator.

## 24. Phase 5 – Testing and Research

Duration: 1–2 days.

Tasks:
- Test chemistry calculations.
- Validate molecular data.
- Test AI responses.
- Run usability pilot.
- Collect evaluation results.
- Generate charts.

Deliverables:
- Test reports.
- Research results.
- Demo-ready product.

## 25. Phase 6 – Final Submission

Tasks:
- Prepare screenshots.
- Record product demonstration.
- Complete Korean report.
- Prepare references.
- Test deployment.
- Verify LMS submission files.

Final Deliverables:
1. Working ChemVision AI application.
2. Source code.
3. Project documentation.
4. Experimental evaluation.
5. Korean final report.
6. Product demonstration video.

---

# PART VII. MVP ACCEPTANCE CRITERIA

## 26. Definition of Done

The initial MVP is considered complete when the following conditions are satisfied.

### Periodic Table
- [ ] All 118 elements are displayed.
- [ ] Search works.
- [ ] Element details are displayed.
- [ ] Korean, Vietnamese, and English names are available.

### Chemistry Engine
- [ ] Molecular formulas are parsed correctly for supported inputs.
- [ ] Molar mass calculations pass reference tests.
- [ ] Mole calculations work.
- [ ] Particle calculations work.
- [ ] Units are validated.
- [ ] Calculation steps are displayed.

### Visualization
- [ ] Atomic model can be inspected.
- [ ] Molecular model can be rotated.
- [ ] Atoms and bonds are displayed.
- [ ] Mole simulation responds to input changes.

### Generative AI
- [ ] AI Tutor works.
- [ ] Three languages are supported.
- [ ] Educational-level adaptation works.
- [ ] Verified calculation results can be explained.
- [ ] Invalid AI output is handled safely.

### Teacher Mode
- [ ] Teacher can generate a lesson.
- [ ] Teacher can edit lesson content.
- [ ] Teacher can generate quizzes.
- [ ] Teacher can export teaching material.

### Quality
- [ ] No critical application errors.
- [ ] API keys are protected.
- [ ] Responsive layout works.
- [ ] Core functions have automated tests.
- [ ] Scientific limitations are clearly disclosed.

---

# PART VIII. FUTURE DEVELOPMENT

## 27. Long-Term Features

After the MVP is stable, ChemVision can expand into:

### Advanced Chemistry Simulation
- Chemical equilibrium.
- Reaction kinetics.
- Thermodynamics.
- Electrochemistry.
- Molecular orbital visualization.
- Acid-base titration.

### AI Learning Personalization
- Student knowledge profiling.
- Misconception detection.
- Adaptive exercises.
- Personalized learning paths.

### Teacher Platform
- Live classroom presentation.
- Interactive classroom experiments.
- Learning outcome analysis.
- AI-assisted curriculum mapping.

### Enterprise Platform
- School administration.
- Multi-tenant architecture.
- LMS integration.
- Institutional analytics.
- White-label services.
- External API.

### International Expansion
- Korean educational curriculum.
- Vietnamese educational curriculum.
- English-language curriculum.
- Additional localization.

---

# PART IX. RISKS AND MITIGATION

## 28. Technical and Product Risks

### Risk 1: Scientific Inaccuracy

Problem:
LLMs may generate incorrect scientific explanations.

Mitigation:
- Deterministic Chemistry Engine.
- Verified reference datasets.
- AI output validation.
- Human expert review.

### Risk 2: Visualization Complexity

Problem:
Full scientific 3D simulation can be computationally expensive.

Mitigation:
- Start with curated molecular structures.
- Use optimized rendering.
- Separate educational animations from scientific simulation.
- Introduce advanced visualization gradually.

### Risk 3: Excessive MVP Scope

Problem:
Supporting all chemistry levels immediately would create an unmanageable workload.

Mitigation:
- Build reusable chemistry services.
- Prioritize a limited set of learning modules.
- Expand educational content incrementally.

### Risk 4: AI API Costs

Problem:
Unrestricted AI usage can increase operating costs.

Mitigation:
- Rate limits.
- Response caching.
- Token limits.
- Usage-based subscriptions.
- Smaller models for simpler tasks.

### Risk 5: Competition

Problem:
Existing chemistry education platforms already provide simulations and molecular visualization.

Mitigation:
- Focus on the integrated student-teacher workflow.
- Develop multilingual capabilities.
- Provide AI-assisted teaching tools.
- Build classroom analytics.
- Validate willingness to pay.

### Risk 6: Student Privacy

Problem:
The platform may handle data from minors.

Mitigation:
- Minimize personal information.
- Use appropriate parental and institutional consent workflows.
- Restrict data access.
- Define retention policies.
- Review applicable privacy regulations in each target market.

---

# PART X. FINAL PRODUCT STRATEGY

## 29. Final Vision

ChemVision AI should become more than a chemistry calculator or molecular visualization website.

It should be an integrated educational environment where:

- Students explore scientific concepts visually.
- AI explains difficult topics.
- Chemistry calculations remain scientifically reliable.
- Teachers prepare lessons more efficiently.
- Schools manage interactive chemistry learning.
- Educational publishers integrate scientific visualization into digital content.

### Core Product Identity

**ChemVision AI**

See Chemistry. Understand Chemistry. Teach Chemistry.

### Product Priorities

Priority 1:
Scientific accuracy.

Priority 2:
Interactive visualization.

Priority 3:
Educational AI.

Priority 4:
Teacher productivity.

Priority 5:
Institutional scalability.

### Final Development Principle

Build a reliable chemistry foundation first, then connect visualization and Generative AI to that foundation.

Do not build a chatbot and attempt to turn it into a chemistry platform afterward.

The Chemistry Engine must be the scientific foundation of the entire product.

---

**END OF DOCUMENT**

**Document:** ChemVision AI – PRD & Technical Specification  
**Version:** 1.0  
**Status:** Proposed Product Specification  
**Next Step:** Technical Architecture Validation and MVP Implementation