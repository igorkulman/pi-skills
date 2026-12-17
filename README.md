# Pi Skills

A collection of reusable skills I use in my daily software development workflow with [Pi](https://pi.dev/).

I use coding agents for more than code generation. The goal of these skills is to turn recurring engineering tasks into explicit, repeatable workflows: gather the right context, understand the problem before changing code, implement the change, review it, verify feedback, and interact safely with the surrounding development tools.

These are my actual working skills rather than a demo framework. They have grown out of day-to-day use across production codebases.

## Workflow

A typical task can move through several small, composable workflows:

```text
Jira task / bug report
        ↓
     analyze
        ↓
tdd when suitable /
normal implementation
        ↓
   code-review
        ↓
review feedback / MR comments
        ↓
mr-comment-resolution
        ↓
      verify
        ↓
    git-commit
```

Not every task uses every step. The skills are deliberately composable so the agent can load only the workflow and context relevant to the current job. `pragmatic-testing` supplies shared test-quality checks for both TDD and normal implementation: name the realistic bug a test catches, use an independent expectation, and exercise real production behavior. `resolve-merge-conflicts` is a standalone recovery path for an ongoing rebase or merge rather than a step in the main flow.

A recurring principle is to separate investigation from mutation. For example, `analyze` is read-only and produces an evidence-based implementation plan before changes are made, while review and verification workflows default to read-only until an external action is explicitly requested.

## Included skills

| Skill | Purpose |
|---|---|
| `analyze` | Read-only investigation and implementation planning before changing code. |
| `app-resizability` | Audits or fixes context-sensitive Apple layouts, scene lifecycle, and safe-area behavior within the requested scope. |
| `code-review` | Reviews local changes, branches, or GitLab merge requests, including indirect contract and lifecycle effects, and reports concrete, verified findings. |
| `device-interaction` | Verifies interactive Apple-platform app behavior on a simulator or device through native Xcode MCP tooling. |
| `figma` | Reads designs and translates them into project-native code through project-enabled native Figma MCP, with OAuth and explicit authorization for Figma writes. |
| `git-commit` | Creates structured Git commits from local changes, including staging and commit messages. |
| `git-redate` | Rewrites author and committer timestamps for selected commits. |
| `gitlab-glab` | Interacts with GitLab projects, merge requests, issues, pipelines, jobs, releases, and APIs through `glab`. |
| `jira-task-context` | Builds development context from Jira issues, linked issues, and referenced documentation. |
| `jira-update` | Updates Jira tickets, descriptions, fields, and comments. |
| `mr-comment-resolution` | Analyzes and addresses GitLab merge-request feedback and resolves completed discussions. |
| `pragmatic-testing` | Guides meaningful regression tests, test doubles, selective mutation checks, and evidence-based test pruning across workflows. |
| `reflect` | Proposes durable improvements to existing skills from corrections and evidence in the active conversation. Explicit invocation only. |
| `resolve-merge-conflicts` | Resolves all conflicts in an ongoing rebase or merge and automatically continues it to completion. |
| `swift-concurrency` | Guides Swift concurrency implementation, diagnostics, migration, and testing using the target's actual isolation and compiler settings. |
| `tdd` | Implements an analyzed task through observable behavior, one red-green-refactor slice at a time. |
| `verify` | Re-checks review findings against updated code and verifies whether requested changes were addressed. |
| `why` | Explains design rationale from commits, review discussions, and linked issues, separating recorded intent from inference. Explicit invocation only. |
| `xcode` | Builds, tests, diagnoses, and inspects previews through native Xcode MCP, with a result-bundle verification helper. |
| `xcodebuild-xcsift` | Falls back to shell `xcodebuild` with structured `xcsift` output when Xcode MCP cannot perform the operation. |

Some skills include supporting references or scripts where a reliable workflow needs more than prompt instructions alone.

Use `/skill:reflect` to review the current session for skill improvements. It proposes changes and waits for approval unless scoped edits were already explicitly requested. Use `/skill:why <symbol or question>` to investigate the history behind a design decision. Both are explicit-only commands; the impact-tracing checks run within normal `code-review` rather than through a separate skill.

## Supporting extensions and agents

The GitLab `code-review` workflow uses the bundled model-only `review-findings-selector` extension to choose which findings to post: an arbitrary-count checkbox TUI, an ID-based RPC input path, or an explicit pending-input result without UI. It never posts comments itself. Non-trivial reviews can also use the bundled `subagent` extension and `code-review-pass` agent for an isolated independent pass. These resources are versioned with the skills so the complete review workflow can be installed reproducibly.

The `figma` skill uses Pi 0.99.2+ built-in MCP support, not a Figma extension package. Configure the remote server only in projects that need it, using `oauth.clientName: "Codex"` and `codemode` exposure; the skill loads the server's current design-to-code guidance through MCP resources.

The `xcode` skill uses Pi's built-in MCP support rather than an Xcode extension. It calls native tools for workspace selection, builds, previews, and tests, and bundles a Python helper that validates native test receipts against finalized `.xcresult` bundles. The `device-interaction` and `swift-concurrency` skills use the same native server. Sequencing is an agent workflow, not an enforced workspace lock.

Machine-managed integrations such as Herdr remain outside this repository.

## Design principles

- **Context before code.** Gather requirements and inspect the relevant implementation before proposing changes.
- **Read-only by default.** Investigation, review, and verification should not unexpectedly mutate code or external systems.
- **Evidence over guesses.** Distinguish confirmed behavior from assumptions and keep uncertainty visible.
- **Explicit external actions.** Posting review comments, resolving discussions, approving changes, or updating Jira should happen only when requested.
- **Composable workflows.** Keep individual skills focused so they can be combined rather than building one large agent prompt.
- **Use existing engineering tools.** Git, Jira, GitLab, Xcode, tests, and CI remain the sources of truth; the agent orchestrates them rather than replacing them.

## Installation

Clone the repository, then link its skills and global workflow instructions into Pi:

```bash
git clone git@github.com:igorkulman/pi-skills.git ~/Projects/open-source/pi-skills
mkdir -p ~/.pi/agent/extensions ~/.pi/agent/agents
ln -s ~/Projects/open-source/pi-skills/skills ~/.pi/agent/skills
ln -s ~/Projects/open-source/pi-skills/config/AGENTS.md ~/.pi/agent/AGENTS.md
ln -s ~/Projects/open-source/pi-skills/extensions/review-findings-selector.ts ~/.pi/agent/extensions/review-findings-selector.ts
ln -s ~/Projects/open-source/pi-skills/extensions/subagent ~/.pi/agent/extensions/subagent
ln -s ~/Projects/open-source/pi-skills/agents/code-review-pass.md ~/.pi/agent/agents/code-review-pass.md
```

If any destination already exists, move it aside before creating the symlink.

Run `/reload` in an existing Pi session after changing the links, skills, or global instructions.

### Native Xcode MCP

Configure `xcode` globally in `~/.pi/agent/mcp.json`, merging this entry with any existing servers:

```json
{
  "mcpServers": {
    "xcode": {
      "command": "xcrun",
      "args": ["mcpbridge"],
      "exposure": "codemode",
      "timeout": 1800,
      "description": "Native Xcode builds, tests, diagnostics, SwiftUI previews and Apple documentation. Load the xcode skill for workspace selection and test-result validation."
    }
  }
}
```

Enable Xcode's MCP tools or use an already authorized headless service. This configuration does not enable services or grant system permissions. Inspect `/mcp` inside Pi, or run `pi mcp list` to check the connection. Project MCP configuration can override or disable the global server.

The long timeout accommodates cold builds because Xcode does not send progress notifications; requests can still be cancelled. The skill requires Python 3 and Xcode's `xcresulttool` for test verification. Native tool discovery replaces custom `xcode_*` wrappers. If migrating from the old package, remove it with `pi remove npm:pi-xcode-mcp` after configuring native MCP, then reload Pi.

## Structure

Global Pi workflow and safety instructions live in `config/AGENTS.md`. Reusable Pi tools live in `extensions/`, and specialized subagent prompts live in `agents/`. Each skill keeps its controller in `SKILL.md`; more involved skills may route to additional reference documents or bundled helper scripts instead of putting every detail into the main skill definition.

## Verification

Run the Xcode helper's regression tests without building an app or launching a simulator:

```bash
python3 -m unittest discover -s skills/xcode/tests -v
```

Skills adapted from Xcode's exported agent skills keep the Apple originals as `upstream.md`, with provenance in each skill's `EXPORT.md`. After an Xcode update, compare them with a fresh export:

```bash
scripts/check-xcode-skill-exports.sh
```

It exits non-zero when an Apple skill or reference changed, so the adapted skill needs review.

## Attribution

The `reflect` and `why` skills and the impact-tracing portion of `code-review` are adapted from [pstack](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack/skills) by Lauren Tan. The [upstream MIT license](third-party/pstack/LICENSE) is retained; the adaptations use Pi's paths, existing integrations, and authorization boundaries.

## License

MIT
