---
name: xcode
description: Build, test, diagnose, and inspect SwiftUI previews through Pi's native Xcode MCP. Use for Xcode builds, test verification, compiler diagnostics, Apple documentation, and Swift snippets. Includes a helper for validating test execution and result bundles. For interactive device UI behavior, also use device-interaction.
compatibility: Requires macOS, Python 3, and native Xcode MCP configured in Pi. Inspect current tool schemas; this workflow targets Xcode 27 or later.
---

# Native Xcode MCP

Use the configured `xcode` server directly through codemode. No Xcode extension or `xcode_*` wrapper tools are required.

## Discover and select context

1. Discover the relevant tools with `searchTools(..., { namespace: "mcp__xcode" })` and inspect their current schemas. Use native `mcp__xcode__<tool>` names, not historical wrapper names.
2. Resolve the workspace with `XcodeListWorkspaces`. Match its path to the current repository/worktree, not a sole unrelated open project. If no match is open, pass the exact local `.xcworkspace`/`.xcodeproj` path to `XcodeOpenWorkspace`. Prefer a single top-level workspace over projects; ask when several choices remain. Do not search outside the repository boundary or enable/start Xcode services as a substitute.
3. Before changing context or starting build-producing work, inspect `GetBuildLog`. Wait while `buildIsRunning` is true **or** `buildResult` says the build is still running, even if its boolean is false. Poll at a bounded interval, respect cancellation, and stop after 30 minutes or a failed readiness check. Do not mistake an unavailable readiness tool for proof that Xcode is idle.
4. Inspect `XcodeListSchemes` and, for tests, `XcodeListTestPlans`. Select the task's scheme/plan with the native switching tools, then read back the active selection. If the task does not name them, record the current selection. Do not continue with unknown or mismatched context.

Keep builds, tests, previews, snippets, install/run actions, and context switches sequential within a workspace. Do not put them in `Promise.all` or background a build before starting another action. Native MCP plus this skill does not provide a lock: other sessions and Xcode's UI can still race. A locked build database is contention to investigate, not a reason to delete the database or blindly retry.

## Build and diagnose

- Call native `BuildProject` with explicit workspace context. Use `buildForTesting` only when required by the task.
- Check both `result.isError` and the structured `buildResult`/`errors`; transport success is not build success. A cancelled or still-running build is not a completed build.
- Read back the active scheme afterward. A successful build under a different scheme does not verify the requested build. Report drift; do not silently rerun it.
- On failure, inspect `GetBuildLog`, `XcodeListNavigatorIssues`, and the reported `fullLogPath` as available. Parse/search large logs on disk and return a compact diagnostic, not a full dump.
- Compiler errors and failed tests are real results, not reasons to rerun through shell `xcodebuild`. Use `xcodebuild-xcsift` only when MCP is unavailable or cannot perform the required operation. Never run both routes concurrently.
- A successful build proves compilation, not passing tests or correct product behavior.

## Preview and inspect the actual image

Use native `RenderPreview` after SwiftUI visual changes. Select/record the scheme first and check it again afterward. Rendering without inspecting the snapshot does not establish visual correctness.

Pi already handles MCP image blocks. When Xcode returns a path instead, read the file and forward the image to the model. Current responses use `snapshot.path` or `previewSnapshotPath`; structured data can also arrive as JSON in a text block. For example, after inspecting the current schema:

```javascript
const result = await tools.mcp__xcode__RenderPreview({
  workspaceIdentifier: "/absolute/path/App.xcodeproj",
  sourceFilePath: "App/Views/ExampleView.swift"
});
if (result.isError) throw new Error("Preview request failed");
const json = result.content.find(block => block.type === "text" && block.text.trim().startsWith("{"));
const data = result.structuredContent ?? (json ? JSON.parse(json.text) : {});
if (data.errors?.length) throw new Error(JSON.stringify(data.errors));
const attached = result.content.find(block => block.type === "image");
if (attached) {
  image(attached);
} else {
  const path = data.snapshot?.path ?? data.previewSnapshotPath;
  if (!path) throw new Error("No preview snapshot was returned");
  const snapshot = await tools.read({ path });
  if (typeof snapshot === "string") throw new Error("Snapshot was not readable as an image");
  image(snapshot);
}
```

Missing/unreadable snapshots or logical preview errors are failures, even if the MCP request completed. Compare representative snapshots against the supplied design or requested state before claiming visual correctness. Preview images do not prove interaction behavior, live readability, or flicker-free transitions; use `device-interaction` and appropriate external evidence when needed.

## Run and verify tests

Read [the test workflow](references/testing.md) before running tests. It defines the native-call receipt and the bundled helper's contract.

- Discover native test identifiers with `GetTestList`; never guess identifiers or treat a filter that ran nothing as success.
- Capture expected context and the actual before/after selection, plus `Date.now()` immediately before the single test call. Save the complete native `CallToolResult` to a receipt on disk, without truncating it through `read` or model output.
- Run `RunSomeTests` or `RunAllTests` once, then validate the receipt with `scripts/verify_tests.py`. Inspect the helper's exit code and JSON `verified`, `verificationErrors`, and `failures`.
- Only `verified: true` and `verifiedBundlePath` confirm a successful execution. Failed runs can have `diagnosticBundlePath` for attachment export; that does not imply success.
- Failed, skipped, empty, incomplete, stale, wrong-context, cancelled, or unconfirmed requested tests remain unverified. Do not repair an unfinished bundle, fabricate context, relax checks to obtain green, or rerun automatically.

## Other native tools and connection failures

Use native `DocumentationSearch` and `RunCodeSnippet` when appropriate; obey their returned requirements and the workspace sequencing rule. For device interaction, load `device-interaction` rather than treating a preview or unit test as runtime UI evidence.

If tools are missing or disconnected, inspect `/mcp` and reconnect `xcode`. Do not invent connection tools, change system permissions, enable a headless service, or run `sudo` without explicit authorization. Global native configuration can be overridden or disabled by project MCP configuration.
