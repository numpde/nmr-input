"""Bruker decoding rejects unusable scientific metadata and point counts."""

import unittest
from unittest.mock import patch

import numpy as np
from nmr_diagnostics import Sensitivity, render

from nmr_input.bruker import read_bruker_pdata


class BrukerReaderTests(unittest.TestCase):
    def test_reader_rejections_explain_required_metadata_and_point_count(self):
        cases = (
            ({"AXNUC": "13C", "PPARMOD": 0}, np.ones(2), ("nucleus='13C'", "required_nucleus='1H'")),
            ({"AXNUC": "1H", "PPARMOD": 1}, np.ones(2), ("dimension=2", "required_dimension=1")),
            ({"AXNUC": "1H", "PPARMOD": 0, "SI": 4}, np.ones(2), ("expected_points=4", "got_points=2")),
            ({"AXNUC": "1H", "PPARMOD": 0, "SI": 2}, np.array([1, np.nan]), ("nonfinite_intensity_count=1",)),
        )

        for (procs, points, evidence) in cases:
            with self.subTest(evidence=evidence), patch(
                    "nmr_input.bruker.ng.bruker.read_pdata", return_value=({"procs": procs}, points)):
                with self.assertRaises(ValueError) as caught:
                    read_bruker_pdata("unused", required_nucleus="1H")

            for fact in evidence:
                self.assertIn(fact, render(caught.exception, allowed=frozenset({Sensitivity.INPUT})))
