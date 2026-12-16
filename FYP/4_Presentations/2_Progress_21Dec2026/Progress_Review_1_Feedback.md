# AdaptiShield: First Progress Presentation, Panel Recommendations

**Feedback received:** with the proposal acceptance, December 2026
**First progress presentation:** Monday 21 December 2026 (department notice)
**Team:** M. Ahmad Khan (23jzbcs0238), Aleena Khan (23jzbcs0229), Amna Noor (23jzbcs0230)
**Supervisor:** Engr Abdullah Burhan

## What the panel decided and asked for

1. **The proposal is accepted.** The proposal stays as written. Nothing in it changes.
2. **The task assigned for the first progress review.** Besides showing project progress, the team must give a **detailed literature review showing how AdaptiShield is novel or different from the works in proposal references [9], [13], [14], [15], [18], [19] and [20]**.

## Which works these are

The literature review numbers its references differently from the proposal. Use this table to match them.

| Proposal ref. | Work | Literature review ref. | Section of the review |
| :-: | :--- | :-: | :-: |
| [9] | Agent Security Bench (ASB), Zhang et al., ICLR 2025 | [12] | 7.1 |
| [13] | CaMeL: Defeating Prompt Injections by Design, Debenedetti et al., 2025 | [26] | 7.2 |
| [14] | AgentHarm, Andriushchenko et al., ICLR 2025 | [14] | 7.3 |
| [15] | OWASP Top 10 for LLM Applications 2025 | [33] | 7.4 |
| [18] | A Multi-Agent LLM Defense Pipeline, Hossain et al., 2025 | [34] | 7.5 |
| [19] | Polymorphic Prompt Assembling, Wang et al., DSN 2025 | [35] | 7.6 |
| [20] | OWASP LLM01:2025 Prompt Injection | [2] | 7.7 |

## What the presentation on 21 December must cover (department notice)

1. The progress completed so far.
2. A clear plan for finishing the FYP next semester.
3. Progress on the committee's recommendations from the last presentation.

Deck: `FYP/4_Presentations/2_Progress_21Dec2026/AdaptiShield_ProgressPresentation(21 dec).pptx`, built by `FYP/4_Presentations/2_Progress_21Dec2026/build_progress_presentation.js`.

## Status

- [x] **Detailed comparison written (16 Dec 2026).** New **Section 7** of `FYP/3_Literature_Review/AdaptiShield_Literature_Review.docx`, "Detailed comparison with the key references". It has one subsection per work, each covering *what it does*, *what it leaves open* and *how AdaptiShield differs*, followed by:
  - Table 6: the seven OWASP LLM01 mitigations, where AdaptiShield implements each, and its status;
  - Table 7: the seven works side by side;
  - 7.8: what is new, plus what AdaptiShield does **not** claim.
- [x] References [33], [34] and [35] added. Former Sections 7–9 are now 8–10, and former Tables 6–7 are now 8–9.
- [ ] The team reads Section 7 and agrees every claim before the review is submitted.
- [x] Slides: `FYP/4_Presentations/2_Progress_21Dec2026/AdaptiShield_ProgressPresentation(21 dec).pptx`, 14 slides with speaker notes. Slide 2 states the committee's request. Slides 3–5 show how AdaptiShield differs: benchmarks [9] [14], guidance [15] [20], and defenses [13] [18] [19]. Slide 6 explains why we use a local model rather than an API with guardrails. Progress is shown as about 40% (Phases 1–2 = 105 of 259 planned days): engine and backend built, 2 public benchmarks run on 180 of 823 cases. Results come from `adaptishield/paper/current/methodology-draft-v2.docx`. The plan and timeline slides use the proposal's Gantt dates unchanged. Reference numbers on the slides follow the proposal's list.
- [ ] Rehearse once as a team, about 15 minutes, and decide who presents which part.

## One-line answers for the panel

- **ASB [9]:** a benchmark showing that prompt-level defenses fail. AdaptiShield is a defense that decides on the tool call instead.
- **CaMeL [13]:** secure by rebuilding the agent, with a proof. AdaptiShield sits in front of an existing agent and borrows CaMeL's rule that only the user's request decides what harmful actions are allowed (the Layer 4 side-effect hold).
- **AgentHarm [14]:** the user is the attacker. In AdaptiShield the user is honest and the attack is hidden in tool output, so this is a different threat.
- **OWASP Top 10 [15]:** a list of risks with no measurements. AdaptiShield covers five of the ten (LLM01, LLM02, LLM03, LLM05, LLM06) with named layers and measures them on public benchmarks.
- **Hossain et al. [18]:** guard agents that judge the text of user prompts. AdaptiShield judges whether untrusted content changed the action, continues the task, and runs on 3–4B models. Indirect injection is an open problem in that paper.
- **PPA [19]:** random separators around untrusted text, which still relies on the model obeying them. AdaptiShield does not, and PPA could be added to Layer 1.
- **OWASP LLM01 [20]:** seven mitigations, neither combined nor measured. AdaptiShield implements all seven in one gateway and adds the causal check.

**The novelty in one sentence:** of these seven works, AdaptiShield is the only one that checks whether the content an agent read *caused* the action it is about to take. It also fits in front of an existing agent, keeps the task running, and lets a person supervise it.
