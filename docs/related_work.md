# Related work: when does a multi-agent coding team beat a single agent?

Scan done 2026-12-06 for the Team Coding Agent project. Question: across papers and open-source
systems, on what kinds of tasks do planner/coder/reviewer-style teams gain over a single agent,
and why do they so often not? Papers marked *(not read in full)* were read from the abstract only.

## 1. The honest picture: gains are small and task-dependent

**Large controlled study.** [Kim et al. 2025, *Towards a Science of Scaling Agent Systems*](https://arxiv.org/abs/2512.08296)
ran 260 configurations (single agent vs independent / centralized / decentralized / hybrid teams,
three model families, tools and compute held fixed). Findings that map directly onto our results:

- *Architecture–task alignment decides everything.* Gains range from +80.8 % on a decomposable
  financial-reasoning benchmark to −39…−70 % on sequential planning.
- *Capability saturation.* Once the single-agent baseline is already strong (they fit a turning
  point around 45 % task success), coordination gives diminishing or negative returns: "high
  single-agent performance leaves less room for coordination gains."
- *Tool-heavy tasks pay a coordination tax.* The efficiency × tools interaction is the second
  largest effect (β = −0.267); on their tool-rich Workbench the single agent (0.466) matched or
  beat centralized (0.463) and hybrid (0.452) teams. They name 16-tool software engineering as
  the archetype. A news summary of v3 of the paper says every multi-agent architecture scored
  2–15 points *below* the single agent on a 20-task SWE-bench Verified sample; I could not reach
  that section of the paper, so treat that number as second-hand.
- Centralized coordination (an orchestrator that verifies) propagates errors less than
  decentralized designs, at ~285 % communication overhead.

**Direct SA-vs-MA study on code review.** [Li, Dam & Ahmed 2026, *When Single Agent Is Enough*](https://arxiv.org/abs/2611.23283)
compared single-agent and multi-agent reviewers (GPT-4o-mini, 328 Java instances from CuRev).
Single agents produced more valid comments (97.8 % vs 79.6 % for the ReAct pair; 94.7 % vs 89.3 %
for the other pair) and equal or better refinements, at 1/10–1/30 of the tokens (1.6 k vs 47 k per
instance for one pair). Their explanation: long-context, tool-using models have absorbed most of
what role-splitting used to add, and the extra agents mostly add deliberation.

**Ten-benchmark cost/accuracy study.** [Fu et al. 2026, *Do More Agents Help?*](https://arxiv.org/abs/2606.05670)
compared six multi-agent workflows against one single-agent controller on ten benchmarks. On
HumanEval the single agent (85.0 %) beat three of six teams; on MBPP most teams beat it by 4–8
points. Pooled over all benchmarks the best team gained +3 points for 1.3× the tokens; no
workflow won everywhere.

**Repository-scale generation.** [Donato et al. 2026, IEEE Software](https://doi.org/10.1109/MS.2026.3701516)
(planner / dynamic coder roles / assessor on ChatDev 2.0, GPT-5, 12 Java repos). The reflexive
team beat the single LLM on requirement coverage (78 % vs 61 %) and code structure, with the
biggest gain on *moderate* projects (85 % vs 32 %) and a *loss* on trivial ones (86 % vs 94 %).
Compile rate stayed low for both (40 % vs 31 %); no tests were run. The pattern — single model
wins on small tasks, team wins once the task outgrows one pass — is the same shape we see.

**Where teams do post wins.** [Agyn](https://arxiv.org/abs/2602.01465) (coordinator / researcher /
engineer / reviewer, each in its own sandbox) reports 72.2 % on SWE-bench-500 against 65.0 % for
mini-SWE-agent with the same base model — but only +0.4 over OpenHands and over mini-SWE-agent
with a stronger model, with no ablation of the review step and no cost figures.
[AgentCoder](https://arxiv.org/abs/2312.13010) *(not read in full)* (programmer / test designer /
test executor) reports 91.5 % pass@1 on HumanEval-class tasks with GPT-4 vs 86.8 % for the best
single-agent baseline; its key design choice is a **test designer that never sees the code**.

**And the counter-example that reset the field.** [Agentless](https://arxiv.org/abs/2407.01489)
*(not read in full)* — a fixed localize → repair → validate pipeline with no agent autonomy — was,
at publication, the best open-source result on SWE-bench Lite at the lowest cost; the authors'
point is that the agentic machinery was adding cost, not resolution rate.

## 2. Why reviewers rubber-stamp

[Cemri et al. 2025, *Why Do Multi-Agent LLM Systems Fail?* (MAST, NeurIPS 2025 D&B)](https://arxiv.org/abs/2503.13657)
annotated 1,600+ traces from seven frameworks (MetaGPT, ChatDev, HyperAgent, …). Of 14 failure
modes, three are verification failures — *incorrect verification* 9.1 %, *no or incomplete
verification* 8.2 %, *premature termination* 6.2 % of all failures. Their observation is exactly
ours: "many existing verifiers perform only superficial checks, despite being prompted to perform
thorough verification" (e.g. a chess program that compiled but ignored the rules). Two
interventions on ChatDev moved the needle: a clearer role/workflow specification (+9.4 %) and a
**high-level task-objective verification step** that checks the output against the original
request rather than against the code (+15.6 % on ProgramDev).

The underlying reason: [Huang et al. 2024, *LLMs Cannot Self-Correct Reasoning Yet*](https://arxiv.org/abs/2310.01798)
*(not read in full)* show that without *external* feedback a model's "self-correction" flips
correct answers to wrong about as often as the reverse. A reviewer that reads code and reasons
about it is intrinsic self-correction with a different prompt; a reviewer that **executes**
(runs the server, sends the request, runs a test) supplies external feedback. Our v2 reviewer
confirmed this in miniature: every rule it probed by HTTP was right, the one rule it judged by
reading was wrong.

## 3. What open-source systems actually do

- **Aider architect/editor** ([Gauthier 2024](https://aider.chat/2024/09/26/architect.html)):
  the most-used two-role split in practice. Role 1 *describes* the change, role 2 *writes the
  edit*. It won on aider's editing benchmark — but the gain comes from separating *reasoning from
  formatting*, and it pays most for reasoning models that are bad at emitting exact diffs. That
  is a different mechanism from review, and it is cost-neutral or cheaper.
- **MetaGPT / ChatDev**: fixed SOP role pipelines (PM → architect → engineer → QA). MAST measured
  ChatDev at 33 % correctness on ProgramDev and AgentCoder measured 138–260 k tokens per
  HumanEval problem for these frameworks; both are now mostly cited as what *not* to do.
- **OpenHands, SWE-agent, mini-SWE-agent, Claude Code**: single agent + good tools is the
  default; sub-agents exist for *context isolation* and *parallel* exploration, not for review.
- **Agyn**: team with a real PR-review loop; the only recent system with a clear SWE-bench win
  over a same-model single agent, and it attributes it to mixing models per role rather than to
  the review step alone.

## 4. What this means for our project

1. **Our null result is the expected result.** Three independent 2025–26 studies (Kim, Li, Fu)
   find that once a strong model solves >~50 % of a task alone, adding agents returns ±a few
   points at 1.3–30× the tokens. Our 93–100 % baselines are deep in the saturation regime, and
   our tasks are tool-heavy (fs, npm, playwright, supertest), the regime Kim et al. flag as worst
   for coordination. Report this as corroboration, with citations, not as a surprise.
2. **The lever that works is executed verification against the *task objective*.** MAST's
   +15.6 % came from checking the output against the request, not the code; AgentCoder's win
   came from tests written blind to the implementation; Huang et al. explain why reading-based
   review cannot work. Reviewer v2 was the right direction; the fix is to *forbid* approving a
   behavioural rule without an executed probe (test or request) and to make the reviewer write
   its probes before it sees the code (blind test designer), not after.
3. **Where a gap is plausible on our benchmark:** tasks where the single agent is below ~80 %
   (nba_standings at 79 %), and tasks with many *independent* modules where decomposition is
   parallel rather than sequential (Kim et al.'s decomposable regime; Donato et al.'s "moderate"
   projects). shop_ops is that shape; whether it is big enough is what tomorrow's team runs test.
4. **A cheaper split worth one experiment:** aider-style architect/editor — Sonnet writes the
   plan and acceptance list, a cheaper model writes the code, *no* reviewer. If it matches Sonnet
   solo at lower cost, that is a positive, publishable finding of a different kind
   (cost-matched quality), and it is the configuration practitioners actually use.
5. **Report cost alongside score, always.** Every paper above that found a gain also found a
   token multiplier of 1.3–30×; the ones that report only accuracy are the ones the field now
   discounts.

Coverage: for Kim et al. the sections after the Workbench results (including any SWE-bench
numbers) were truncated in the copy I could fetch, so the SWE-bench figure above comes from a
news summary and not from the paper; Agentless, AgentCoder and Huang et al. were read from their
abstracts and search snippets only; the other five were read as fetched full-text accounts, so an
exact figure should be checked against the paper before it goes in the report.
