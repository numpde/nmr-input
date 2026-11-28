"""Inspection issues retain useful evidence without retaining native failures."""

import unittest

from nmr_diagnostics import DiagnosticError, Sensitivity, render, sensitivity

from nmr_input.inspection import InspectionIssue
from nmr_input.refs import SourceRef


class InspectionIssueTests(unittest.TestCase):
    def test_observation_keeps_its_source_without_inventing_an_exception(self):
        source = SourceRef("upload:sample", "state.json")
        relative = "data/spectrum.jdx"
        issue = InspectionIssue(source, t"Cannot inspect the state: unavailable resource {relative=}.")

        self.assertEqual(source, issue.source)
        self.assertIsNone(issue.diagnostic.error_type)
        self.assertIsNone(issue.diagnostic.cause)
        self.assertIn(relative, render(issue.diagnostic, allowed=frozenset({Sensitivity.INPUT})))
        self.assertNotIn(relative, repr(issue))
        self.assertNotIn(relative, render(issue.diagnostic))

    def test_failure_keeps_its_cause_classification_after_the_read_scope_exits(self):
        source = SourceRef("upload:sample", "spectrum.jdx")
        expected_points = 128
        got_points = 127

        with sensitivity(Sensitivity.INPUT):
            try:
                try:
                    raise ValueError("private-local-path")
                except ValueError as cause:
                    raise DiagnosticError(t"{expected_points=} but {got_points=}") from cause
            except DiagnosticError as error:
                issue = InspectionIssue(source, error)

        rendered = render(issue.diagnostic, allowed=frozenset({Sensitivity.INPUT}))

        self.assertIn("expected_points=128 but got_points=127", rendered)
        self.assertIn("ValueError", rendered)
        self.assertNotIn("private-local-path", rendered)
        self.assertNotIn("private-local-path", repr(issue))

    def test_an_already_captured_issue_keeps_its_occurrence_identity(self):
        source = SourceRef("upload:sample", None)
        original = InspectionIssue(source, "The selected source contains no dense spectrum.")
        retained = InspectionIssue(source, original.diagnostic)

        self.assertEqual(original.diagnostic.occurrence, retained.diagnostic.occurrence)
