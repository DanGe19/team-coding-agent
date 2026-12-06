# Four papers that frame our result

Selected 2026-12-06 from the wider scan in [`related_work.md`](related_work.md). Each entry: what
the paper measured, the numbers we will cite, and the sentence in our report it supports. All four
were read as full-text accounts (not abstracts); figures should still be checked against the PDF
before they go into the final report.

---

## 1. Kim et al. 2025 — *Towards a Science of Scaling Agent Systems*
[arXiv:2512.08296](https://arxiv.org/abs/2512.08296)

**What they did.** 260 controlled configurations: one single-agent system (SAS) and four
multi-agent architectures (independent, centralized, decentralized, hybrid), three model families,
six agentic benchmarks, with tools and compute held fixed.

**Numbers to cite.**
- SWE-bench Verified: SAS 0.522; *every* multi-agent variant scored lower — best hybrid 0.511
  (−2.1 %), worst independent 0.444 (−14.9 %). Terminal-Bench: SAS 0.344, centralized 0.278 (−19.2 %).
- Where teams win: Finance Agent (decomposable sub-questions) SAS 0.349 → centralized 0.631 (+80.8 %).
  Where they lose most: PlanCraft (sequential planning) −39 % to −70 %.
- **Capability saturation**: "tasks where single-agent performance already exceeds 45 % accuracy
  experience negative returns from additional agents" (β = −0.236, p = 0.004 — the only term that
  survives their cluster-robust check). The 45 % rule matched 94 % of their SWE-bench /
  Terminal-Bench configurations.
- Tool-heavy tasks: efficiency × tool-count interaction β = −0.096, p = 0.002 (reported as a
  directional pattern).
- Overhead vs SAS: centralized +285 % tokens, hybrid +515 %; turns 7.2 → 44.3; success per 1 k
  tokens 67.7 (SAS) vs 21.5 (centralized).

**How it maps to us.** Our single-agent baselines are 79–100 %, far above 45 %; our tasks use
seven tool families (fs, todo, npm, supertest, playwright, http). We are squarely in the regime
where Kim et al. predict zero or negative returns, and we measured exactly that on five of six
tasks (±1–2 tests at 1.3–2× cost). The one task below 80 % (nba_standings, 79 %) is the one where
the team gained (+1 and +3 tests).

**Report sentence.** "Kim et al. (2025) find that once a single agent already exceeds ~45 %
success, adding agents yields negative returns, and that on SWE-bench Verified all four
multi-agent architectures scored below the single agent; our results on from-scratch web-app tasks
reproduce this pattern at a much higher baseline."

---

## 2. Cemri et al. 2025 — *Why Do Multi-Agent LLM Systems Fail?* (MAST)
[arXiv:2503.13657](https://arxiv.org/abs/2503.13657), NeurIPS 2025 Datasets & Benchmarks

**What they did.** Annotated 1,642 execution traces from seven multi-agent frameworks (ChatDev,
MetaGPT, HyperAgent, AppWorld, Magentic-One, AG2, …) into a 14-mode failure taxonomy; human
inter-annotator κ = 0.88; an LLM annotator reaches κ = 0.77.

**Numbers to cite.**
- Failure shares: system-design issues 44.2 %, inter-agent misalignment 32.3 %,
  **task verification 23.5 %** — FM-3.3 *incorrect verification* 9.1 %, FM-3.2 *no or incomplete
  verification* 8.2 %, FM-3.1 *premature termination* 6.2 %.
- Framework failure rates on their coding benchmark: ChatDev 66.7 %, MetaGPT 60.0 % (ProgramDev);
  HyperAgent 74.7 % (SWE-bench Lite).
- Their wording: verifiers "perform only superficial checks, despite being prompted to perform
  thorough verification" — e.g. checking that code compiles, not that it does the task.
- ChatDev case study: stricter verifier/role prompts 25.0 → 34.4 %; adding a review loop that only
  ends when the reviewer is satisfied 25.0 → 40.6 % on ProgramDev (HumanEval 89.6 → 90.3 → 91.5).
  The authors call even these gains "not substantial".
- Insight 3: "Multi-level verification is needed … sole reliance on final-stage, low-level checks
  is inadequate."

**How it maps to us.** In 44 Sonnet reviews our v1 reviewer rejected once; our v2 reviewer, with
an HTTP probe tool, verified 10 of 11 rules by request and the one it judged by *reading the code*
was the one that was wrong. That is FM-3.3 (incorrect verification) in miniature, and the MAST
remedy — check against the task objective, not the code — is what our v2 prompt asked for but did
not enforce.

**Report sentence.** "MAST attributes 23.5 % of multi-agent failures to verification, noting that
verifier agents perform only superficial checks even when prompted otherwise; our reviewer logs
show the same behaviour, and the single rule it verified by reading rather than by executing was
the one it missed."

---

## 3. Donato et al. 2026 — *An Evaluation of Role-Based Multi-Agent Code Generation on Repository-Scale Java Projects*
[IEEE Software, doi:10.1109/MS.2026.3701516](https://doi.org/10.1109/MS.2026.3701516)

**What they did.** Regenerated 12 open-source Java repositories from an SRS with GPT-5, comparing
a single LLM call ("LLM-only") against a ChatDev-based planner / coders / assessor team with a
reflexive loop. Repos grouped by size: trivial 0–2 k LOC, simple 2–10 k, moderate 10–40 k, complex
> 40 k. Metric: LLM-judged requirement coverage ("scenario intent") plus compile rate; five runs
each.

**Numbers to cite.**
- Scenario intent, LLM-only vs team: trivial **94 % vs 86 %** (single wins), simple 56 % vs 67 %,
  moderate **32 % vs 85 %**, complex 61 % vs 72 %.
- Compile rate stays low for both (27–36 % vs 33–43 %).
- Cost: LLM-only ≈ 20 min / 46 k tokens / $0.25; team ≈ 1 h 10 min / 160 k tokens / $0.85 per project.

**Two caveats we must state.** (a) Their baseline is one generation step with no tools, compiler
or iteration; ours is an agent with tools, tests and 100 turns. Much of their gap is
"iteration vs no iteration", not "team vs one agent". (b) Their metric is a judge's coverage score,
not behavioural tests; compile rates of ~35 % mean most generated code did not run.

**How it maps to us.** The *shape* is ours: the single model wins on small tasks and the team only
pays off once the task outgrows one pass. Our kanban/pixel_board/order_flow sit in their "trivial"
band; shop_ops (~440 reference LOC) is still below their "simple" band. This is the paper that
motivates our size axis (small → medium → large → XL) and our secondary requirement-coverage metric.

**Report sentence.** "Donato et al. (2026) report that a role-based team loses to a single model on
trivial projects (86 % vs 94 % requirement coverage) and wins on moderate ones (85 % vs 32 %); our
tasks fall at the small end of their scale, which predicts the tie we observe, and motivates the
size axis in Section X."

---

## 4. Huang et al. 2024 — *Large Language Models Cannot Self-Correct Reasoning Yet*
[arXiv:2310.01798](https://arxiv.org/abs/2310.01798), ICLR 2024

**What they did.** Tested *intrinsic* self-correction — the model re-examines its own answer with
no external signal — on GSM8K, CommonSenseQA and HotpotQA with GPT-3.5 and GPT-4, and compared
multi-agent debate with plain self-consistency.

**Numbers to cite.**
- GPT-4 after two self-correction rounds: GSM8K 95.5 → 89.0, CommonSenseQA 82.0 → 80.0,
  HotpotQA 49.0 → 43.0. GPT-3.5 CommonSenseQA 75.8 → 41.8.
- Flip analysis (GPT-3.5, GSM8K): correct→incorrect 8.8 % vs incorrect→correct 7.6 %; the model
  "can't reliably judge whether its own reasoning is correct".
- Multi-agent debate vs majority vote with the same number of samples: 83.0 vs 88.2 — "any gains
  come from consistency, not self-correction".
- "When valid external feedback is available, it is beneficial to leverage it properly": code
  execution and unit tests are their examples of feedback that does work.

**How it maps to us.** A reviewer that reads the coder's code and reasons about it is intrinsic
self-correction with a second persona; a reviewer that runs the server and sends the request has
external feedback. This is the mechanism behind both our null result (reading-based review adds
nothing) and the one place a reviewer did catch things (executed probes).

**Report sentence.** "Huang et al. (2024) show that without external feedback a model's
self-review flips correct answers to wrong as often as the reverse, while execution feedback helps;
this predicts that a reviewer must *execute* to add value, which is what our reviewer logs show."

---

## How the four fit together in the report

1. **Expectation (Kim):** above ~45 % single-agent success, teams should not help; tool-heavy
   coding is the worst case. → Our baselines are 79–100 %.
2. **Mechanism (Huang + MAST):** reviewers rubber-stamp because reading is intrinsic
   self-correction; only executed checks against the task objective work. → Our reviewer rejected
   1/44 times; v2 caught what it probed and missed what it read.
3. **Where a gap can appear (Donato + Kim):** when the task outgrows one pass and decomposes into
   parts. → nba_standings (79 % baseline, format-heavy spec): planner's per-task acceptance lists
   fixed the two format errors the single agent made; +1 and +3 tests at lower cost. The size axis
   (kanban → order_flow → shop_ops → XL) tests this directly.

Secondary references, if space allows: Fu et al. 2026 ([arXiv:2606.05670](https://arxiv.org/abs/2606.05670))
— six multi-agent workflows on ten benchmarks, best pooled lift +3 points for 1.27× tokens, "no
workflow leads on every benchmark" (note: on HumanEval/MBPP several teams *did* beat the single
agent by 3–10 points, so cite it for cost, not as a null result); Li et al. 2026
([arXiv:2611.23283](https://arxiv.org/abs/2611.23283)) — single-agent code reviewers match or beat
multi-agent ones at 1/10–1/30 the tokens (GPT-4o-mini, LLM-judged, so weaker evidence).

Coverage: all figures above come from fetch-tool accounts of the PDFs rather than the PDF text
itself; check any number against the paper before it goes into the final report. The arXiv records
of all four papers were confirmed; the IEEE DOI resolved to the Donato paper.
