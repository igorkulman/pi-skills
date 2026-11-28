import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_tests import verify_receipt


class TestVerification(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.path = self.make_bundle("Run.xcresult")
        self.started = time.time() * 1000
        context = {"schemeName": "App", "testPlanName": "Plan"}
        self.receipt = {
            "startedAt": self.started,
            "expected": {**context, "tests": [{"targetName": "AppTests", "testIdentifier": "Suite/test()"}]},
            "before": dict(context), "after": dict(context),
            "result": {"content": [], "structuredContent": {
                "schemeName": "App", "activeTestPlanName": "Plan",
                "counts": {"total": 1, "passed": 1, "failed": 0, "skipped": 0, "notRun": 0},
                "results": [{"targetName": "AppTests", "identifier": "Suite/test()", "state": "Passed", "errorMessages": []}],
                "xcresultBundlePath": str(self.path),
            }},
        }
        self.summary = {"title": "Test - App", "result": "Passed", "totalTestCount": 1,
                        "failedTests": 0, "skippedTests": 0, "startTime": self.started / 1000,
                        "finishTime": time.time()}

    def make_bundle(self, name):
        path = self.root / name
        path.mkdir(parents=True)
        (path / "Info.plist").write_text("fixture")
        return path

    def verify(self, receipt=None, summary=None, reader=None):
        return verify_receipt(receipt if receipt is not None else self.receipt,
                              summary_reader=reader or (lambda _path: summary if summary is not None else self.summary),
                              derived_data=self.root / "DerivedData", wait_seconds=0)

    def assert_unverified(self, result, message):
        self.assertFalse(result["verified"])
        self.assertNotIn("verifiedBundlePath", result)
        self.assertRegex("\n".join(result["verificationErrors"]), message)

    def test_confirms_a_fresh_matching_run_for_both_native_response_shapes(self):
        for text_only in (False, True):
            with self.subTest(text_only=text_only):
                receipt = copy.deepcopy(self.receipt)
                if text_only:
                    data = receipt["result"].pop("structuredContent")
                    receipt["result"]["content"] = [{"type": "text", "text": json.dumps(data)}]
                result = self.verify(receipt)
                self.assertTrue(result["verified"], result)
                self.assertEqual(result["verifiedBundlePath"], str(self.path))

    def test_requires_valid_receipt_and_recorded_context(self):
        for receipt in (None, [], {}, {**self.receipt, "expected": {}}, {**self.receipt, "startedAt": "now"},
                        {**self.receipt, "startedAt": float("nan")}, {**self.receipt, "result": {}}):
            with self.subTest(receipt=receipt):
                result = verify_receipt(receipt, wait_seconds=0)
                self.assertFalse(result["verified"])

    def test_rejects_empty_failed_skipped_partial_and_inconsistent_counts(self):
        for changed in ({"total": 0, "passed": 0}, {"failed": 1}, {"skipped": 1}, {"notRun": 1},
                        {"total": 2}, {"passed": None}, {"passed": True}):
            with self.subTest(changed=changed):
                receipt = copy.deepcopy(self.receipt)
                receipt["result"]["structuredContent"]["counts"].update(changed)
                self.assert_unverified(self.verify(receipt), "counts")

    def test_native_error_or_cancellation_cannot_pass_with_cached_positive_counts(self):
        for cancelled in ("Test run cancelled", "The build action was canceled", "aborted", "No tests were run"):
            receipt = copy.deepcopy(self.receipt)
            receipt["result"]["structuredContent"]["summary"] = cancelled
            self.assert_unverified(self.verify(receipt), "cancelled")
        self.receipt["result"]["content"] = [{"type": "text", "text": "Test run cancelled"}]
        self.assert_unverified(self.verify(), "cancelled")
        self.receipt["result"].update(content=[], isError=True)
        self.assert_unverified(self.verify(), "MCP reported an error")

    def test_expected_failures_are_successful_outcomes_not_unexecuted_tests(self):
        data = self.receipt["result"]["structuredContent"]
        data["counts"].update(passed=0, expectedFailures=1)
        data["results"][0]["state"] = "Expected Failure"
        self.assertTrue(self.verify()["verified"])

    def test_passing_test_names_containing_cancelled_are_not_operation_cancellation(self):
        data = self.receipt["result"]["structuredContent"]
        data["results"][0]["displayName"] = "A cancelled build preserves state; no tests ran previously"
        self.receipt["result"]["content"] = [{"type": "text", "text": json.dumps(data)}]
        self.assertTrue(self.verify()["verified"])

    def test_requires_successful_requested_tests_in_the_right_target(self):
        for changes in ({"identifier": "Other/test()"}, {"targetName": "OtherTests"}, {"state": "Not Run"}):
            receipt = copy.deepcopy(self.receipt)
            receipt["result"]["structuredContent"]["results"][0].update(changes)
            self.assert_unverified(self.verify(receipt), "Requested test")
        self.receipt["expected"]["tests"][0]["testIdentifier"] = "Suite"
        self.assertTrue(self.verify()["verified"])

    def test_context_drift_and_wrong_returned_context_never_verify(self):
        for where in ("before", "after"):
            for key in ("schemeName", "testPlanName"):
                receipt = copy.deepcopy(self.receipt)
                receipt[where][key] = "Other"
                self.assert_unverified(self.verify(receipt), where)
        for key in ("schemeName", "activeTestPlanName"):
            receipt = copy.deepcopy(self.receipt)
            receipt["result"]["structuredContent"][key] = "Other"
            self.assert_unverified(self.verify(receipt), "Native test result")

    def test_legacy_scheme_explicitly_records_no_test_plan(self):
        for key in ("expected", "before", "after"):
            self.receipt[key]["testPlanName"] = None
        self.receipt["result"]["structuredContent"].pop("activeTestPlanName")
        self.assertTrue(self.verify()["verified"])
        self.receipt["expected"].pop("testPlanName")
        self.assert_unverified(self.verify(), "Record expected testPlanName")

    def test_rejects_stale_wrong_scheme_invalid_or_unexecuted_bundle_results(self):
        for changed, message in (
            ({"startTime": self.started / 1000 - 60}, "stale"),
            ({"finishTime": self.started / 1000 - 10}, "timestamps"),
            ({"startTime": time.time() + 60}, "timestamps"),
            ({"title": "Test - Other"}, "different scheme"),
            ({"totalTestCount": 0}, "successful test run"),
            ({"skippedTests": 1}, "successful test run"),
            ({"failedTests": False}, "successful test run"),
            ({"totalTestCount": 2}, "counts disagree"),
        ):
            with self.subTest(changed=changed):
                self.assert_unverified(self.verify(summary={**self.summary, **changed}), message)

    def test_failed_run_exposes_diagnostics_without_claiming_a_pass(self):
        data = self.receipt["result"]["structuredContent"]
        data["counts"].update(passed=0, failed=1)
        data["results"][0].update(state="Failed", errorMessages=["Missing value"])
        result = self.verify(summary={**self.summary, "result": "Failed", "failedTests": 1})
        self.assert_unverified(result, "successful test run")
        self.assertEqual(result["diagnosticBundlePath"], str(self.path))
        self.assertEqual(result["failures"][0]["issues"], ["Missing value"])
        for changed in ({"startTime": self.started / 1000 - 60}, {"title": "Test - Other"}):
            rejected = self.verify(summary={**self.summary, "result": "Failed", **changed})
            self.assertNotIn("diagnosticBundlePath", rejected)

    def test_recovers_only_a_unique_finalized_original_without_repairing_the_export(self):
        exported = self.root / "exports/Run.xcresult"
        exported.mkdir(parents=True)
        self.receipt["result"]["structuredContent"]["xcresultBundlePath"] = str(exported)
        self.assert_unverified(self.verify(), "Info.plist")
        original = self.make_bundle("DerivedData/App-hash/Logs/Test/Run.xcresult")
        self.assertEqual(self.verify()["verifiedBundlePath"], str(original))
        failed = self.verify(summary={**self.summary, "result": "Failed", "failedTests": 1})
        self.assertEqual(failed["diagnosticBundlePath"], str(original))
        self.make_bundle("DerivedData/Other-hash/Logs/Test/Run.xcresult")
        ambiguous = self.verify()
        self.assert_unverified(ambiguous, "multiple originals")
        self.assertNotIn("diagnosticBundlePath", ambiguous)
        self.assertFalse((exported / "Info.plist").exists())

    def test_original_bundle_filename_is_matched_literally(self):
        exported = self.root / "exports/Run[1].xcresult"
        exported.mkdir(parents=True)
        self.receipt["result"]["structuredContent"]["xcresultBundlePath"] = str(exported)
        self.make_bundle("DerivedData/Other/Logs/Test/Run1.xcresult")
        self.assert_unverified(self.verify(), "Info.plist")
        original = self.make_bundle("DerivedData/App/Logs/Test/Run[1].xcresult")
        self.assertEqual(self.verify()["verifiedBundlePath"], str(original))

    def test_retries_reading_a_bundle_that_is_still_being_finalized(self):
        attempts = []
        def reader(path):
            attempts.append(path)
            if len(attempts) == 1:
                raise ValueError("Still writing")
            return self.summary
        result = verify_receipt(self.receipt, summary_reader=reader, wait_seconds=0.01)
        self.assertTrue(result["verified"])

    def test_missing_bundle_or_unreadable_summary_cannot_verify(self):
        self.receipt["result"]["structuredContent"].pop("xcresultBundlePath")
        self.assert_unverified(self.verify(), "bundle path")
        def broken_reader(_path):
            raise ValueError("Cannot read result bundle")
        self.assert_unverified(self.verify(self.receipt | {"result": {"structuredContent": {
            **self.receipt["result"]["structuredContent"], "xcresultBundlePath": str(self.path)}}}, reader=broken_reader), "Cannot read")

    def test_complete_summary_confirms_requested_tests_omitted_from_truncated_results(self):
        data = self.receipt["result"]["structuredContent"]
        data.update(truncated=True, results=[])
        self.assert_unverified(self.verify(), "Truncated test results")
        summary_path = self.root / "summary.txt"
        data["fullSummaryPath"] = str(summary_path)
        summary_path.write_text("-" * 30 + "\nTEST_TARGET: AppTests\nTEST_IDENTIFIER: Suite/test()\nTEST_STATE: Passed\n")
        self.assertTrue(self.verify()["verified"])
        summary_path.write_text(summary_path.read_text().replace("Passed", "Failed") + "TEST_ISSUES:\n  Missing value\n")
        result = self.verify()
        self.assert_unverified(result, "Requested test")
        self.assertEqual(result["failures"][0]["issues"], ["Missing value"])

    def test_cli_invokes_xcresulttool_and_uses_exit_status_as_the_contract(self):
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        xcrun = bin_dir / "xcrun"
        expected_args = ["xcresulttool", "get", "test-results", "summary", "--path", str(self.path)]
        xcrun.write_text(f"#!{sys.executable}\nimport sys\nassert sys.argv[1:] == {expected_args!r}\nprint({json.dumps(self.summary)!r})\n")
        xcrun.chmod(0o700)
        path = self.root / "receipt.json"
        path.write_text(json.dumps(self.receipt))
        helper = Path(__file__).resolve().parents[1] / "scripts/verify_tests.py"
        env = {**os.environ, "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", "")}
        run = subprocess.run([sys.executable, str(helper), str(path), "--wait-seconds", "0"],
                             capture_output=True, text=True, env=env, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
        self.assertTrue(json.loads(run.stdout)["verified"])
        path.write_text("not JSON")
        rejected = subprocess.run([sys.executable, str(helper), str(path)], capture_output=True, text=True, env=env, timeout=10)
        self.assertEqual(rejected.returncode, 1)
        self.assertFalse(json.loads(rejected.stdout)["verified"])


if __name__ == "__main__":
    unittest.main()
