# Experiment design

This document covers two studies:

- **Study 1:** a pilot study of the mole concept.
- **Study 2:** an AI tutor evaluation.

## Study 1: Mole-concept pilot

### Research questions

- **RQ1.** Does interactive visualisation, together with engine-verified step-by-step feedback, improve understanding of the mole concept compared with traditional explanation?
- **RQ2.** Does adding the AI tutor (with verified context) improve learning further?
- **RQ3.** How usable and satisfying do learners find the system?

### Design

The study is a between-subjects pre-test / post-test design with three conditions:

| Group | Condition |
|---|---|
| A_traditional | Text and worked-example handout only |
| B_visualization | ChemVision mole calculator, particle simulation and molecule viewer, with no AI |
| C_full | Group B plus the AI tutor, using prompt C |

### Participants

- **Target:** high-school or first-year students with no previous university chemistry, about 10–15 per group.
- **Assignment:** random, stratified by pre-test score.
- **Ethics:** informed consent, and no personal data beyond a pseudonymous ID.

### Procedure

The session takes about 50 minutes:

1. Pre-test: 10 items, 10 minutes.
2. Learning session: 25 minutes.
3. Post-test: a parallel form, 10 minutes.
4. Short survey: SUS and satisfaction on a 1–5 scale, 5 minutes.

### Instruments

- **Test items** come from `datasets/educational_content/question_bank.json`, topics `mole_concept` and `molar_mass`. Two parallel forms are matched on difficulty.
- **Usability** is measured with the System Usability Scale.

### Measures

| Measure | Definition |
|---|---|
| Learning gain | post − pre |
| Normalised gain (Hake) | g = (post − pre) / (max − pre) |
| Efficiency | Completion time |
| Satisfaction | Survey score |

### Analysis

`research/evaluation/learning_gain.py` reports:

- the mean, SD and 95% CI of the gain for each group;
- Welch's t-test or one-way ANOVA;
- non-parametric checks (Mann–Whitney U or Kruskal–Wallis);
- a figure.

### Data

Each participant is one row in `research/datasets/pilot_scores.csv`, with the columns `participant_id, group, pre, post, max_score, completion_minutes, satisfaction_1to5`. The file currently contains only the header row: **no participant data has been collected yet, and none is simulated.**

### Threats to validity

- The sample is small, so this is a feasibility study only.
- Novelty effect.
- Possible differences in teacher effects between sessions.
- Test–retest familiarity. Parallel forms mitigate this.

## Study 2: AI tutor evaluation

### Dataset

`research/datasets/ai_eval_questions.json` has 32 items. They cover 9 categories in ko, vi and en and 3 levels. Each item has:

- the expected answer;
- `must_include` and `must_not_include` terms (the forbidden terms target known misconceptions);
- a source.

### Conditions

| Condition | Description |
|---|---|
| Offline verified mode | No LLM |
| Prompt A | Basic |
| Prompt B | Structured |
| Prompt C | Verified context, with engine results injected |

### Automatic metrics

`ai_eval.py` reports:

- keyword accuracy;
- number of answers that used the engine;
- uncertainty flags;
- schema validity;
- latency;
- tokens.

### Human review

PRD §9.7 calls for a review by a chemistry teacher. A teacher rates a stratified subset of 30% of the answers (accurate / partially accurate / inaccurate / harmful) in the `expert_verdict` column. Inter-rater agreement is computed with Cohen's κ if there are two raters.

### Hypothesis

Prompt C gives higher numerical accuracy than prompt A, because the numbers come from the engine. On conceptual questions the prompts should perform similarly.
