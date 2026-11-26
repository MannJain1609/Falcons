# Round 4 brief: places the earlier rounds missed

Read these two files first, then this one:

1. `/Users/siddheshkanawade/Siddhesh/Projects/flagsmith/research/round3/BRIEF.md` - the hackathon, who the users are (startups from pre-seed to Series B or C), what a problem statement is, the evidence rules, the tool rules (`gh` read-only, WebSearch, WebFetch, no browser tools, never route around a site that refuses), and the JSON format. All of it applies to you.
2. `/Users/siddheshkanawade/Siddhesh/Projects/flagsmith/research/round3/curated/INDEX.md` - the 61 problem statements already found (IDs A1 to G7) and the ones set aside.

## Your job

Earlier rounds covered a lot but skipped or could not reach some sources. You go through one group of those sources and report two things:

1. **New evidence for a problem statement already in the index.** Especially first-hand accounts, and anything showing the team size or company stage of the person speaking.
2. **Problems that are not in the index at all.** These matter most.

Do not re-mine what is already covered:

- GitHub issues and discussions on the main repos: Flagsmith/flagsmith, Unleash/unleash, flipt-io/flipt, growthbook/growthbook, featbit/featbit, thomaspoignant/go-feature-flag, open-feature/flagd, PostHog/posthog (flags and experiments).
- The MCP-server and agent-tooling repos of LaunchDarkly, Unleash, GrowthBook and PostHog.
- Hacker News through the Algolia API (pain-point searches and every vendor's launch thread).
- dev.to posts on feature flags.

## Output

A JSON array in the round-3 format, with one extra field on every object:

- `"matches_existing"`: the ID from INDEX.md that this is new evidence for (for example `"A5"`), or `"new"`.

For an object that matches an existing ID you may leave `problem`, `who`, `current_workaround`, `competitor_solutions` and `agent_angle` as empty strings; fill `title`, `evidence`, `evidence_strength`, `evidence_note`, `small_team_relevance`, and `flagsmith_status` / `flagsmith_note` if you learned something about Flagsmith. For a `"new"` object fill every field.

Use the ID prefix your prompt gives you. Validate with `python3 -m json.tool <file> > /dev/null`.

## Cost discipline

At most 45 tool calls. Keep `gh` and fetch output small (`--json`, `--jq`, `head`). If a source is thin after two or three calls, leave it and move on. If a site refuses, note it and move on.

## What to send back

Under 300 words: the file path; how many objects are new evidence and how many are new problems; the new problems, one line each with one URL; the most useful new evidence, up to five lines; which sources were empty or refused.
