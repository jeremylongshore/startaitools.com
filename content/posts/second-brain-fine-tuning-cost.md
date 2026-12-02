+++
title = "Your Second Brain Doesn't Learn: What Fine-Tuning Costs"
slug = 'second-brain-fine-tuning-cost'
aliases = ['/posts/docs-chatbot-fine-tuning-cost/']
date = 2026-12-02T10:00:00-06:00
draft = false
tags = ["ai", "llm", "rag", "search", "open-source"]
categories = ["AI Engineering"]
description = "Search over documents is now a standard AI feature. Learning from expert corrections is not. Our cost model for fine-tuning one, and the test we designed."
toc = true
tldr = "Search over your documents now ships as a feature in the major AI assistants; what they barely do is learn from how your experts correct them. Tuning a model on those corrections is cheap in compute, but in our scenario model it pays for a small firm only if it saves about 18 to 44 expert-hours a month, which we found nobody has measured. The experiment that would measure it is designed, not run."
+++

If your company's AI plan is a second brain that searches your documents, you are building the part the major AI products now ship as a feature. What they barely do yet is learn from how your experts correct them. This is a preview of a longer article we are writing: what our research says a model that does learn would cost, what the evidence does not prove, and the test we designed to find out whether it pays.

The short version: tuning one is cheap in compute, about $600 to $1,850 for our entire designed experiment. Running one is affordable only if it saves enough expert time, and we found nobody who has measured that for a small firm.

We started out arguing against the second brain: that building a searchable store of company knowledge is no longer the AI project worth doing. This is about business AI systems, not personal notes. The research made us concede a point up front. Search does not die. It becomes one part. The one obituary for retrieval that took off on Hacker News ([290 points](https://news.ycombinator.com/item?id=45439997)) hedged that retrieval had been "demoted", not killed, and its top comment still attacked it for overreach. All 13 other Hacker News submissions we found declaring RAG dead stayed at 4 points or fewer. (RAG, retrieval-augmented generation, means the model looks up passages before it answers. Below, "search" means the same thing.)

## Search is now a feature

Search and memory are now product features. ChatGPT [keeps memory](https://help.openai.com/en/articles/8590148-memory-faq) across conversations and, on Business, Enterprise and Edu plans, [pulls in company knowledge](https://openai.com/index/introducing-company-knowledge). Claude [saves memory by topic](https://support.claude.com/en/articles/11817273-using-claude-s-chat-search-and-memory-to-build-on-previous-context) and, on paid plans, [switches a project over to retrieval](https://support.claude.com/en/articles/9517075-what-are-projects) on its own when its knowledge nears the context limit. Enterprise search vendors such as [Glean](https://www.glean.com/) sell AI answers over the systems a company connects. A feature the major assistants ship is not an edge, though you still have to measure it.

Facts belong in search whatever you build. A [2023 Microsoft study](https://arxiv.org/abs/2312.05934) on three 7B models compared adding new knowledge by fine-tuning against retrieval and found "using RAG with the base model as the generator was consistently better than only fine-tuning". On its test of new facts (current events), adding unsupervised fine-tuning on top of retrieval scored below retrieval alone in all three models. A [paper at EMNLP 2024](https://arxiv.org/abs/2405.05904), a major language-processing conference, explains why: models acquire facts mainly in pre-training, and fine-tuning teaches them to use that knowledge more efficiently.

Search still makes mistakes. A [preregistered evaluation](https://arxiv.org/abs/2405.20362) of 2024 versions found commercial legal research tools "each hallucinate between 17% and 33% of the time". That is a reason to measure your search on its own, not to drop it.

## What the products barely do: learn from corrections

MIT NANDA's [July 2025 report](https://mlq.ai/media/quarterly_decks/v0.1_State_of_AI_in_Business_2025_Report.pdf) on enterprise AI put "It doesn't learn from our feedback." at the top of its exhibit on barriers to core-workflow use. 66% of executives said they want systems that learn from feedback. One interviewee: "It's useful the first week, but then it just repeats the same mistakes. Why would I use that?" The authors' conclusion: "The core barrier to scaling is not infrastructure, regulation, or talent. It is learning." It is a preliminary report, built on interviews at 52 organizations and a 153-person survey, and it is from mid-2025. Treat it as a signal, not a measurement.

The raw material for learning already exists in most firms. It is the marked-up draft a senior person hands back: the clause rewritten, the tone fixed, the wrong policy struck. In most workflows that correction is applied once and thrown away.

You do not have to tune a model to use corrections. Tuning here means updating a model's weights on your own examples. One [2024 study](https://arxiv.org/abs/2404.15269) wrote a description of a user's preferences, inferred from their past edits, into the prompt instead. Against no learning, with a GPT-4-simulated user over 200 rounds, its best variant cut cumulative editing cost about 31% on summaries and about 73% on email. A prompt optimizer called [GEPA](https://arxiv.org/abs/2507.19457) reports beating a reinforcement-learning weight-update method by 6% on average while using up to 35 times fewer rollouts. And a [2024 personalization study](https://arxiv.org/abs/2409.09510) found 14.92% improvement from retrieving a user's own history against 1.07% from parameter-efficient tuning. Those are the headwinds, and the experiment below is built to give each of those cheaper methods its best shot.

So tuning is one rung on a ladder: a rule in code, a written instruction, a maintained knowledge page, a retrieved example, an optimized prompt, a tuned retriever, and only then the model's weights. Almost every rung needs the corrections kept.

## What a tuned model costs

These figures come from a scenario model we built: three company sizes and four routes (hosted tuning billed per token, hosted tuning on a dedicated endpoint, an open model on rented GPUs, an open model on hardware the firm owns), every input labeled as published, derived from published figures, or assumed. Prices were read in late November and early December 2026. The model has not been independently reviewed. Below are the small-firm results for the cheapest and the owned routes, and one mid-sized breakdown.

### Tuning is the cheap part

A 27B model can be tuned with QLoRA, a memory-saving tuning method, in about 22GB of GPU memory, and a 32B model in about 26GB, by the [tooling vendor's stated minimums](https://unsloth.ai/docs/get-started/beginner-start-here/unsloth-requirements). A 48GB card [rents for about $1.09 an hour](https://www.runpod.io/pricing). One [preregistered study](https://arxiv.org/abs/2510.13939) tuned a model per author, on a style task rather than business corrections, at a median cost of $81. Our core six-arm experiment, described below, comes to about $600 to $1,850 of compute (200 to 450 H100-hours at $3.00 to $4.12 an hour, our arithmetic), before any expert time.

### The cheapest route for a small firm is hosted tuning

For a small firm sending 10 million tokens a month, the baseline of putting everything through a frontier model's API is about $40 a month.

The cheapest tuned route is hosted tuning: the provider trains your copy and bills it per token. In the base case it costs about $1,818 a month more than the frontier API, and it would have to save about 18 expert-hours a month at $100 an hour to pay for itself. The model's favourable and unfavourable corners put that extra cost anywhere from about $379 to about $10,459 a month, which shows how much rests on assumptions. That money is mostly people: curating corrections, approving releases, engineering upkeep, rebuilding when the base model is retired. Those hours are our assumptions. We found no published figure for them.

Hosted tuning also depends on the provider keeping it open. OpenAI [stops accepting new self-serve fine-tuning jobs](https://developers.openai.com/api/docs/deprecations) on December 15, 2026. Our per-token price comes from Google's tuned-endpoint pricing.

### Owning the hardware

Running a large open model on your own machine is no longer exotic. An [open-source engine](https://github.com/magnitudedev/magnitude) reports a 66GB compressed model decoding 56 tokens a second on a Mac mini M5 Pro with 48GB (one request at a time, 64,000-token context, speculative decoding on). A retailer [lists that machine at $2,599](https://www.abt.com/Apple-Mac-mini-Compact-Desktop-M5-Pro-48GB-Unified-Memory-1TB-SSD-in-Silver-Z1UD0007V/p/248230.html), about $72 a month over three years. The [benchmark page](https://magnitude.dev/benchmarks) publishes speeds, not quality scores, and at its own prefill rate a 64,000-token prompt waits about 75 seconds before the first word (our arithmetic).

The hardware is not the bill. In our model, owning the hardware costs a small firm about $4,436 a month more than the frontier API and needs about 44 expert-hours saved. For a mid-sized firm on that route, engineering upkeep is 61% of the monthly cost, curation 20%, and the hardware 3%.

### Utilization

If you buy or rent a GPU, utilization decides most of the bill. One consultancy that sells this work put it plainly: ["idle owned GPUs are the most expensive tokens in this analysis"](https://ml6.eu/en/blog/why-cheaper-tokens-isnt-a-good-reason-to-own-your-llms). A GPU sandbox service, InstaBox, shows the trade in [its docs](https://instabox.sh/docs/machines/gpu.md) as of December 2026: billing by the second, paused machines charged only for disk, but its H100 "cannot be paused, because its GPU memory cannot be saved". At about $3.68 an hour with CPU and memory, an H100 kept on all month is roughly $2,700; left idle, it stops instead and the model has to reload. Its L4, at about $0.77 an hour, can pause.

On token savings alone, our model puts break-even at about 2 billion tokens a month for hosted tuning and about 4 billion for owning the hardware. In our model a small firm does not get there, even in the favourable corner. For a small firm the case rests on expert time saved, and we found no one who has measured that for tuning.

## None of this is new

The diagnosis is the stated conclusion of the MIT NANDA report. A remedy is in early access: [Microsoft Copilot Tuning](https://learn.microsoft.com/en-us/copilot/microsoft-365/copilot-tuning-overview), available to a limited set of customers. Y Combinator's [Winter 2027 requests](https://www.ycombinator.com/rfs) say "we think many will also own specialized models that encode how their business works".

We checked our own originality before claiming any. Five novelty-check agents were each briefed to prove that one of our five candidate claims was already published. All five came back partly done. So what we can claim is the combination we did not find published: a costed comparison of where a recurring correction should go across most of that ladder, measured once the experiment runs. That is a search result, not a discovery, and we will run the search again before the longer article ships.

## The test we designed

The claim we found nobody showing is that a tuned model pays for an ordinary firm using its own experts' corrections. The experiment has six arms, and every arm after the floor gets the same corrections:

1. No corrections (the floor).
2. Written instructions, including the complete rule set pasted into the same base model the tuned arm uses.
3. An automatically optimized prompt.
4. Retrieved examples of past corrections.
5. A tuned retriever or reranker.
6. A tuned model, with and without retrieval.

A rule in code and a maintained knowledge page are not separate arms.

The prompted and tuned arms use the same base model, so a gain from a bigger model is not credited to tuning. A current frontier model runs as a separate reference line. Fact search is held the same across arms and scored on its own (recall@k and nDCG@10, two standard measures of whether the right passages come back near the top), so a gap is not blamed on the model when the search missed. Experts grade blind to the arm.

The primary measure is minutes of expert correction per output, reported as a curve as the number of corrections grows, so the result says at what volume, if any, tuning overtakes the cheaper rungs. That needs roughly 1,000 usable corrections and 250 held-out test items (never seen while building any arm), an AI reviewer's estimate. The failure rule is written down first: if the tuned model does not beat the best cheaper arm by a margin set in advance at the largest volume tested, the tuning case fails, and we publish that.

For the experiment, compute is not the constraint. Real corrections and expert grading time are. There is a human risk too. In [Anthropic's interviews at 58 enterprise customers](https://www.anthropic.com/research/working-with-ai), one employee described helping train an AI this way: "If I'm open to this, I'm essentially building my own coffin." Consent, credit and job security get settled with the experts before any data is collected. The experiment is designed. It has not run.

## How we got here, mistakes included

This work is AI-assisted. Five source-gathering agents collected the research, one of them working as a skeptic blind to the others; we kept 262 sources in the first round and added more since. The reviews were AI-simulated, not peer review. The key quotes were reopened and rechecked against the sources, some only against saved copies, because fetch tools answer through a summarizing model.

We also drifted once. On December 1, 2026, drafting replies on X to InstaBox's launch, our first drafts applied the cost table for a tuned model to a setup with no tuning and nudged toward frontier APIs. That argued against the very claim this piece makes, that a model a business holds is now within reach. I caught it before anything was posted. The whole process sits in a local git history and log, so the reasoning can be replayed, not just the conclusion.

Disclosure: Intent Solutions sells AI engineering work and a governed knowledge product for searching company documents, so we are not neutral about the search part.

## Use this

- Keep corrections next to the AI drafts they fix, tagged by type (fact, format, judgment, policy). Almost every rung on the ladder needs that log. Starting it is cheap; curating it is where the hours go.
- Keep facts in search, and score the search on its own before blaming the model for wrong answers.
- Before buying a GPU, price hosted tuning against the frontier API and against expert-hours saved, and treat the payoff as unproven. If you rent hardware, check whether it can pause.

## Related posts

- [Novelty Check with AI Search Agents: Disprove It First](/posts/brief-search-agents-to-disprove-novelty/)
- [BM25 Before Vectors: An Eval-Gated Retrieval ADR](/posts/bm25-before-vectors-retrieval-backend-adr/)
