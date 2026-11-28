# Native test execution and receipt validation

The helper is read-only with respect to Xcode artifacts. It inspects an existing run; it does not build, run, or rerun tests. It uses Python's standard library and `xcrun xcresulttool`.

## Execute once and save a receipt

Resolve the workspace, wait for idle, and select/read back the intended scheme and plan as described in `SKILL.md`. Discover exact identifiers through native `GetTestList`. If its response is large, save the full result to a temporary file and extract the selected identifiers there.

This codemode example assumes the current native schemas shown; inspect them before use. Replace workspace, scheme, plan, and test identifiers with the task's actual values. Use a unique receipt path for each run.

```javascript
const args = { workspaceIdentifier: "/absolute/path/App.xcodeproj" };
const expected = {
  schemeName: "App",
  testPlanName: "AppTests",
  tests: [{ targetName: "AppTests", testIdentifier: "SettingsTests" }]
};
const decode = result => {
  if (result.isError) throw new Error("Cannot read Xcode context");
  return result.structuredContent ?? JSON.parse(
    result.content.find(block => block.type === "text").text
  );
};
const context = async () => {
  const schemes = decode(await tools.mcp__xcode__XcodeListSchemes(args));
  const plans = decode(await tools.mcp__xcode__XcodeListTestPlans(args));
  return {
    schemeName: schemes.activeSchemeName,
    testPlanName: plans.usesTestPlans === false ? null : plans.activeTestPlanName
  };
};
const before = await context();
if (["schemeName", "testPlanName"].some(key => before[key] !== expected[key])) {
  throw new Error("Requested context was not selected; no tests were started");
}
const startedAt = Date.now();
const result = await tools.mcp__xcode__RunSomeTests({ ...args, tests: expected.tests });
let after;
try { after = await context(); }
catch (error) { after = { error: String(error) }; }
const path = `/tmp/xcode-tests-${startedAt}.json`;
await tools.write({ path, content: JSON.stringify({ startedAt, expected, before, after, result }) });
text({ receiptPath: path });
```

For the whole active plan, omit `expected.tests` and call `RunAllTests(args)`. For schemes without test plans, set `expected.testPlanName` to `null`; the native plan listing must actually report that no plans are used. If the user did not request a scheme/plan, record the actual active context as `expected` rather than inventing one. Missing or unknown context is not a verified run.

Do not throw away a test result just because its native `isError` is true. Save it for diagnostics. Conversely, `isError: false` is not a pass: native calls can return positive-looking cached counts for an incomplete or cancelled operation. A rejected transport call or cancellation that returned no result is unverified; report it and any known artifact paths without creating a successful receipt.

## Validate on disk

Resolve the script relative to this skill's directory. With the standard global skills link:

```bash
python3 ~/.pi/agent/skills/xcode/scripts/verify_tests.py /tmp/xcode-tests-<timestamp>.json
```

When invoking through `tools.bash`, inspect `exit_code` as well as the JSON output. Exit `0` means verified; exit `1` means unverified or invalid input. CLI usage errors exit `2`. Do not hide the status behind `tail`, `grep`, or an unchecked pipeline.

The helper checks:

- Valid expected context, matching actual before/after context, and matching native result context.
- Explicit nonempty, consistent executed-test counts, with no failures, skips, or unexecuted tests.
- Successful results for every requested target/identifier. A suite identifier matches its child identifiers, not similarly named suites or another target.
- Full text summaries when inline results were truncated, including per-test issue messages.
- A readable, finalized `.xcresult`, its scheme, execution timestamps, nonempty successful result, and agreement with native counts.

The receipt contains actual observations, not trusted attestations: the helper cannot prove that invented or edited input came from Xcode. Capture it directly from native tool responses and do not adjust it to obtain green.

The reported bundle may be an unfinished exported copy without `Info.plist`. The helper waits up to 30 seconds for finalization or a unique finalized original with the identical filename under `~/Library/Developer/Xcode/DerivedData/*/Logs/Test`. It retries only artifact reads while Xcode finalizes them, never test execution. Ambiguous originals fail immediately; stale/wrong-scheme bundles are rejected, not tried until one happens to pass. It never repairs, copies into, or deletes a bundle.

For a known custom DerivedData root, pass `--derived-data /absolute/path`. `--wait-seconds` changes only the artifact-read wait budget, not verification rules. An undiscoverable or unreadable bundle remains unverified.

## Interpret the compact result

- `verified`, `verificationErrors`: execution verification and any failed checks.
- `failures`, `failureCount`: up to 20 unsuccessful tests with up to five issue messages each; inspect `summaryPath` for more detail.
- `diagnosticBundlePath`: a fresh, readable bundle matching the expected scheme, even if the run failed. Use it with `xcresulttool export attachments` after inspecting that command's current usage.
- `verifiedBundlePath`: present only when all checks pass.

A failed, skipped, incomplete, wrong-plan, or context-drifted run can still have a diagnostic bundle. Its presence never overrides `verified: false`. Report the actual failing tests and issues, not only an aggregate failure count. Verification proves the observed execution under these checks, not that the tests cover all product behavior.

## Helper regression tests

```bash
python3 -m unittest discover -s ~/.pi/agent/skills/xcode/tests -v
```

The tests use real temporary artifact layouts and control only the external `xcresulttool` summary reader. A CLI test supplies an isolated `xcrun` executable to verify argument forwarding, JSON output, and exit status without launching Xcode or requiring entitlements.
