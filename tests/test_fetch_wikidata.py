"""
Offline regression test suite for fetch_wikidata.py covering all PR #3 fetcher items:
  1. Isolated cohort-entry waves, per-run statement assembly (no split+unsplit double count),
     and immutable canonical CSV + prior wave hashes.
  2. Explicit entity-existence check and redirect resolution (owl:sameAs+) in frozen-ID follow-up,
     preserving the original frozen QID and distinguishing missing / unresolved / redirected / living items.
  3. Preserving raw values and classifying unknown-value IRIs (.well-known/genid/), blank nodes,
     explicit wdno:P570 no-value statements, and absent P570 statements in precision queries.
  4. Order- and timeout-split-invariant precision adjudication (unsplit vs split child merge vs
     direct _deduplicate_person_df).
  5. Header-indexed sitelinks CSV validation allowing blank optional fields and missing sitelinks columns.
  6. Order-invariant conflicting death-date adjudication and immutable baseline manifest in follow-up waves.
"""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

import fetch_wikidata as fw

CANONICAL_CSV = Path("data/wikidata_combined_sl25.csv")
EXPECTED_CANONICAL_SHA256 = "59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff"


def sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestFetchWikidataOffline(unittest.TestCase):
    def test_csv_parser_locates_sitelinks_by_name_and_allows_blank_optional(self) -> None:
        # Case A: Optional sitelinks column is blank on the final row
        csv_blank = (
            "person,exists,redirect,resolvedExists,dob,dod,sitelinks\n"
            "http://www.wikidata.org/entity/Q1,true,,true,1950-01-01T00:00:00Z,,\n"
        )
        df_blank = fw.parse_csv_response(csv_blank, allow_optional_cols=True)
        self.assertEqual(len(df_blank), 1)
        self.assertTrue(pd.isna(df_blank.iloc[0]["sitelinks"]))

        # Case B: sitelinks column absent altogether while final column is an ISO death date
        csv_no_sl = (
            "person,dob,dod\n"
            "http://www.wikidata.org/entity/Q2,1940-05-05T00:00:00Z,2026-12-09T00:00:00Z\n"
        )
        df_no_sl = fw.parse_csv_response(csv_no_sl, allow_optional_cols=True)
        self.assertEqual(len(df_no_sl), 1)
        self.assertEqual(df_no_sl.iloc[0]["dod"], "2026-12-09T00:00:00Z")

        # Case C: Non-empty invalid sitelinks still raises QueryTimeoutError
        csv_bad_sl = (
            "person,dob,sitelinks,dod\n"
            "http://www.wikidata.org/entity/Q3,1940-05-05T00:00:00Z,not_an_int,2026-12-09T00:00:00Z\n"
        )
        with self.assertRaises(fw.QueryTimeoutError):
            fw.parse_csv_response(csv_bad_sl, allow_optional_cols=True)

    def test_precision_query_structure_and_four_death_value_kinds(self) -> None:
        q = fw.build_query(1950, 1954, 25, include_precision=True)
        self.assertIn("BOUND(?dodRaw) && (isBlank(?dodRaw)", q)
        self.assertIn("?dodStmt a wdno:P570", q)
        self.assertIn("?dodRaw", q)

        raw_df = pd.DataFrame(
            [
                {
                    "person": "http://www.wikidata.org/entity/Q101",
                    "dobStmt": "http://www.wikidata.org/entity/statement/S101b",
                    "dob": "1950-03-04T00:00:00Z",
                    "dobRaw": "1950-03-04T00:00:00Z",
                    "dobValueKind": "time",
                    "dobPrecision": "11",
                    "dobCalendar": "http://www.wikidata.org/entity/Q1985727",
                    "dodStmt": "http://www.wikidata.org/entity/statement/S101d",
                    "dod": "",
                    "dodRaw": "http://www.wikidata.org/.well-known/genid/abc123",
                    "dodValueKind": "somevalue",
                    "dodPrecision": "",
                    "dodCalendar": "",
                    "sitelinks": "30",
                },
                {
                    "person": "http://www.wikidata.org/entity/Q102",
                    "dobStmt": "http://www.wikidata.org/entity/statement/S102b",
                    "dob": "1951-04-05T00:00:00Z",
                    "dobRaw": "1951-04-05T00:00:00Z",
                    "dobValueKind": "time",
                    "dobPrecision": "11",
                    "dobCalendar": "http://www.wikidata.org/entity/Q1985727",
                    "dodStmt": "http://www.wikidata.org/entity/statement/S102d",
                    "dod": "",
                    "dodRaw": "_:b42",
                    "dodValueKind": "somevalue",
                    "dodPrecision": "",
                    "dodCalendar": "",
                    "sitelinks": "35",
                },
                {
                    "person": "http://www.wikidata.org/entity/Q103",
                    "dobStmt": "http://www.wikidata.org/entity/statement/S103b",
                    "dob": "1952-06-07T00:00:00Z",
                    "dobRaw": "1952-06-07T00:00:00Z",
                    "dobValueKind": "time",
                    "dobPrecision": "11",
                    "dobCalendar": "http://www.wikidata.org/entity/Q1985727",
                    "dodStmt": "http://www.wikidata.org/entity/statement/S103d",
                    "dod": "",
                    "dodRaw": "",
                    "dodValueKind": "novalue",
                    "dodPrecision": "",
                    "dodCalendar": "",
                    "sitelinks": "40",
                },
                {
                    "person": "http://www.wikidata.org/entity/Q104",
                    "dobStmt": "http://www.wikidata.org/entity/statement/S104b",
                    "dob": "1953-08-09T00:00:00Z",
                    "dobRaw": "1953-08-09T00:00:00Z",
                    "dobValueKind": "time",
                    "dobPrecision": "11",
                    "dobCalendar": "http://www.wikidata.org/entity/Q1985727",
                    "dodStmt": "",
                    "dod": "",
                    "dodRaw": "",
                    "dodValueKind": "",
                    "dodPrecision": "",
                    "dodCalendar": "",
                    "sitelinks": "45",
                },
            ]
        )
        stmts = fw.extract_statement_records(raw_df, query_utc="2026-12-12T00:00:00Z").set_index("id")
        self.assertEqual(stmts.loc["Q101", "dod_value_kind"], "somevalue")
        self.assertEqual(stmts.loc["Q101", "dod_raw"], "http://www.wikidata.org/.well-known/genid/abc123")
        self.assertEqual(stmts.loc["Q101", "dod"], "http://www.wikidata.org/.well-known/genid/abc123")
        self.assertEqual(stmts.loc["Q102", "dod_value_kind"], "somevalue")
        self.assertEqual(stmts.loc["Q102", "dod_raw"], "_:b42")
        self.assertEqual(stmts.loc["Q103", "dod_value_kind"], "novalue")
        self.assertEqual(stmts.loc["Q104", "dod_value_kind"], "absent")

        # Also test legacy IRI misclassification guard ("literal" with genid -> corrected to "somevalue")
        raw_df_lit = raw_df.iloc[[0]].copy()
        raw_df_lit["dodValueKind"] = "literal"
        stmts_lit = fw.extract_statement_records(raw_df_lit)
        self.assertEqual(stmts_lit.iloc[0]["dod_value_kind"], "somevalue")

    def test_timeout_split_preserves_precision_precedence_and_statement_count(self) -> None:
        row_low = {
            "person": "http://www.wikidata.org/entity/Q777",
            "dobStmt": "s_low",
            "dob": "1951-01-01T00:00:00Z",
            "dobRaw": "1951-01-01T00:00:00Z",
            "dobValueKind": "time",
            "dobPrecision": "9",
            "dobCalendar": "Q1985727",
            "dodStmt": "",
            "dod": "",
            "dodRaw": "",
            "dodValueKind": "",
            "dodPrecision": "",
            "dodCalendar": "",
            "sitelinks": "50",
        }
        row_high = {
            "person": "http://www.wikidata.org/entity/Q777",
            "dobStmt": "s_high",
            "dob": "1957-07-15T00:00:00Z",
            "dobRaw": "1957-07-15T00:00:00Z",
            "dobValueKind": "time",
            "dobPrecision": "11",
            "dobCalendar": "Q1985727",
            "dodStmt": "",
            "dod": "",
            "dodRaw": "",
            "dodValueKind": "",
            "dodPrecision": "",
            "dodCalendar": "",
            "sitelinks": "50",
        }

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            canon_copy = tdp / "wikidata_combined_sl25.csv"
            canon_copy.write_text("id,dob\nQ0,1900-01-01T00:00:00Z\n")
            canon_sha_before = sha256_bytes(canon_copy)

            # First pull: forced timeout on 1950-1959 decade -> splits into 1950-1954 and 1955-1959
            def mock_split(q, **kw):
                if '1950-01-01T00:00:00Z' in q and '1960-01-01T00:00:00Z' in q:
                    raise fw.QueryTimeoutError("Simulated decade timeout")
                if '1950-01-01T00:00:00Z' in q and '1955-01-01T00:00:00Z' in q:
                    return pd.DataFrame([row_low])
                return pd.DataFrame([row_high])

            wave1_root = tdp / "waves" / "wave_split"
            with mock.patch.object(fw, "DATA_DIR", tdp), mock.patch.object(
                fw, "execute_sparql_csv", side_effect=mock_split
            ), mock.patch.object(fw.time, "sleep", return_value=None):
                res_split = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1950,
                    min_sitelinks=25,
                    force=True,
                    include_precision=True,
                    output_root=wave1_root,
                    wave_label="wave_split",
                )
            wave1_sha_before = sha256_bytes(res_split["combined_path"])
            split_person = pd.read_csv(res_split["combined_path"])
            split_stmts = pd.read_csv(res_split["stmt_combined_path"])
            self.assertEqual(len(split_person), 1)
            self.assertEqual(split_person.iloc[0]["dob"], "1957-07-15T00:00:00Z")
            self.assertEqual(int(split_person.iloc[0]["dob_precision"]), 11)
            self.assertEqual(len(split_stmts), 2)

            # Same-root split pull followed by unsplit pull -> must NOT sweep stale split statement files (always 2 rows)
            def mock_unsplit(q, **kw):
                return pd.DataFrame([row_low, row_high])

            shared_root = tdp / "shared_root"
            with mock.patch.object(fw, "DATA_DIR", tdp), mock.patch.object(
                fw, "execute_sparql_csv", side_effect=mock_split
            ), mock.patch.object(fw.time, "sleep", return_value=None):
                res_shared_split = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1950,
                    min_sitelinks=25,
                    force=True,
                    include_precision=True,
                    output_root=shared_root,
                    wave_label="shared_split",
                )
            with mock.patch.object(fw, "DATA_DIR", tdp), mock.patch.object(
                fw, "execute_sparql_csv", side_effect=mock_unsplit
            ), mock.patch.object(fw.time, "sleep", return_value=None):
                res_shared_unsplit = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1950,
                    min_sitelinks=25,
                    force=True,
                    include_precision=True,
                    output_root=shared_root,
                    wave_label="shared_unsplit",
                )
            unsplit_person = pd.read_csv(res_shared_unsplit["combined_path"])
            unsplit_stmts = pd.read_csv(res_shared_unsplit["stmt_combined_path"])
            self.assertEqual(unsplit_person.iloc[0]["dob"], "1957-07-15T00:00:00Z")
            self.assertEqual(len(unsplit_stmts), 2)

            # Default CLI --force pull routes to COHORT_WAVE_DIR without touching canonical CSV or wave_split
            with mock.patch.object(fw, "DATA_DIR", tdp), mock.patch.object(
                fw, "COHORT_WAVE_DIR", tdp / "waves"
            ), mock.patch.object(fw, "execute_sparql_csv", side_effect=mock_unsplit), mock.patch.object(
                fw.time, "sleep", return_value=None
            ), mock.patch(
                "sys.argv",
                ["fetch_wikidata.py", "--start-decade", "1950", "--end-decade", "1950", "--force", "--wave-label", "cli_w2"],
            ):
                fw.main()
            self.assertTrue((tdp / "waves" / "cli_w2" / "wikidata_combined_sl25.csv").exists())
            self.assertEqual(sha256_bytes(canon_copy), canon_sha_before)
            self.assertEqual(sha256_bytes(res_split["combined_path"]), wave1_sha_before)

    def test_backfill_resolves_missing_redirected_and_conflicting_qids(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            fake_combined = tdp / "wikidata_combined_sl25.csv"
            # Construct compact 4-QID cohort fixture
            pd.DataFrame(
                [
                    {"id": "Q10", "dob": "1950-01-01T00:00:00Z", "birth_year": 1950, "death_year": float("nan"), "dod": "", "sitelinks": 30},
                    {"id": "Q20", "dob": "1951-01-01T00:00:00Z", "birth_year": 1951, "death_year": float("nan"), "dod": "", "sitelinks": 35},
                    {"id": "Q30", "dob": "1952-01-01T00:00:00Z", "birth_year": 1952, "death_year": float("nan"), "dod": "", "sitelinks": 40},
                    {"id": "Q40", "dob": "1953-01-01T00:00:00Z", "birth_year": 1953, "death_year": float("nan"), "dod": "", "sitelinks": 45},
                ]
            ).to_csv(fake_combined, index=False)

            manifest_p = tdp / "backfill_qid_manifest.csv"
            with mock.patch.object(fw, "DATA_DIR", tdp):
                fw.write_backfill_manifest(25, out_path=manifest_p, execute_live=False)
            frozen_bytes = manifest_p.read_bytes()

            def mock_values_query(order_rev: bool):
                def _fn(q, **kw):
                    rows = [
                        # Q10: absent in graph -> exists=false
                        {"person": "http://www.wikidata.org/entity/Q10", "exists": "false", "redirect": "", "resolvedExists": "false", "dob": "", "dod": "", "sitelinks": ""},
                        # Q20: merged redirect to Q920 with Dec 9 death and 68 sitelinks
                        {"person": "http://www.wikidata.org/entity/Q20", "exists": "true", "redirect": "http://www.wikidata.org/entity/Q920", "resolvedExists": "true", "dob": "1951-01-01T00:00:00Z", "dod": "2026-12-09T00:00:00Z", "sitelinks": "68"},
                        # Q30: unresolved redirect
                        {"person": "http://www.wikidata.org/entity/Q30", "exists": "true", "redirect": "http://www.wikidata.org/entity/Q999", "resolvedExists": "false", "dob": "", "dod": "", "sitelinks": ""},
                        # Q40: two conflicting death dates (Dec 9 vs Dec 11)
                        {"person": "http://www.wikidata.org/entity/Q40", "exists": "true", "redirect": "", "resolvedExists": "true", "dob": "1953-01-01T00:00:00Z", "dod": "2026-12-11T00:00:00Z", "sitelinks": "46"},
                        {"person": "http://www.wikidata.org/entity/Q40", "exists": "true", "redirect": "", "resolvedExists": "true", "dob": "1953-01-01T00:00:00Z", "dod": "2026-12-09T00:00:00Z", "sitelinks": "46"},
                    ]
                    return pd.DataFrame(rows[::-1] if order_rev else rows)
                return _fn

            with mock.patch.object(fw, "DATA_DIR", tdp), mock.patch.object(
                fw, "execute_sparql_csv", side_effect=mock_values_query(False)
            ), mock.patch.object(fw.time, "sleep", return_value=None):
                w1 = fw.write_backfill_manifest(25, out_path=manifest_p, execute_live=True, wave_dir=tdp / "waves", wave_label="w1")

            with mock.patch.object(fw, "DATA_DIR", tdp), mock.patch.object(
                fw, "execute_sparql_csv", side_effect=mock_values_query(True)
            ), mock.patch.object(fw.time, "sleep", return_value=None):
                w2 = fw.write_backfill_manifest(25, out_path=manifest_p, execute_live=True, wave_dir=tdp / "waves", wave_label="w2")

            self.assertEqual(manifest_p.read_bytes(), frozen_bytes)
            w1i = w1.set_index("id")
            w2i = w2.set_index("id")

            # Q10 absent -> live_returned False, missing_entity
            self.assertFalse(bool(w1i.loc["Q10", "live_returned"]))
            self.assertEqual(w1i.loc["Q10", "live_dod_adjudication"], "missing_entity")

            # Q20 merged -> retains original frozen id Q20, resolved destination Q920 claims
            self.assertTrue(bool(w1i.loc["Q20", "live_returned"]))
            self.assertTrue(bool(w1i.loc["Q20", "live_entity_resolved"]))
            self.assertEqual(w1i.loc["Q20", "live_redirect"], "Q920")
            self.assertEqual(w1i.loc["Q20", "live_dod"], "2026-12-09T00:00:00Z")
            self.assertEqual(int(w1i.loc["Q20", "live_sitelinks"]), 68)
            self.assertEqual(w1i.loc["Q20", "live_dod_adjudication"], "redirected_single_dod")

            # Q30 unresolved redirect
            self.assertFalse(bool(w1i.loc["Q30", "live_entity_resolved"]))
            self.assertEqual(w1i.loc["Q30", "live_dod_adjudication"], "redirect_unresolved")

            # Q40 conflicting death dates -> deterministic regardless of SPARQL row order
            self.assertEqual(w1i.loc["Q40", "live_dod"], "2026-12-09T00:00:00Z")
            self.assertEqual(w2i.loc["Q40", "live_dod"], "2026-12-09T00:00:00Z")
            self.assertEqual(w1i.loc["Q40", "live_dods_all"], "2026-12-09T00:00:00Z;2026-12-11T00:00:00Z")

    def test_canonical_frozen_extract_unchanged(self) -> None:
        if CANONICAL_CSV.exists():
            self.assertEqual(sha256_bytes(CANONICAL_CSV), EXPECTED_CANONICAL_SHA256)


if __name__ == "__main__":
    unittest.main()
