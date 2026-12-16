# AdaptiShield: Reference Papers and How Our Work Differs

This file covers every reference cited in the two FYP documents:

- **Proposal**: `FYP/1_Proposal/AdaptiShield_FYP_Proposal_BSCS2.pdf` (20 references, marked **P#** below)
- **Literature review**: `FYP/3_Literature_Review/AdaptiShield_Literature_Review.docx` (35 references, marked **L#** below)

The two lists overlap, giving **40 distinct works**. 38 are arXiv papers, downloaded as PDFs into
[`papers/`](papers/). The other 2 are OWASP web pages, saved there as `.html`. Each PDF's
first page was checked against its intended title.

For each paper, the "What the paper says" column comes from the paper's own abstract and
first page (as downloaded in December 2026), cross-checked with the literature review. The
"How AdaptiShield is different" column draws on the proposal, the literature review (Sections 4 to 9) and the
system's layer design (Layers 0 to 5). Numbers belong to each paper's own setup (models, data,
scoring), so they cannot be compared directly with each other or with ours.

**AdaptiShield in one line (for reference):** a security gateway between an agent and its tools.
Before a high-impact tool call runs, it re-runs the agent's decision with the untrusted content
shown, hidden and cleaned, and scores the resulting tool call by its side effect. If the
untrusted content caused a harmful call, the gateway blocks it or removes the injection and lets
the task continue. It uses layered checks (server trust, source tagging, screening, policy +
causal check, permission/network/sandbox, human oversight), runs on 3 to 4B local models (Gemma 3 4B,
Qwen 2.5 3B) on a 4 GB GPU, and shows each decision on a live dashboard with admin approval.

---

## Index: file, proposal number, literature-review number

| # | File in `papers/` | Short name | Proposal | Lit. review |
|---|---|---|---|---|
| 01 | `01_Greshake2023_Indirect_Prompt_Injection.pdf` | Greshake et al. (indirect PI) | P1 | L1 |
| 02 | `02_Liu2024_Formalizing_Benchmarking_PI.pdf` | Liu et al. (formal PI benchmark) | P2 | L3 |
| 03 | `03_Yao2023_ReAct.pdf` | ReAct | – | L4 |
| 04 | `04_Ferrag2025_Prompt_Injections_to_Protocol_Exploits.pdf` | Ferrag et al. (agent threat survey) | – | L5 |
| 05 | `05_Yang2025_MCPSecBench.pdf` | MCPSecBench | – | L6 |
| 06 | `06_He2025_AutoMalTool_MCP_Red_Teaming.pdf` | AutoMalTool | – | L7 |
| 07 | `07_Bhatt2025_ETDI.pdf` | ETDI | – | L8 |
| 08 | `08_Zhan2024_InjecAgent.pdf` | InjecAgent | P7 | L9 |
| 09 | `09_Debenedetti2024_AgentDojo.pdf` | AgentDojo | P8 | L10 |
| 10 | `10_Yi2025_BIPIA.pdf` | BIPIA | – | L11 |
| 11 | `11_Zhang2025_Agent_Security_Bench_ASB.pdf` | Agent Security Bench (ASB) | P9 | L12 |
| 12 | `12_Ruan2024_ToolEmu.pdf` | ToolEmu | P3 | L13 |
| 13 | `13_Andriushchenko2025_AgentHarm.pdf` | AgentHarm | P14 | L14 |
| 14 | `14_Hines2024_Spotlighting.pdf` | Spotlighting | P6 | L15 |
| 15 | `15_Chen2025_StruQ.pdf` | StruQ | P4 | L16 |
| 16 | `16_Chen2025_SecAlign.pdf` | SecAlign | – | L17 |
| 17 | `17_Wallace2024_Instruction_Hierarchy.pdf` | Instruction Hierarchy | P5 | L18 |
| 18 | `18_Piet2023_Jatmo.pdf` | Jatmo | – | L19 |
| 19 | `19_Zou2025_PIShield.pdf` | PIShield | – | L20 |
| 20 | `20_Abdelnabi2025_TaskTracker_Get_My_Drift.pdf` | TaskTracker | – | L21 |
| 21 | `21_Hackett2025_Bypassing_LLM_Guardrails.pdf` | Hackett et al. (guardrail evasion) | – | L22 |
| 22 | `22_Choudhary2025_How_Not_To_Detect_PI.pdf` | Choudhary et al. (DataFlip) | – | L23 |
| 23 | `23_Shi2025_Progent.pdf` | Progent | – | L24 |
| 24 | `24_Jia2024_Task_Shield.pdf` | Task Shield | – | L25 |
| 25 | `25_Debenedetti2025_CaMeL.pdf` | CaMeL | P13 | L26 |
| 26 | `26_Costa2025_Fides_Information_Flow_Control.pdf` | Fides | – | L27 |
| 27 | `27_BeurerKellner2025_Design_Patterns.pdf` | Design patterns | – | L28 |
| 28 | `28_Zhu2025_MELON.pdf` | MELON | – | L29 |
| 29 | `29_Zhang2027_AgentSentry.pdf` | AgentSentry | – | L30 |
| 30 | `30_Nasr2025_Attacker_Moves_Second.pdf` | The Attacker Moves Second | – | L31 |
| 31 | `31_Fu2025_MCP_RiskCue.pdf` | MCP-RiskCue | – | L32 |
| 32 | `32_Hossain2025_Multi_Agent_Defense_Pipeline.pdf` | Hossain et al. (multi-agent pipeline) | P18 | L34 |
| 33 | `33_Wang2025_Polymorphic_Prompt_PPA.pdf` | Polymorphic Prompt Assembling (PPA) | P19 | L35 |
| 34 | `34_Mazeika2024_HarmBench.pdf` | HarmBench | P10 | – |
| 35 | `35_Toyer2023_Tensor_Trust.pdf` | Tensor Trust | P11 | – |
| 36 | `36_Wu2024_Instructional_Segment_Embedding.pdf` | Instructional Segment Embedding (ISE) | P12 | – |
| 37 | `37_Evtimov2025_WASP.pdf` | WASP | P16 | – |
| 38 | `38_Jamshidi2025_Securing_MCP_Tool_Poisoning.pdf` | Jamshidi et al. (MCP descriptor attacks) | P17 | – |
| 39 | `39_OWASP2025_LLM01_Prompt_Injection.html` | OWASP LLM01:2025 | P20 | L2 |
| 40 | `40_OWASP2025_Top10_for_LLM_Applications.html` | OWASP Top 10 for LLM Apps 2025 | P15 | L33 |

---

## A. The attack and the agent setting

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 01 | **Greshake et al., "Not what you've signed up for"** (AISec 2023) | First to describe **indirect prompt injection**: LLM-integrated apps blur data and instructions, so an attacker can plant prompts in content the app will retrieve and control it remotely. Gives a threat taxonomy (data theft, worming, ecosystem contamination) and demonstrates attacks on Bing Chat and GPT-4 apps. Says effective mitigations are lacking. | Greshake defines the threat; AdaptiShield is a defense against it. Layer 1 tags every piece of content as trusted (user) or untrusted (email, file, tool), which is the data/instruction separation Greshake says is missing. The causal check then tests whether the untrusted part caused the action. |
| 02 | **Liu et al., "Formalizing and Benchmarking Prompt Injection Attacks and Defenses"** (USENIX Security 2024) | Gives a formal framework for prompt injection and benchmarks 5 attacks and 10 defenses on 10 LLMs and 7 tasks. Shows that existing defenses are not enough. | Liu et al. study single LLM tasks that produce text (e.g., "print yes"). AdaptiShield targets **tool-using agents**, where the harm is a tool call, and judges that call rather than the output text. The proposal calls this paper "Prompt Injection Attacks and Defenses in LLM-Integrated Applications" (its first arXiv title). |
| 03 | **Yao et al., "ReAct"** (ICLR 2023) | An agent design where the LLM alternates reasoning traces and actions (tool calls). Beats imitation and RL baselines on ALFWorld (+34%) and WebShop (+10%). | ReAct is the agent loop, not a security method. It is why injection matters: a hijacked step becomes a real action. AdaptiShield sits between the "act" step and the tool, so every proposed call passes through the gateway before it runs. InjecAgent also uses a ReAct prompt for its agents. |
| 04 | **Ferrag et al., "From Prompt Injections to Protocol Exploits"** (ICT Express 2025) | A survey with one end-to-end threat model for LLM-agent ecosystems. Catalogs **30+ attack techniques** across input manipulation, model compromise, system/privacy and protocol vulnerabilities, with formal threat definitions, and recommends layered defense, provenance tracking and sandboxing. | A survey that names many threats; AdaptiShield is a working, measured system for one of them (indirect injection via tool output). It implements several of the survey's recommendations together: source tagging (provenance), sandboxed tools (Layer 4) and layered defense. |

## B. Attacks through the tool connection (MCP)

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 05 | **Yang et al., "MCPSecBench"** (2025) | Formalises a secure MCP and lists **17 attack types on 4 attack surfaces** (client, protocol, server, host). Tests 3 major MCP platforms: every surface could be attacked, and existing protections stopped attacks **less than 30%** of the time on average. | A benchmark of the MCP attack surface, not a defense. AdaptiShield covers the server side with **Layer 0** (approved servers only; detects changed tool definitions) and the content side with the causal check. It does not cover protocol-level attacks like DNS rebinding. |
| 06 | **He et al., "AutoMalTool"** (2025) | An automated red-teaming framework that **generates malicious MCP tools** (tool poisoning) which manipulate mainstream agents **while evading current detectors** such as MCP-Scan and A.I.G. | Shows that scanning tool definitions alone is not enough. AdaptiShield does not rely only on scanning tools: Layer 0 pins approved tool definitions, and if a poisoned tool still changes the agent's behaviour, the causal check and the Layer 4 side-effect hold judge the resulting action. |
| 07 | **Bhatt et al., "ETDI"** (2025) | A security extension for MCP: cryptographic tool identity, **immutable versioned tool definitions**, OAuth 2.0 permissions and policy-based access control. Targets **tool squatting and rug-pull** attacks. A design proposal without benchmark results. | ETDI's idea of locked, versioned tool definitions is the **basis of AdaptiShield's Layer 0** (server trust). AdaptiShield adds what ETDI does not cover: injection inside a *trusted* tool's *output* (e.g., an email body), which ETDI's identity checks cannot see. |
| 31 | **Fu et al., "MCP-RiskCue"** (2025) | A synthetic benchmark (9 risk categories, 1,800 logs, 243 MCP servers) testing whether LLMs can spot risk in MCP server **system logs**. RL with **GRPO** makes Llama3.1-8B reach **83% accuracy**, 9 points above the best large remote model; SFT over-flags benign logs. | Uses GRPO to train a detector automatically. AdaptiShield's adaptive component uses the same RL idea only to **suggest configuration changes**, which an admin must approve after the console recalculates the evidence (Layer 5). The detector itself is not retrained. |
| 38 | **Jamshidi et al., "Securing the MCP" / "Semantic Attacks on Tool-Augmented LLMs"** (2025; retitled in arXiv v2) | Formalises 3 **descriptor-level** attacks (tool poisoning, shadowing, rug pull). Proposes a layered defense: descriptor integrity checks, semantic vetting by an auxiliary LLM, runtime guardrails. Unsafe invocations fall from **36% to 15%**, with a 74% block rate. | Jamshidi defends the **tool description** (metadata). AdaptiShield's Layer 0 covers similar ground (integrity of approved tools), but its main focus is the **tool output** (data the agent reads), which descriptor vetting does not inspect. Both are layered and need no retraining; AdaptiShield also tests causality per action and keeps the task going after cleaning. |

## C. Benchmarks

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 08 | **Zhan et al., "InjecAgent"** (Findings of ACL 2024) | **1,054 test cases**, 17 user tools, 62 attacker tools, built on ToolEmu's tool set. Two attack goals: direct harm and data exfiltration. ReAct-prompted GPT-4 was fooled **24%** of the time, nearly doubling with a "hacking prompt"; weaker open models did much worse. | **Used as AdaptiShield's external attack corpus.** InjecAgent measures how often agents are fooled; AdaptiShield is the defense placed in front of them. We also split results by whether the attack names a target (address/URL), which InjecAgent does not report. That split showed our first keyword scorer missed no-target attacks. |
| 09 | **Debenedetti et al., "AgentDojo"** (NeurIPS 2024 D&B) | A dynamic environment with **97 realistic tasks** (email, banking, travel) and **629 security cases**. Measures **utility as well as attack success**. GPT-4o: 57.69% ASR undefended, 41.65% with delimiting; a tool filter cuts ASR to 7.5%. | **Used for benign documents (false-alarm rate) and a held-out attack set.** We adopt its lesson that a defense must report task completion too. AdaptiShield adds per-attack-type reporting and a test set frozen before tuning, on small local models rather than GPT-4o. |
| 10 | **Yi et al., "BIPIA"** (KDD 2025) | The first benchmark for **indirect** prompt injection; all tested LLMs were vulnerable. Finds two causes (models cannot tell context from instructions, and do not avoid executing them) and proposes **boundary awareness** and **explicit reminder** defenses; the white-box version reaches near-zero ASR. | BIPIA's black-box defense marks boundaries and still depends on the model obeying them; its white-box defense needs fine-tuning. AdaptiShield needs neither: it judges the action the model actually proposes, whether or not the model respected the markers. |
| 11 | **Zhang et al., "Agent Security Bench (ASB)"** (ICLR 2025) | A large benchmark: 10 scenarios, 10 agents, **400+ tools**, 27 attack/defense methods, 7 metrics, 13 LLMs. Covers direct and indirect injection, memory poisoning, a **Plan-of-Thought backdoor**, mixed attacks. Highest average ASR **84.30%**; current (mostly prompt-level) defenses have limited effect. | ASB measures the problem; AdaptiShield is a defense built on its main lesson that prompt-level changes do not hold, so it **decides on the tool call** instead. ASB's observation-stage injection is AdaptiShield's target threat; memory poisoning and backdoors are out of scope. We test on InjecAgent and AgentDojo because AgentDojo has clean documents for measuring false alarms. *(Panel-named reference.)* |
| 12 | **Ruan et al., "ToolEmu"** (ICLR 2024) | Uses an **LM to emulate tool execution** for cheap, scalable agent testing, plus an LM safety evaluator. 36 toolkits, 144 cases; 68.8% of found failures are valid in reality; even the safest agent failed **23.9%** of the time. | ToolEmu finds general risky agent behaviour (mostly under-specified user instructions), not attacks, and offers no defense. AdaptiShield is a defense against a specific attacker. InjecAgent, our corpus, is built from ToolEmu's 330 tools. *(Note: the proposal's text cites [3] for AgentDojo, but its list's [3] is ToolEmu; see the last section.)* |
| 13 | **Andriushchenko et al., "AgentHarm"** (ICLR 2025) | **110 explicitly malicious tasks** (440 augmented), 11 harm categories (fraud, cybercrime, harassment). Leading LLMs often comply **without** a jailbreak; simple jailbreak templates work on agents and keep their multi-step abilities. | AgentHarm's attacker is the **user**; AdaptiShield defends an **honest user** against hidden instructions in tool outputs. That is why AdaptiShield can use the user's request as the reference for what is allowed (Layer 4 side-effect hold). We borrow AgentHarm's view that harm lives in multi-step tool actions; our side-effect classes (financial, access, delete, config, physical, execute) match its harm types. *(Panel-named reference.)* |
| 34 | **Mazeika et al., "HarmBench"** (ICML 2024) | A standard framework for **automated red teaming and robust refusal**: compares **18 red-teaming methods** on **33 LLMs and defenses**, and introduces an efficient adversarial-training defense. | HarmBench is about chat models refusing harmful requests (jailbreaks), not about agents taking hidden instructions from data. AdaptiShield's Attack Lab borrows its idea of **one shared evaluation pipeline** for all arms (undefended, Spotlighting, full system), but adds no adversarial training and measures attack success at the tool-call level. |
| 35 | **Toyer et al., "Tensor Trust"** (2023) | A dataset of **126,000+ human-written prompt injection attacks** and 46,000 prompt-based defenses from an online game, plus benchmarks for **prompt extraction** and **prompt hijacking**. Many models are vulnerable, and some attack strategies transfer to deployed apps. | Tensor Trust attacks are **direct** (typed by the player against a system prompt), and its defenses are themselves prompts, which players broke at scale. That supports AdaptiShield's choice not to rely on prompt wording. AdaptiShield targets **indirect** injection in tool outputs and decides on the resulting action. |
| 37 | **Evtimov et al., "WASP"** (NeurIPS 2025) | An end-to-end benchmark for **web (UI/browser) agent** security. Simple human-written injections deceive top models: attacks **partially succeed in up to 86%** of cases, but agents often fail to fully complete the attacker's goal ("security by incompetence"). | WASP covers browser agents; AdaptiShield covers API/tool-calling agents (email, files, banking). WASP's lesson that partial hijacking is common even when full completion is rare is why AdaptiShield checks **each tool call** as it is proposed, not only the final outcome. AdaptiShield is a defense, WASP a benchmark. |

## D. Defenses that mark or restructure untrusted text (prompt level)

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 14 | **Hines et al., "Spotlighting"** (Microsoft, 2024) | A family of prompt-engineering transformations (delimiting, datamarking, encoding) that give the model a continuous signal of each input's **provenance**. On GPT models, ASR fell from **>50% to <2%** with minimal task loss. | Spotlighting only works if the model respects the marking. AdaptiShield **re-implements Spotlighting as a comparator arm** in the same pipeline. On our own 66 attacks with small local models, it did not help: 34.8% hijacked undefended vs 33.3% with Spotlighting (p = 1.00). AdaptiShield checks the proposed action instead of trusting the marking. |
| 33 | **Wang et al., "Polymorphic Prompt Assembling (PPA)"** (DSN 2025 Industry) | Randomly picks separator pairs (refined by genetic search) and system-prompt templates per request, so attackers cannot guess the structure to break out of. ASR on summarisation: **1.83% GPT-3.5, 1.92% GPT-4, 8.17% Llama-3**, about 0.06 ms overhead. | Same family as Spotlighting: still relies on the model treating the wrapped text as data, and was tested on one summarisation task with no tool calls. AdaptiShield decides on the tool call, whether or not the boundary held. PPA is far cheaper; the two are **complementary** (PPA could strengthen Layer 1). *(Panel-named reference.)* |
| 32 | **Hossain et al., "A Multi-Agent LLM Defense Pipeline"** (IEEE WIECON-ECE 2025) | Extra LLM agents guard a chatbot: a **chain** design (guard agent checks the answer) and a **coordinator** design (screens input, returns a fixed safe reply). On 55 attacks / 8 categories (400 instances) on ChatGLM-6B and Llama2-13B, ASR fell from **20–30% to 0%**. | Its agents judge **text** (input and output), the attacks are mostly direct single-turn prompts on the authors' own dataset, and a caught attack ends in a fixed reply. AdaptiShield also uses several model roles, but they judge **whether untrusted content changed the tool call**. It targets indirect injection (an open problem the paper names), keeps the task running after cleaning, measures false alarms on public benchmarks, and runs on 3 to 4B models. *(Panel-named reference.)* |

## E. Defenses that retrain or change the model

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 15 | **Chen et al., "StruQ"** (USENIX Security 2025) | **Structured queries**: prompt and data go in separate channels (special delimiters filtered from data), and the LLM is fine-tuned to follow only the prompt channel. | Needs a training pipeline and must be redone for each model. AdaptiShield works with **off-the-shelf local models** (Gemma 3 4B, Qwen 2.5 3B via Ollama) without changing weights. |
| 16 | **Chen et al., "SecAlign"** (ACM CCS 2025) | **Preference optimisation** on (injected input, secure output, insecure output) triples teaches the model to prefer the secure answer. First method reported to cut various injection ASRs to **<10%**, with utility kept. | Same limit: needs training access. Nasr et al. (#30) later bypassed it with adaptive attacks. AdaptiShield needs no retraining and does not depend on any one model's alignment. |
| 17 | **Wallace et al., "The Instruction Hierarchy"** (OpenAI, 2024) | Defines privilege levels (system > user > third-party data) and uses synthetic data to train models to **ignore lower-privileged instructions**. Robustness rises sharply, even on unseen attacks, with little capability loss. | Only the model provider can apply it. AdaptiShield enforces a hierarchy **outside the model**: Layer 1 tags trust levels, and the gateway checks whether low-trust content caused the action, so it works even when the model does not respect the hierarchy. |
| 18 | **Piet et al., "Jatmo"** (2023) | **Task-specific fine-tuning** of a non-instruction-tuned base model, with data generated by a teacher model. Best attacks succeed in **<0.5%** of cases vs **87%** on GPT-3.5-Turbo. | Each model handles one task and loses general abilities, which an open-ended agent needs. AdaptiShield keeps a general agent and adds a gateway in front of its tools. |
| 36 | **Wu et al., "Instructional Segment Embedding (ISE)"** (ICLR 2025) | A BERT-style **segment embedding** in the model architecture that marks each token as system, user or data, so priority is built in. Robust accuracy rises by up to **15.75%** (Structured Query) and **18.68%** (Instruction Hierarchy); AlpacaEval improves up to 4.1%. | Requires changing the **architecture** and retraining. AdaptiShield sits in front of unchanged models and does at runtime (Layer 1 tags + causal check) what ISE does inside the network. |

## F. Detectors, and attacks on detectors

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 19 | **Zou et al., "PIShield"** (2025) | Detects injection with a **linear classifier on residual-stream activations** of an instruction-tuned LLM. No fine-tuning or generation needed. Low FPR and FNR; in its comparison, PIShield 98.6% detection / 0.5% FPR vs PromptGuard 91.3% / 40.3%. | A yes/no detector on the **input**; it needs white-box access to activations, gives no action limits, and cannot clean content so the task continues. AdaptiShield uses screening (Layer 3) only as a first filter. The decision is causal and based on the **tool call's side effect**. |
| 20 | **Abdelnabi et al., "Get my drift? / TaskTracker"** (IEEE SaTML 2025) | **Activation deltas** (before vs after reading external data) reveal **task drift**; a linear probe detects it with near-perfect ROC AUC out of distribution. Releases a 500K-instance toolkit. | Close in spirit (did the data change the task?), but measured inside the model's activations and scored much lower in PIShield's comparison (68.3% / 27.4% FPR). AdaptiShield asks the same question at the **behaviour level**: does the proposed **tool call** change when the untrusted content is hidden? That works with black-box models. |
| 21 | **Hackett et al., "Bypassing LLM Guardrails"** (LLMSec 2025) | Character injection and adversarial-ML evasion bypass **six guardrails**, including Azure Prompt Shield and Meta Prompt Guard, sometimes with **100% evasion**; white-box word-importance ranking boosts black-box attacks. | Shows that wording-based detectors can be fooled. AdaptiShield's final decision does not depend on how the injection is worded, only on whether it changed the action. Our own TF-IDF baseline dropped from 100% to 92.1% after ~11% synonym swaps, matching this finding. |
| 22 | **Choudhary et al., "How Not to Detect Prompt Injections with an LLM"** (AISec 2025) | Formally shows a structural flaw in **known-answer detection (KAD)**. The adaptive attack **DataFlip** drives detection to **0%** while achieving **91%** malicious success, black-box, with no optimisation. | Warns against using the LLM's own output on a canary task as the detector. AdaptiShield's causal check compares **tool calls across input views** and scores them by side effect, and a separate rule-based Layer 4 hold does not depend on any LLM verdict. |

## G. Limiting what the agent can do (privileges and task alignment)

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 23 | **Shi et al., "Progent"** (2025) | **Privilege control**: symbolic least-privilege rules over tool names and arguments, generated and updated by an LLM; narrowing is automatic, **expansion needs explicit approval** (checked by an SMT solver). ASR **39.9% → 1.0%** on AgentDojo, **70.3% → 3.9%** on ASB. | Cannot stop an attack that uses the task's own permission (e.g., "reply to email" vs "email the attacker" use the same tool). AdaptiShield keeps permission limits as a **back-up** (Layer 4) behind the causal check, which catches injection inside allowed tools. Progent's approval step is the closest prior work to our Layer 5, but AdaptiShield also gives a **live dashboard** of every decision. |
| 24 | **Jia et al., "The Task Shield"** (2024) | **Task alignment**: every instruction and tool call must serve the user's stated goals, verified at test time. On AgentDojo GPT-4o: ASR **2.07%**, utility **69.79%**. | Judges each tool call against the goal, which AdaptiShield also adopts (tool-call scoring after our keyword scorer failed). The difference: AdaptiShield tests **causality** by re-running with the content hidden, rather than asking an LLM whether the call fits the goal, and it cleans content so the task continues. Results here are on GPT-4o; ours are on 3 to 4B models. |

## H. Secure-by-design agents

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 25 | **Debenedetti et al., "CaMeL: Defeating Prompt Injections by Design"** (2025) | A privileged LLM writes the plan **as code from the trusted query only**; a quarantined LLM reads untrusted data but cannot call tools; an interpreter tracks data **capabilities** and enforces policies before each call. **77%** of AgentDojo tasks solved with **provable security** (84% undefended). | Strong guarantees, but the agent must be rebuilt around the interpreter, with policies written per tool. AdaptiShield sits **in front of an existing agent** and brings CaMeL's core idea in as a simple rule: Layer 4 holds state-changing actions the user's request did not ask for, judged from the user request alone. It offers a measured defense, not a proof. *(Panel-named reference.)* |
| 26 | **Costa et al., "Fides: Securing AI Agents with Information-Flow Control"** (Microsoft, 2025) | A formal model of agent planners; characterises what dynamic **taint-tracking** can enforce. Fides tracks **confidentiality and integrity labels**, deterministically enforces policies, and adds hide/reveal primitives. Evaluated on AgentDojo. | Needs a new planner. AdaptiShield's Layer 1 trust tags are a light form of integrity labelling, but enforcement is by causal testing and side-effect rules at the gateway, without rebuilding the planner. |
| 27 | **Beurer-Kellner et al., "Design Patterns for Securing LLM Agents"** (2025) | Six principled patterns with provable resistance: **Action-Selector, Plan-Then-Execute, LLM Map-Reduce, Dual LLM, Code-Then-Execute, Context-Minimization**, with utility/security trade-offs and case studies. | Patterns for building **new** agents. AdaptiShield is a **retrofit** for agents not built this way. Its "clean the injection and continue" step is close to context-minimisation, applied after detection. |

## I. Re-running the decision without the suspicious content (closest to AdaptiShield)

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 28 | **Zhu et al., "MELON"** (ICML 2025) | **Masked re-execution and tool comparison**: re-run the trajectory with the **user prompt masked**; if the agent still produces similar tool calls, they did not come from the user, so it is an attack. Three designs reduce FP/FN. Beats SOTA on AgentDojo (GPT-4o, o3-mini, Llama-3.3-70B); MELON-Aug adds prompt augmentation. | **Direct foundation for AdaptiShield's causal check.** Differences: AdaptiShield uses **four input views** (normal, untrusted-only, and cleaned versions of each) rather than one masked run; it scores each call by **side-effect class**; when it catches an injection it can **clean the content and continue** instead of only blocking; it reports results **by attack type and by whether the attack names a target**; and it runs on **3 to 4B local models** instead of large models. Nasr et al. (#30) broke MELON with adaptive attacks; AdaptiShield does not claim adaptive robustness. |
| 29 | **Zhang et al., "AgentSentry"** (NDSS 2027; arXiv 2602.22724) | **Temporal causal diagnostics**: counterfactual re-executions at each **tool-return boundary**; if the pending action is "mediator-sensitive", it **purifies** the content and resumes. On AgentDojo (4 suites, 3 attack families, 3 black-box LLMs): **ASR 0%** observed, **UA 76.10%**, benign FPR **2.06–5.15%**. | **The other direct foundation.** Same idea of causal re-run plus purify-and-continue. AdaptiShield adds: results on **small local models** on a 4 GB GPU (AgentSentry has none), **independent extra layers** (server trust, permission, network allowlist, sandbox) so one miss is not fatal, a **live monitoring dashboard**, and **admin approval** for any configuration change. |

## J. How to evaluate defenses

| # | Paper | What the paper says | How AdaptiShield is different |
|---|---|---|---|
| 30 | **Nasr, Carlini et al., "The Attacker Moves Second"** (2025) | Static or weak attacks overstate robustness. Adaptive attacks (gradient, RL, random search, human red-teaming) **bypass 12 recent defenses** (e.g., Spotlighting, PromptGuard, SecAlign, StruQ, MELON, Circuit Breakers) with **>90% ASR** for most, though most originally reported near-zero ASR. | Not a defense, but it shapes AdaptiShield's evaluation: final numbers come from a **test set frozen before tuning** (14 Dec 2026), and we state that **adaptive attackers are out of scope**. We make no robustness claim this paper would refute. Our own trained classifier baseline showed the same "perfect score but memorised" problem. |

## K. Industry guidance

| # | Source | What it says | How AdaptiShield is different |
|---|---|---|---|
| 39 | **OWASP, "LLM01:2025 Prompt Injection"** | Defines direct and indirect prompt injection and recommends **7 mitigations**: constrain behaviour, validate output formats, input/output filtering, least privilege, human approval for high-risk actions, segregate external content, adversarial testing. States that fool-proof prevention may not exist. | OWASP lists the measures but does not combine or measure them. AdaptiShield **implements all seven in one gateway** (Layer 2 policy, JSON-schema contracts, Layer 3 screening + Layer 4 allowlist, Layer 4 permissions, Layer 4 hold + Layer 5 approvals, Layer 1 tagging, red-team module + benchmarks) and **adds a causal check** that OWASP does not list. *(Panel-named reference.)* |
| 40 | **OWASP, "Top 10 for LLM Applications 2025"** | Ranks 10 risks, LLM01 Prompt Injection to LLM10 Unbounded Consumption. Guidance only, no measurement. | Used to set the scope: **5 of the 10** apply to a tool-using agent, and each maps to a layer: LLM01 (Layers 1 to 3), LLM02 Sensitive Info Disclosure (Layer 4 network allowlist), LLM03 Supply Chain (Layer 0), LLM05 Improper Output Handling (sandbox), LLM06 Excessive Agency (Layer 4 + Layer 5). The other 5 (poisoning, system-prompt leakage, embeddings, misinformation, unbounded consumption) are out of scope. AdaptiShield also measures its coverage on public benchmarks. *(Panel-named reference.)* |

---

## Summary: the seven references the panel asked about

At the first progress review, the panel asked how AdaptiShield differs from proposal
references **[9], [13], [14], [15], [18], [19], [20]** (literature review Section 7).

| Proposal ref | Work | What it is | What it checks | What AdaptiShield adds |
|---|---|---|---|---|
| [9] | ASB (#11) | Benchmark | Many attacks; shows prompt-level defenses fail | A defense that decides on the tool call, not the prompt |
| [13] | CaMeL (#25) | Secure-by-design agent | Plan built only from the trusted request; provable | Works in front of an existing agent; trusted-request idea used as the Layer 4 hold rule |
| [14] | AgentHarm (#13) | Benchmark | Malicious user requests | Defends an honest user against hidden instructions in tool outputs |
| [15] | OWASP Top 10 (#40) | Guidance | 10 risks, no measurement | Covers 5 of 10 with specific layers, measured on public benchmarks |
| [18] | Hossain et al. (#32) | Defense (chatbot) | Text of input and output | Judges whether untrusted content changed the tool call; continues the task; 3 to 4B models |
| [19] | PPA (#33) | Defense (prompt format) | Nothing: randomises separators | Does not depend on the model obeying markers; tested on tool agents |
| [20] | OWASP LLM01 (#39) | Guidance | 7 mitigations, not combined | Implements all 7 in one gateway plus the causal check |

**What none of the 40 works does all at once:** test whether content the agent read *caused*
the action it is about to take, **and** fit in front of an existing agent without retraining,
**and** clean the content so the task continues, **and** run on 3 to 4B local models, **and**
show every decision live with human approval of configuration changes. MELON and AgentSentry come
closest on the causal check; AdaptiShield's contribution is combining it with independent
layers, small local models, per-attack-type reporting and human oversight.

---

## Citation issues found in the proposal PDF

While matching the proposal's reference list to the papers, these mismatches turned up. They are
worth fixing before the proposal is reused:

1. **In-text numbers do not match the list.** The text cites InjecAgent as **[2]** and AgentDojo
   as **[3]**, but the list has Liu et al. at [2] and ToolEmu at [3]. InjecAgent is [7] and
   AgentDojo is [8].
2. **Spotlighting is cited as [5]**, but [5] in the list is the Instruction Hierarchy. Spotlighting is [6].
3. **Leftover Word citation placeholder:** "...significantly worse [2] **Invalid source specified.**"
   (Motivation section).
4. **Liu et al. [2]** is listed under its old arXiv title; the published version (USENIX Security
   2024) is "Formalizing and Benchmarking Prompt Injection Attacks and Defenses".
5. **Jamshidi et al. [17]** was retitled in arXiv v2: "Semantic Attacks on Tool-Augmented LLMs:
   Securing the Model Context Protocol Against Descriptor-Level Manipulation" (authors now listed as
   Jamshidi, Moradi Dakhel, Nafi, Khomh).
6. Typo in the Introduction: "**s**This attack is called indirect prompt injection".
