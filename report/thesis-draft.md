# A Hybrid Recommendation Framework for First-Session Users in Online Grocery Shopping

Rahmonov Fayzirahmon (SWE2309439) — Bachelor of Engineering in Software Engineering
(Honours), Xiamen University Malaysia — Supervisor: Subashini Raghavan

Status key: **[DRAFT]** written and ready for supervisor review · **[PENDING]** outline only,
not yet written · **[BLOCKED]** cannot be written until a listed experiment is run.

Kept in sync with `claude/thesis-draft.md` in the "FYP 2 start" Claude project — that copy
is the canonical one; this repo copy exists so the draft travels with the code.

---

## CHAPTER 1 — INTRODUCTION  [DRAFT]

### 1.1 Background

Online grocery shopping has grown substantially in the years following the COVID-19
pandemic, shifting a category that was traditionally driven by habit and physical
familiarity with a store layout into a setting mediated entirely by a recommendation
interface. This shift creates a specific and under-studied difficulty: a first-time or
first-session shopper arrives with no purchase history for the platform to draw on, yet
still expects a usable, relevant experience from their very first interaction. In a
systematic review of 50 online grocery recommender systems, Jansen et al. (2024)
conclude that (a) preference-based recommender systems have not integrated explicit
consumer data directly into the recommendation process, (b) such systems are usually
evaluated on system performance rather than consumer outcome, and (c) they usually rely
on opaque implicit tracking, which raises data-transparency concerns for consumers. All
three observations are magnified at the first session: there is no implicit behavioural
signal yet to track, so a system limited to implicit data has essentially nothing to work
with at the exact moment a new shopper needs the most help.

The wider recommender-systems literature treats the cold-start user problem — a user
whose interaction history is too short or non-existent for reliable prediction — largely
as a problem to be compensated for by eliciting auxiliary information and combining
multiple sources of evidence, rather than one with a single closed-form solution
(Abdullah et al., 2021; Feng et al., 2021). Nguyen et al. (2024) show that adaptively
questioning a new user during onboarding meaningfully improves the resulting user model
compared with a fixed seed profile, which motivates treating onboarding as an active,
designed input rather than a fallback. Separately, session-oriented research shows that
the quality of early recommendations can be improved using contextual, temporal, and
side-information signals gathered within or around the session itself, and that useful
patterns can be extracted even for users who have not yet purchased anything (Esmeli et
al., 2024; Bauer & Jannach, 2024; Panteli & Boutsinas, 2023). For basket-oriented
recommendation specifically, this suggests real potential in combining short-term
behavioural traces — the items a shopper has already placed in their basket during the
current session — with complementary product-side information.

The grocery domain adds a further, domain-specific complication on top of the general
cold-start problem: grocery purchasing is heavily habitual, with repeat consumption
identified as a dominant behavioural driver (Ariannezhad et al., 2022). Most existing
grocery recommendation models are biased toward one side of a repetition–exploration
trade-off — either favouring safe, already-familiar repeat purchases, or favouring novel
items — and rarely balance the two (Li et al., 2023). For a first-session user, this
trade-off is at its most acute: the system has no purchase history to lean on for
"safe" repeat recommendations, yet also cannot ignore the practical reality that grocery
carts are still substantially built from staple, habitual items.

### 1.2 Problem Statement

Taken together, the literature suggests three distinct information sources are available
for a new online grocery shopper before any purchase history exists: explicit onboarding
information (preferences a user states directly, e.g. at sign-up), emerging session or
basket signals (the items the shopper adds to their basket during the current session,
however few), and product-side information (content such as product names, aisles, and
departments, independent of any one user's behaviour). However, how these three signal
types should be combined — and, critically, how their relative importance should change
as a first session progresses from an empty basket to one with several items already
in it — remains unexplored in the grocery domain specifically, because explicit-data use
and rigorous evaluation practices are both underdeveloped in existing grocery
recommendation research (Jansen et al., 2024).

This results in a clear need for a recommendation method that explicitly supports
first-session grocery users under cold-start conditions, rather than treating the first
session as a degenerate case of a general next-basket recommendation problem. This
project addresses that need by developing a stage-aware hybrid recommendation framework
for first-session online grocery shoppers, and by empirically examining whether, and how,
combining onboarding preferences, basket-based evidence, and content-based similarity
improves recommendation quality over standard frequency-based baselines across the
successive stages of a first shopping session.

### 1.3 Aims and Objectives

**Aim.** To design and evaluate a stage-aware hybrid recommendation framework for
first-session, cold-start users in grocery e-commerce.

**Objectives.**

1. To analyse the drawbacks of existing recommendation methods with respect to the
   first-session cold-start problem and the repetition–exploration imbalance in grocery
   e-commerce.
2. To develop a hybrid recommendation framework combining onboarding-based preferences,
   basket-based (item co-occurrence) signals, and content-based filtering for first
   sessions in a grocery application, with the relative weighting of each component
   changing as the session progresses from an empty basket onward (a "stage-aware"
   design).
3. To evaluate the proposed framework against two frequency-based baselines (Global
   Popularity and Item Co-occurrence) using exact-hit accuracy (Recall@K), ranking
   quality (NDCG@K), and metrics that separate habitual-repeat accuracy
   (Recall_rep@K) from novel-exploration accuracy (Recall_expl@K).

A note on Objective 2, stated here for transparency and expanded with full evidence in
Chapter 5: all three proposed components (onboarding, basket co-occurrence, and
content-based similarity) were implemented and empirically compared, including in
several stage-weighting configurations. Content-based similarity was found not to
improve recommendation quality in this task and is *not* part of the final proposed
model; it is retained and reported as a deliberately tested, rejected design, with an
evidence-based explanation, rather than a silently abandoned direction (see
`docs/decisions.md` D5). Objective 2 is evaluated as "was this component space explored
and empirically compared," not as "did every component survive into the final model."

### 1.4 Scope of Study

The framework is developed and evaluated entirely offline against the public Instacart
Market Basket Analysis dataset, which is used both as the source of real grocery
purchase histories and, through a simulated first-session protocol, as a stand-in for
live shopper behaviour on an online grocery platform. Two complementary operationalisations
of "first session" are implemented and compared as a robustness check rather than a
single fixed definition (see `docs/decisions.md`, D1): the user's real first Instacart
order, and a masked-last-order protocol standard in the next-basket-recommendation
literature. Onboarding answers are not collected from real users; they are simulated
from each held-out user's own non-target purchase history (top departments/aisles),
with an explicit sensitivity analysis (`docs/decisions.md`, D2) quantifying how much of
the framework's benefit depends on those simulated answers being accurate.

The original project proposal additionally scoped a live backend (ASP.NET Core /
PostgreSQL) and a React frontend with latency testing, to mimic a production onboarding
and recommendation flow. During the MVP phase, effort was deliberately reallocated away
from that production-style infrastructure and toward the depth of the offline evaluation
protocol itself — the two-protocol robustness check, the per-stage weight tuning, the
ablation against a fixed-weight hybrid, and (per this revision) a formal significance
test and an onboarding-noise sensitivity study. This reallocation follows directly from
Jansen et al.'s (2024) observation that grocery recommendation is "not only an
algorithmic problem, but also a methodological and evaluation one": a convincing offline
evaluation is judged to provide more thesis-relevant evidence than a full production
stack around a comparatively under-evaluated model would. A lightweight demonstration
interface (a local Streamlit app) is still planned to make the framework's stage-aware
behaviour inspectable, but it is a demonstration aid, not a production system, and no
live A/B testing or real-user interface study is within scope.

### 1.5 Significance of Study

The continued growth of online grocery shopping has made product discovery during the
very first encounter with a platform a practically important problem for grocery
e-commerce operators: a first session that feels irrelevant or generic risks losing a
shopper before any behavioural data can be collected to improve on it. This project
contributes a concrete design for combining explicit onboarding information with
emerging basket signals in a way that is stage-aware rather than static, offering a
recommendation policy that could reduce first-visit friction without requiring any
purchase history. Because the framework is explicitly evaluated on both repeat-purchase
accuracy and novel-item discovery accuracy, it also speaks directly to a filter-bubble
concern raised in the literature: a system that only ever reinforces a shopper's
onboarding-stated preferences risks trapping them in a loop of the same routine
purchases, whereas the evaluation framework here is designed to make that trade-off
visible and measurable rather than incidental.

Academically, the project occupies a position the reviewed literature leaves open (see
Chapter 2, "Evaluation and Research Gaps"): no existing grocery recommendation pipeline
was found that combines onboarding evidence, live basket evidence, and content-based
similarity specifically for first-session traffic, evaluated with a protocol tight
enough to distinguish repeat from exploratory recommendation quality. The project's
empirical finding that content-based similarity does *not* help this task — and the
substitutes-versus-complements explanation offered for why — is itself a contribution:
it is a concrete, evidence-based caution against an intuitively appealing design choice
that the existing literature had not directly tested in this setting.

### 1.6 Thesis Organization

This thesis is organized into six chapters. **Chapter 1** has introduced the background
to first-session cold-start recommendation in online grocery shopping, stated the
problem, the aim and objectives, the scope, and the significance of the study.
**Chapter 2** reviews the relevant literature across six themes: the state of online
grocery recommendation research; solutions to the new-user cold-start problem; hybrid
modelling strategies; session-aware and contextual signals; next-basket dynamics and the
repetition–exploration trade-off; and evaluation practices and the research gaps they
leave open. **Chapter 3** describes the research methodology, including the data
protocol, the two first-session definitions and their robustness comparison, the
stage-aware hybrid design, the evaluation metrics, and an explicit threats-to-validity
analysis. **Chapter 4** presents the system implementation: the data pipeline, the three
recommendation components, the stage-aware weighting mechanism, and the tuning and
ablation process. **Chapter 5** presents and discusses the experimental results —
baseline comparisons, the stage-aware hybrid's performance, the rejected content-similarity
component, the significance test, and the onboarding-noise sensitivity study — interpreted
throughout against the repetition–exploration and cold-start framing established in
Chapter 2. **Chapter 6** concludes the thesis by revisiting each objective from Section
1.3 against the evidence gathered, stating the project's contributions and limitations,
and recommending directions for future work.

---

## CHAPTER 2 — LITERATURE REVIEW  [PENDING]

The proposal's literature review (Section V, "Literature Review", plus the Appendix I
synthesis matrix of 14 papers) is already strong raw material for this chapter and
should be expanded, not restarted. Planned structure, following the six themes already
established in the proposal:

1. 2.1 Introduction
2. 2.2 The State of Online Grocery Recommendation (Jansen et al., 2024, as the anchor
   survey)
3. 2.3 The New-User Cold-Start Problem (Abdullah et al., 2021; Nguyen et al., 2024)
4. 2.4 Hybrid Modelling Strategies (Feng et al., 2021 — RBPR; Sejwal & Abulaish, 2022)
5. 2.5 Session-Aware and Contextual Signals (Bauer & Jannach, 2024; Esmeli et al., 2024 —
   SESSIM; Panteli & Boutsinas, 2023)
6. 2.6 Next-Basket Dynamics: Repetition vs. Exploration (Ariannezhad et al., 2022 —
   ReCANet; Ariannezhad et al., 2023 — within-basket complementarity; Li et al., 2023 —
   reality check; Van Maasakkers et al., 2023; Zeng et al., 2024)
7. 2.7 Evaluation Methodologies and Research Gaps (Jansen et al., 2024; Li et al., 2023,
   2024 — beyond-accuracy evaluation)
8. 2.8 Summary and Research Gaps — close with a comparison table in the style of the
   A-grade benchmark thesis's Table 2.3, scoring reviewed approaches (RBPR, SESSIM,
   ReCANet, hybrid session-aware models, etc.) against the axes this project targets:
   uses onboarding info? complementarity-aware? evaluated on real grocery e-commerce
   data? handles the empty-basket / stage-0 case explicitly?

Target: 3–5 additional papers beyond the proposal's 14, per `docs/plan.md` Week 2, to
show the review has grown since the proposal rather than being pasted in unchanged.

## CHAPTER 3 — RESEARCH METHODOLOGY  [PENDING — partially BLOCKED]

Backbone already exists in `docs/decisions.md` (D1–D8) and the proposal's Research
Methodology section (8-step pipeline, data cleaning, evaluation protocol). Still to
write as thesis prose, structured as:

- 3.1–3.2 Research design (frame explicitly as an experimental, iterative ML research
  process — build → tune on validation → freeze → evaluate on test once — citing this
  as a recognized empirical methodology)
- 3.3 Data and protocol (Instacart, D1's two protocols, D3's split, D4's stages)
- 3.4 The three recommendation components and the stage-aware hybrid (D5)
- 3.5 Evaluation metrics and their justification (D6, plus the still-to-write
  justification paragraph against alternative NBR metrics — **[BLOCKED]** on drafting
  that paragraph, not on any experiment)
- 3.6 Threats to validity — **[BLOCKED]** the conclusion-validity discussion needs the
  D6 significance test and D2 sensitivity study results to be concrete rather than
  hypothetical; write the internal/external/construct subsections now, hold conclusion-
  validity for after those two runs

## CHAPTER 4 — SYSTEM IMPLEMENTATION  [PENDING]

Code already exists and matches this chapter's expected content almost directly:
`src/grocery_rec/{baselines,onboarding,content,hybrid,protocol,evaluate,metrics}.py`.
Writing this chapter is mostly documentation of decisions already made and code already
written — lowest-risk chapter to draft next once Chapter 3 is in place, since it can
reuse the same component descriptions from `docs/decisions.md` D5.

## CHAPTER 5 — RESULTS AND DISCUSSION  [BLOCKED]

Cannot be finalized until:
1. `scripts/run_significance.py` has been run on both protocols (D6) — decides whether
   the hybrid's win over Item Co-occurrence is reported as significant or hedged.
2. `scripts/run_onboarding_sensitivity.py` has been run on both protocols (D2) — decides
   how the onboarding component's contribution is qualified.
3. Weights are frozen and a single, final test-set run is made (per D3's
   tune-then-test-once discipline) — the current `results/*/hybrid_test.md` numbers are
   MVP-phase, not final.

A results-chapter skeleton (baseline comparison → hybrid vs. baselines → content-
similarity negative result → significance → onboarding-noise sensitivity → discussion
reconnecting every result to the repetition–exploration framing from Chapter 2) can be
drafted now with placeholder tables, to be filled once the above three runs complete.

## CHAPTER 6 — CONCLUSION  [PENDING]

Draft by revisiting each of the three objectives in Section 1.3 one at a time against
the Chapter 5 evidence, then Research Contributions, Limitations (state plainly:
Instacart/single-retailer only, simulated rather than real onboarding answers, offline
evaluation only — see `docs/plan.md` rigor checklist), and Future Work (candidates
already implicit in the project: a live onboarding UI, a smarter complementarity-
restricted content model per D5's future-work note, testing on a second grocery
dataset).
