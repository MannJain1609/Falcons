# P1: Design phase practices (product doc, tech doc, review, user flows)

Method: WebSearch/WebFetch only. "Opened" = I fetched and read the page or PDF text. "Unverified" = taken from a search summary only. Support labels: CONTROLLED (experiment), CASE-DATA (industry case study with data), EXPERT (widely adopted expert practice), OPINION (one author).
Date of research: 2026-11-26. Budget about 40 calls; a few sources were not reached (listed at the end).

## 1. Product design / requirements documents

### Amazon Working Backwards (Werner Vogels, 2006)
- URL opened: https://www.allthingsdistributed.com/2006/11/working_backwards.html
- Recommends four artefacts in order: (1) a press release written from the customer's view, (2) an FAQ built from colleagues' and users' questions, (3) a detailed description of the customer experience (mockups, or use cases and code snippets for APIs), (4) a user manual. The post does not use the label "PR/FAQ".
- Support: EXPERT (one company's practice, described by its CTO; no measured comparison).
- Criticism: none found in what I opened. Not traced: any data showing it beats other formats.
- Here: write a half-page "press release" plus FAQ for the grant-access feature. It forces the customer story and the hard questions (who approves, what if the approver is the requester) before design. The "customer experience" step is the same job as the user flows.

### Basecamp Shape Up pitch (Ryan Singer, Basecamp)
- URL opened: https://basecamp.com/shapeup/1.5-chapter-06
- Five ingredients: problem (one concrete story), appetite (time you will spend), solution (key elements, rough sketches), rabbit holes (named risks with notes), no-gos (deliberately excluded). Leave out: detailed wireframes or visual design; a solution without a problem; a problem without a solution; the decision itself.
- Support: EXPERT / OPINION (Basecamp's own method, a book; no controlled evidence).
- Here: appetite = 3 days is a natural fit. No-gos and rabbit holes directly give the scope guard for a hackathon (for example: no UI, no multi-environment, what happens if the scheduled start passes before approval).

### Google design docs: goals and non-goals
- See section 2. Goals and non-goals are defined there; non-goals are "things that could reasonably be goals" but are excluded.

### Marty Cagan / SVPG, Atlassian PRD, GitLab handbook, JTBD
- Could not verify. https://www.svpg.com/product-spec/ opened but had no spec guidance (navigation only). Atlassian PRD page opened but the body was truncated. GitLab handbook redirected to a login; I did not follow it. Jobs-to-be-done: not searched. Nothing is claimed from these.

### What the verified sources agree on
Amazon, Shape Up and Google all start from the problem or customer, state scope limits explicitly (appetite, no-gos, non-goals), and keep implementation detail out of the product document. Google says its design doc "is not a requirements document" (paraphrase), so product and technical docs are meant to be separate. Agreement is among expert practices, not measured results.

## 2. Technical design documents

### Design Docs at Google (Malte Ubl, 2020)
- URL opened: https://www.industrialempathy.com/posts/design-docs-at-google/
- Sections: context and scope; goals and non-goals; the design (overview, system-context diagram, API/data-storage sketches, little code); alternatives considered (called one of the most important sections); cross-cutting concerns (security, privacy, observability). Length: 10-20 pages for large projects; 1-3 page "mini design docs" for incremental work. Review ranges from a mailing-list circulation to formal meetings; authors should seek crucial feedback directly rather than wait on broad review.
- Not worth writing when: the design is unambiguous with few trade-offs; or the doc would just be an implementation manual (write the code instead); or prototyping is the better route.
- Support: EXPERT (widely copied practice from one author describing Google norms; no measured effect).
- Here: a mini design doc (2-4 pages) is right. Spend the words on trade-offs that are genuinely open: approval-state model, scheduler design, how expiry is enforced, how Flagsmith's API is called, audit record storage.

### Architecture Decision Records (Michael Nygard, 2011)
- URL opened: https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
- Five parts: title, context (forces, neutral wording), decision ("We will..."), status (proposed/accepted/superseded), consequences (positive, negative, neutral). One to two pages, one decision each, numbered, kept in the repo; reversed decisions are marked, not deleted. Rationale: small documents get maintained; motivation survives staff turnover.
- Support: EXPERT (one author's experience, widely adopted). Not verified: the adr.github.io page opened but gave only definitions, not guidance on when to write one.
- Here: 5-8 short ADRs in the repo for decisions an AI agent might otherwise re-decide (for example "approver must differ from requester, enforced server-side"). ADRs double as stable context for coding agents. This is my inference, not from the source.

### Rust RFCs
- URLs opened: https://github.com/rust-lang/rfcs/blob/master/0000-template.md and the README of the same repo.
- Template: summary, motivation, guide-level explanation, reference-level explanation, drawbacks, rationale and alternatives, prior art, unresolved questions, future possibilities. An RFC is needed only for "substantial" changes; refactors, measurable-quality improvements and invisible internal changes do not need one.
- Support: EXPERT (large open-source project process).
- Here: borrow "drawbacks" and "unresolved questions"; the guide-level section is the user-facing explanation.

### Oxide RFDs
- URL opened: https://oxide.computer/blog/rfd-1-requests-for-discussion
- States: prediscussion, ideation, discussion, published, committed, abandoned. Discussion happens in a pull request for a few business days (guideline); the author decides which comments to accept. Drawn from the IETF RFC tradition of rough, timely ideas over polished ones.
- Support: EXPERT. Here: keep docs in the repo and review through pull requests; a doc state field is cheap.

### C4 model (Simon Brown) and arc42
- URLs opened: https://c4model.com/introduction ; https://docs.arc42.org/home/
- C4: four levels (system context, container, component, code). The page does not say which are required; code level is optional. arc42: 12 sections (goals, constraints, context, solution strategy, building blocks, runtime view, deployment, crosscutting, decisions, quality requirements, risks and debt, glossary), with "lean", "essential" and "thorough" tags; it does not say which sections may be skipped, but "essential" marks always-document items such as quality goals.
- Support: EXPERT. Here: C4 levels 1 and 2 only (one context diagram, one container diagram). From arc42, take context and scope, runtime view (one sequence per main flow), risks, glossary.
- Not traced: Uber, Squarespace, Sourcegraph RFC processes (not opened).

### Cross-source pattern
Every source includes alternatives or rationale and an explicit scope limit, and says docs should be short enough to be maintained. All support is EXPERT. No source I opened offers controlled evidence that design docs reduce defects; do not claim it.

## 3. Reviewing documents

### Fagan inspections (1976)
- URL: https://www.ida.liu.se/~TDDC90/labs/lab-papers/fagan76.pdf was opened but is a scanned image; I could not read it. Statements below come from a search summary only: UNVERIFIED. Fagan, IBM Systems Journal 15(3), 1976, on design and code inspections; a reported 38% fewer errors per KLOC than walk-throughs; reworking errors costs more the later they are found; a CACM column said lighter individual inspections may do as well as formal meetings.
- Support: CASE-DATA (IBM internal), old, and the cost-of-late-fix claim is widely repeated; I could not trace it to a specific figure here.

### SmartBear / Cisco study
- URL opened: https://smartbear.com/learn/code-review/best-practices-for-peer-code-review/
- Claims: review no more than 200-400 lines per sitting; keep pace under about 500 LOC/hour; sessions under about 60 minutes; use checklists because omissions are hard to see; authors annotate before review (and often find their own errors); lightweight tool review takes under 20% of the time of formal inspection and "finds just as many bugs"; formal inspection averaged nine hours per 200 LOC.
- Support: CASE-DATA, but vendor-published (the vendor sells review tools), and I read only the vendor summary, not the study. The summary says 200-400 LOC in 60-90 minutes finds "roughly 70-90%" of defects; treat that as the vendor's claim. Not opened: the original 2,500-review dataset; I cannot confirm the counts.
- Transfers to design docs: size limits (review a few pages at a time), time-box, checklists, author self-annotation. Rates in lines of code do not transfer numerically.

### Google, "Modern Code Review: A Case Study at Google" (Sadowski et al., ICSE-SEIP 2018)
- URL opened (PDF text extracted): https://sback.it/publications/icse2018seip.pdf
- Method: 12 interviews, a survey of 44 respondents, and logs of 9 million reviewed changes. Findings: review exists mainly for readability, norms, knowledge spreading and gatekeeping, not just bug finding; median 1 reviewer, over 99% of changes have at most 5; median time to full approval under 4 hours; median change 24 lines; small changes are strongly encouraged.
- Support: CASE-DATA (large, one company, descriptive, no defect-rate outcome).
- Transfers: small units and fast turnaround; one competent reviewer is normal. Does not show that more reviewers find more defects.

### Microsoft Research (Bacchelli and Bird, ICSE 2013)
- URL opened (PDF text extracted): https://web.eecs.umich.edu/~weimerw/2018-481/readings/codereview.pdf
- Finding: finding defects is the top stated motivation, but in 570 classified comments (200 threads) only 78 (14%) were about defects; the most frequent category (29%) was code improvements. Understanding the change and its context is the key difficulty; benefits include knowledge transfer and team awareness.
- Support: CASE-DATA (observation, interviews, survey, comment classification at Microsoft).
- Transfers: reviewers need context; give them the problem statement and the decisions, not just the diff. Expect review to improve clarity more than to catch defects.

### Perspective-based reading (Basili et al. 1996) and replications
- URL opened: https://www.cs.umd.edu/users/basili/publications/technical/T136.pdf (Shull, Carver, Basili et al., data analysis of two PBR replications).
- Reviewers read a requirements document from assigned viewpoints (for example user, designer, tester). The replications compared PBR with a checklist. Results were mixed: PBR beat the checklist on one document in the first replication, but the checklist did better on the other; several differences were not statistically significant (p-values such as 0.143 and 0.111). The report notes PBR may suit less experienced inspectors.
- The original 1996 NASA experiment (PBR beats ad hoc reading) is UNVERIFIED: I saw it only in a search summary.
- Support: CONTROLLED (experiments with professionals and students), small samples, mixed replication.
- Transfers: assigning each reviewer agent a distinct viewpoint (security/abuse, tester, product owner, Flagsmith API expert) is reasonable and has some experimental support versus ad hoc reading; do not expect it to beat a good checklist every time. Overlap between reviewers is expected; I found no source saying how many viewpoints are enough.

### Limits of review
- Review finds omissions poorly (SmartBear). Reviews spread knowledge more than they catch bugs (Microsoft). Formal inspection is costly (SmartBear). Reviewing with the same model that wrote the document: I found no evidence either way in what I opened; do not assume independence.

## 4. User flows and acceptance criteria

### BDD and Given-When-Then
- Dan North, "Introducing BDD" (URL opened: https://dannorth.net/blog/introducing-bdd/): a story's behaviour is its acceptance criteria, written as scenarios with givens, an event and outcomes; fragments are reusable; scenarios start with mocks and become end-to-end tests. Fowler's page (https://martinfowler.com/bliki/GivenWhenThen.html, opened via a related path) credits North and Chris Matts and links it to Arrange-Act-Assert.
- Cucumber "better Gherkin" (https://cucumber.io/docs/bdd/better-gherkin/): describe behaviour not implementation; prefer declarative over imperative steps; test: would the wording change if the implementation changed?
- Support: EXPERT. Not traced: any controlled study showing Gherkin improves quality.
- Here: write each flow's acceptance criteria as declarative Given-When-Then; they become the test-first tests.

### Example mapping (Matt Wynne, via Cucumber)
- URL opened: https://cucumber.io/blog/bdd/example-mapping-introduction/
- Cards: story (yellow), rules (blue), examples (green), questions (red). About 25 minutes per story; many red cards = not ready; many blue = story too big; many green under one rule = hidden rules.
- Support: EXPERT. Here: run it as a prompt for the human lead and an agent: one map per flow, red cards become the questions to resolve before coding.

### Specification by Example (Gojko Adzic)
- Only seen in search summaries (UNVERIFIED): seven patterns including deriving scope from goals, specifying collaboratively, illustrating with examples, refining, automating validation, living documentation. Not opened at source.

### Use cases (Alistair Cockburn)
- Only search summaries (UNVERIFIED): main success scenario of about 3-9 steps; extensions as the failure and alternative paths, brainstormed before their handling is written; user-goal level preferred. The page https://alistair.cockburn.us/use-cases/ returned 404; a course copy of a book draft exists (courses.cs.duke.edu readings) but I did not open it.
- Here: the "main success scenario then extensions" shape fits "depth first, then breadth" for each flow.

### Story mapping and the walking skeleton
- Patton (URL opened: https://www.jpattonassociates.com/the-new-backlog/): map has a backbone of activities left to right, details below; the top-priority stories form the smallest end-to-end version (the walking skeleton, a term Patton credits to Cockburn); release slices are horizontal; walk the map as a narrative to find missing steps. Support: EXPERT.
- Cockburn's own page on the walking skeleton returned 404. Definitions from other sites are secondary: UNVERIFIED. GOOS chapter on the walking skeleton (oreilly.com ch10) returned 403, so the Freeman and Pryce wording is NOT verified; search summaries say it connects end-to-end including build and deploy automation and is kept as production code.
- Pragmatic Programmer tracer bullets (Hunt and Thomas interview, opened: https://www.artima.com/articles/tracer-bullets-and-prototypes): tracer bullets are a thin working end-to-end system built early and shown to users, then one use case added at a time; prototypes answer a specific question and are thrown away. Hunt adds that when requirements are fixed and well understood, specifying everything up front can be cheapest. Support: EXPERT.
- Here, "depth first, then breadth": write the one full path (request, preview, approve, scheduled start, expiry, audit record) end to end first, as flow 1, and implement it as the skeleton; then add the other flows as extensions. Caveat from Hunt: this suits uncertain requirements; the feature here is fairly well specified, so keep the breadth step short.

## 5. Approvals: separation of duties

- NIST SP 800-53 Rev 5, control AC-5 (opened PDF text: https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf; doi 10.6028/NIST.SP.800-53r5). Control text: identify and document duties requiring separation, and define access authorizations to support it. Discussion: it reduces the risk of abuse of authorized privileges and of malevolent activity "without collusion"; it includes dividing functions among different individuals or roles. Enforced through account management (AC-2), access control (AC-3) and identity management (IA-2, IA-4, IA-12). Related: AC-6 least privilege, AU-9.
- Support: authoritative standard (government control catalogue), not an experiment.
- Note: AC-5 does not use the terms "four-eyes" or "two-person rule"; I did not trace a source that defines them. Cite AC-5 for requester not equal to approver, and say the product document must identify which duties are separated and how access control enforces it.

## Gaps, not verified
- Cagan/SVPG, Atlassian, GitLab PRD guidance; JTBD; Uber, Squarespace, Sourcegraph RFCs; Specification by Example and Cockburn use-case text at source; Cockburn and GOOS walking-skeleton text; Fagan paper text (scanned); original Cisco dataset; Basili 1996 original.
- No source found measuring AI reviewer agents on design documents. All AI-agent suggestions here are my inference.

## Recommended design-phase process for this project

1. Write a one-page product document: press-release paragraph, FAQ, problem as one concrete story, appetite (3 days), no-gos, rabbit holes. Source: Amazon Working Backwards and Shape Up pitch. Support: EXPERT.
2. In it, cite NIST SP 800-53 AC-5 and state which duties are separated (requester, approver; enforced by the server, not just the client). Support: authoritative standard.
3. Write a mini technical design doc of 2-4 pages: context, goals and non-goals, design, alternatives considered, cross-cutting concerns (security, audit, scheduling), unresolved questions; skip it for sections with no real trade-off. Source: Ubl (Google); Rust RFC template. Support: EXPERT.
4. Record each significant decision as a short ADR in the repo (context, decision, status, consequences). Source: Nygard. Support: EXPERT.
5. Diagram only C4 levels 1-2. Source: Brown (c4model.com). Support: EXPERT.
6. Write the first flow depth first as a use-case-style main success scenario, then its extensions, then the other flows; implement flow 1 as a walking skeleton through the real Flagsmith API and real scheduler. Sources: Patton, Hunt and Thomas (tracer bullets); Cockburn and GOOS only via secondary sources. Support: EXPERT (partly UNVERIFIED at source).
7. For each flow, run an example-mapping pass (rules, examples, open questions) and write acceptance criteria as declarative Given-When-Then. Source: Wynne via Cucumber; North; Cucumber docs. Support: EXPERT.
8. Review each document in small units with a checklist and an author summary of decisions, 200-400 line analogue (a few pages at a time), time-boxed. Source: SmartBear/Cisco (vendor), Sadowski et al. (small units, one competent reviewer is normal). Support: CASE-DATA, vendor-biased for the numbers.
9. Use several AI reviewers, each assigned a distinct perspective (security and abuse, tester, product owner, Flagsmith API) plus a shared checklist, then have the human lead decide which comments to accept. Source: Basili PBR (CONTROLLED, mixed replications) and Oxide's rule that the author decides. Applying it to AI reviewers is my inference.
10. Give reviewers the problem statement and decisions as context, not only the document. Source: Bacchelli and Bird (understanding is the key difficulty). Support: CASE-DATA.
11. Stop review when it yields only style or minor comments; do not hold for broad review. Source: Ubl (do not block on wide review); Bacchelli and Bird (only 14% of comments were defects). Support: EXPERT plus CASE-DATA.
