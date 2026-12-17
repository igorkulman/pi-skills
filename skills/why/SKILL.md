---
name: why
description: Reconstruct design rationale from Git history, review discussions, and linked issues, separating recorded decisions from inference. Use when explicitly asked why code works this way, why an approach or threshold was chosen, or why a workaround exists.
disable-model-invocation: true
---

# Why

Explain a design decision from the historical record, not from a plausible story about today's code. Remain read-only.

## Investigate

1. Pin the question to the relevant symbol, behavior, threshold, or workaround. Inspect current code only far enough to understand the target and whether local changes differ from committed history. Ask a focused question only if the target cannot be identified safely.
2. Locate its introduction and meaningful later changes using targeted `git log`, `git blame`, `git show`, and pickaxe searches (`git log -S` or `-G`). Follow renames when needed. Blame is a starting point, not proof of intent; inspect the actual commits and surrounding changes.
3. Follow relevant MR/PR descriptions, discussions, linked Jira issues, and decision documents. Use `gitlab-glab` with authenticated `glab` for GitLab, authenticated `gh` for GitHub, and `jira-task-context` for Jira. Reuse context already fetched. Read only the records needed to explain the decision and any later reversal; do not inventory the whole repository history.
4. Check whether later fixes, reverts, or changed constraints superseded the original rationale. Separate why an approach was introduced from whether it still applies today. A historical justification is not proof of current correctness.

Never attribute an intention, rejected alternative, or numeric threshold to an author unless the record supports it. If the record is silent, incomplete, or inaccessible, say so. Report access limitations without substituting unauthenticated web access or treating missing discussion as evidence that no discussion exists.

## Answer

Use the smallest useful subset:

- **Recorded rationale:** what the authors or specification actually said, with commit IDs, file locations, and MR/PR/issue links as available. Quote only the decisive passage.
- **Later changes / current status:** what altered or superseded that decision, and what the current code demonstrably does.
- **Inference / gaps:** clearly labeled interpretation, unanswered questions, and missing evidence. If no rationale was found, lead with that rather than inventing one.

Do not turn an explanation into a refactor, bug fix, approval, or external comment. If the user also explicitly requests changes, hand the established rationale and remaining uncertainty into the normal implementation workflow.

## Provenance

Adapted from pstack's [why skill](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack/skills/why/SKILL.md), with targeted history lookup, GitLab/Jira routing, and explicit evidence limits. See the [upstream MIT license](../../third-party/pstack/LICENSE).
