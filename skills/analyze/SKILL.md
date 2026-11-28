---
name: analyze
description: Perform read-only investigation and implementation planning for Jira issues and user-described bugs, features, or requested changes. Use when the user invokes /analyze or asks to understand and plan work before implementation. Do not use for reviewing an existing diff, branch, or merge request.
compatibility: Requires repository read access. Jira-backed tasks also require jira-task-context authentication.
---

# Analyze

Gather enough evidence to explain the current behavior and propose a safe implementation. Stay read-only while using this skill.

## Rules

- Do not edit files, change dependencies, mutate Git state, run formatters, or update external systems.
- Inspect only what is needed to identify the relevant code path, likely change locations, risks, and verification.
- Preserve uncertainty: distinguish confirmed behavior from assumptions and ask targeted questions when an unknown blocks a safe plan.
- If the user explicitly requested implementation, complete the concise analysis first and then continue with implementation. Otherwise stop and ask for approval.
- For investigation-only requests, provide conclusions and state that no changes were made.

## Route by task source

- **Jira URL/key:** load `jira-task-context`, gather the issue and directly relevant linked context, then inspect the repository against those requirements.
- **Local changes or branch:** inspect repository status, the exact diff/base, surrounding code, and related tests.
- **Plain task or bug report:** search for the named behavior, screen, symbol, error, API, model, or feature flag, then inspect nearby implementations and tests.
- **Repository question:** inspect only the files and history needed to answer it.

Do not duplicate detailed Jira traversal in this skill; delegate it to `jira-task-context`.

## Inspection goals

Identify:

- current behavior and the relevant code path
- likely root cause, missing behavior, or requirement gap
- files and modules likely to change
- existing patterns or similar implementations to follow
- tests, previews, fixtures, and verification commands
- whether the change is a good TDD candidate, the observable seam to test, and the first behavior to drive test-first
- meaningful edge cases, compatibility concerns, and unresolved questions
- whether the implementation route is established or depends on an unproven platform capability, timing behavior, or external environment

Use history only when it helps explain an invariant or likely regression. Stop once the implementation path is clear enough to act safely.

## Gate unproven implementation routes

When success depends on an unproven platform technique, OS-owned presentation, device behavior, or timing assumption, plan a feasibility experiment before production implementation. Do not execute it during read-only analysis. Ordinary changes through established mechanisms do not need this ceremony.

Identify:

- **Hypothesis:** the specific capability or assumption that must hold for the requested behavior to be possible.
- **Smallest experiment:** the minimum reversible change, build, launch, or interaction needed to test it. Keep the probe usable, but defer production integration, broad refactoring, visual polish, and expanded test matrices until the route is viable. Include only supported appearances, devices, and states relevant to the requirement; do not add scope because the prototype makes it convenient.
- **Decisive evidence:** what would establish or reject the hypothesis, on which device/OS/environment, and who can obtain it. For capture-sensitive behavior, a captured image may not establish what a person sees live; external observation may be necessary.
- **Decision and stop condition:** what result permits implementation, what rejects the route, and what remains blocked if the required evidence is unavailable. More unit tests or a polished prototype do not substitute for the missing evidence.

For multiple variants, name the changed variable, baseline/control, shared mechanisms, and selection/rejection evidence for each. Change one causal variable at a time when practical; otherwise name the confounds. Variants that share the mechanism under question are not independent evidence merely because their UI or entry point differs. Prefer a small discriminating experiment over building every variant to production quality.

Separate the feasibility probe from later hardening. A small test or harness is appropriate when it supplies decisive evidence or makes the probe safe; the gate is not an instruction to skip tests. Once viability is established, plan meaningful regression tests and integration verification for the chosen route. If the probe fails, report the result and the next narrow experiment or human decision rather than silently changing the acceptance criteria.

## Assess TDD suitability

Classify the proposed change instead of merely checking whether some code can be tested. Testability does not establish platform viability: if a feasibility gate is still open, make the testing recommendation provisional and identify the evidence needed before production test-first work.

- **Yes:** an automated test can express the requested observable behavior through an existing or clearly appropriate stable seam.
- **Partial:** only part of the change has a meaningful automated seam, such as testable state logic combined with visual UI work.
- **No:** the change is primarily visual, generated, configuration-only, or depends on an unavailable environment with no useful local substitute.

Name the highest practical seam that proves behavior without coupling the test to implementation details. Identify the first narrow behavior that could be driven red-to-green, an existing or proposed test target, and the focused execution route or command that would run it. If no suitable seam exists, explain the constraint and give the strongest practical verification instead. Do not invent a test target or execution route; mark unknowns explicitly.

For **Yes**, recommend continuing with `/skill:tdd` when that skill is available in the session. Otherwise describe the test-first approach without recommending an unavailable command or installing a skill unasked. For **Partial**, identify exactly which behavior should use TDD and how the remainder should be verified. For **No**, recommend normal implementation with the listed verification. An open feasibility gate comes before the production implementation mode, regardless of this classification.

## Plan vertical slices

For work containing multiple independently deliverable behaviors, replace a layer-by-layer implementation plan with ordered vertical slices:

- each slice delivers a narrow, complete, observable behavior rather than only changing one technical layer
- each slice names its observable result, genuine blockers, and independent verification
- blocker-free slices come first; do not invent dependencies merely because one implementation order feels familiar
- include prerequisite refactoring only when it is required to make a behavioral slice safe, and state which behavior it enables
- size each slice so it can be implemented and verified within one focused session

Avoid horizontal plans such as “change model, then manager, then UI, then tests.” For a small ticket with only one behavior, keep the concise numbered implementation steps instead of adding slicing ceremony.

## Output

Use the smallest useful subset of this structure. Include `## Feasibility gate` only when the route is unproven; put the minimal experiment first and make subsequent implementation conditional on its result. Use `## Proposed implementation` for a small single-behavior task or replace it with `## Implementation slices` for larger work; do not emit both.

```markdown
## Task understanding
- Source and goal:
- Expected behavior or acceptance criteria:

## Findings
- Current behavior / likely gap:
- Existing patterns to follow:

## Relevant files
- `path`: why it matters

## Feasibility gate
- Hypothesis and current evidence:
- Smallest experiment and scope:
- Changed variable / control / shared mechanisms, when comparing variants:
- Decisive evidence and environment:
- Selection, rejection, or blocked decision:

## Proposed implementation
1. ...
2. ...

## Implementation slices
1. Slice title
   - Observable result:
   - Blocked by: None / slice reference
   - Verification:

## Testing approach
- TDD suitability: Yes / Partial / No
- Recommended implementation mode: `/skill:tdd` / mixed / normal
- Rationale:
- Recommended test seam:
- First observable behavior:
- Focused test target and execution route:
- Additional verification:

## Risks / questions
- ...
```

When implementation was not explicitly requested, finish with:

```text
Proceed with implementation?
```
