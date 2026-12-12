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

    def test_custom_output_root_isolates_wave_labels_protects_canonical_and_distinguishes_resume(self) -> None:
        def make_rows(n_people: int) -> pd.DataFrame:
            return pd.DataFrame(
                [
                    {
                        "person": f"http://www.wikidata.org/entity/Q{500 + i}",
                        "dob": f"195{i % 9}-05-0{min(i + 1, 9)}T00:00:00Z",
                        "dod": "",
                        "sitelinks": str(30 + i),
                    }
                    for i in range(n_people)
                ]
            )

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            fake_data = tdp / "data"
            fake_data.mkdir()
            canon_csv = fake_data / "wikidata_combined_sl25.csv"
            canon_csv.write_text("id,dob\nQ_CANON,1920-01-01T00:00:00Z\n")
            canon_sha = sha256_bytes(canon_csv)

            custom_root = tdp / "custom_waves"
            state = {"n": 7}

            def mock_query(q, **kw):
                return make_rows(state["n"])

            with mock.patch.object(fw, "DATA_DIR", fake_data), mock.patch.object(
                fw, "execute_sparql_csv", side_effect=mock_query
            ), mock.patch.object(fw.time, "sleep", return_value=None):
                res_w1 = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1950,
                    min_sitelinks=25,
                    force=False,
                    output_root=custom_root,
                    wave_label="wave_one",
                )
            self.assertEqual(res_w1["n_people"], 7)
            w1_sha = sha256_bytes(res_w1["combined_path"])

            # Re-running wave_one as a fresh pull (resume=False, force=False) must fail safely
            with mock.patch.object(fw, "DATA_DIR", fake_data):
                with self.assertRaises(FileExistsError):
                    fw.run_cohort_pull(
                        start_decade=1950,
                        end_decade=1950,
                        min_sitelinks=25,
                        force=False,
                        output_root=custom_root,
                        wave_label="wave_one",
                        resume=False,
                    )

            # Add an 8th person, run wave_two on SAME custom_root and wave_three on DATA_DIR -> sees 8 while w1 & canonical stay unchanged
            state["n"] = 8
            with mock.patch.object(fw, "DATA_DIR", fake_data), mock.patch.object(
                fw, "execute_sparql_csv", side_effect=mock_query
            ), mock.patch.object(fw.time, "sleep", return_value=None):
                res_w2 = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1950,
                    min_sitelinks=25,
                    force=False,
                    output_root=custom_root,
                    wave_label="wave_two",
                )
                res_w3 = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1950,
                    min_sitelinks=25,
                    force=True,
                    output_root=fake_data,
                    wave_label="wave_under_data",
                )

            self.assertEqual(res_w2["n_people"], 8)
            self.assertEqual(res_w3["n_people"], 8)
            self.assertEqual(sha256_bytes(res_w1["combined_path"]), w1_sha)
            self.assertEqual(sha256_bytes(canon_csv), canon_sha)

    def test_interrupted_split_decade_resume_restores_all_statements(self) -> None:
        def stmt_row(qid: str, dob: str, stmt_id: str, prec: str = "11") -> dict[str, str]:
            return {
                "person": f"http://www.wikidata.org/entity/{qid}",
                "dobStmt": stmt_id,
                "dob": dob,
                "dobRaw": dob,
                "dobValueKind": "time",
                "dobPrecision": prec,
                "dobCalendar": "Q1985727",
                "dodStmt": "",
                "dod": "",
                "dodRaw": "",
                "dodValueKind": "",
                "dodPrecision": "",
                "dodCalendar": "",
                "sitelinks": "40",
            }

        # 8 statements across 6 people in 1950-1959 (4 in 1950-54, 4 in 1955-59) + 1 statement in 1960-1969 = 9 total
        rows_50_54 = [
            stmt_row("Q1", "1951-01-01T00:00:00Z", "s1a", "9"),
            stmt_row("Q1", "1951-05-01T00:00:00Z", "s1b", "11"),
            stmt_row("Q2", "1952-03-04T00:00:00Z", "s2a", "11"),
            stmt_row("Q3", "1954-07-08T00:00:00Z", "s3a", "11"),
        ]
        rows_55_59 = [
            stmt_row("Q4", "1955-02-02T00:00:00Z", "s4a", "11"),
            stmt_row("Q4", "1956-02-02T00:00:00Z", "s4b", "9"),
            stmt_row("Q5", "1957-08-09T00:00:00Z", "s5a", "11"),
            stmt_row("Q6", "1959-11-12T00:00:00Z", "s6a", "11"),
        ]
        rows_60_69 = [stmt_row("Q7", "1962-04-05T00:00:00Z", "s7a", "11")]

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            root = tdp / "waves"

            def make_side_effect(fail_1960s: bool):
                def _fn(q, **kw):
                    if '1950-01-01T00:00:00Z' in q and '1960-01-01T00:00:00Z' in q:
                        raise fw.QueryTimeoutError("Forced 1950s timeout")
                    if '1950-01-01T00:00:00Z' in q and '1955-01-01T00:00:00Z' in q:
                        return pd.DataFrame(rows_50_54)
                    if '1955-01-01T00:00:00Z' in q and '1960-01-01T00:00:00Z' in q:
                        return pd.DataFrame(rows_55_59)
                    if fail_1960s:
                        raise RuntimeError("Simulated mid-run failure on 1960s")
                    return pd.DataFrame(rows_60_69)
                return _fn

            # 1. Interrupted run: 1950s splits and finishes, 1960s aborts
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(True)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                with self.assertRaises(RuntimeError):
                    fw.run_cohort_pull(
                        start_decade=1950,
                        end_decade=1960,
                        min_sitelinks=25,
                        include_precision=True,
                        output_root=root,
                        wave_label="interrupted_run",
                        resume=False,
                    )

            # 2. Resume interrupted run -> must restore all 8 split-decade statements + 1960s = 9 total
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(False)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                res_resumed = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1960,
                    min_sitelinks=25,
                    include_precision=True,
                    output_root=root,
                    wave_label="interrupted_run",
                    resume=True,
                )

            # 3. Clean uninterrupted baseline run for comparison
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(False)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                res_clean = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1960,
                    min_sitelinks=25,
                    include_precision=True,
                    output_root=root,
                    wave_label="clean_run",
                    resume=False,
                )

            st_resumed = pd.read_csv(res_resumed["stmt_combined_path"])
            st_clean = pd.read_csv(res_clean["stmt_combined_path"])
            self.assertEqual(res_resumed["n_people"], 7)
            self.assertEqual(len(st_resumed), 9)
            self.assertEqual(st_resumed.groupby("id").size().to_dict(), st_clean.groupby("id").size().to_dict())

    def test_same_year_death_date_tiebreak_with_and_without_precision(self) -> None:
        cutoff = pd.Timestamp("2026-12-10")
        row_dec09_plain = {"person": "http://www.wikidata.org/entity/Q888", "dob": "1945-06-10T00:00:00Z", "dod": "2026-12-09T00:00:00Z", "sitelinks": "30"}
        row_dec11_plain = {"person": "http://www.wikidata.org/entity/Q888", "dob": "1945-06-10T00:00:00Z", "dod": "2026-12-11T00:00:00Z", "sitelinks": "30"}

        df_plain_a = fw.clean_raw_df(pd.DataFrame([row_dec09_plain, row_dec11_plain]))
        df_plain_b = fw.clean_raw_df(pd.DataFrame([row_dec11_plain, row_dec09_plain]))
        self.assertEqual(df_plain_a.iloc[0]["dod"], "2026-12-09T00:00:00Z")
        self.assertEqual(df_plain_b.iloc[0]["dod"], "2026-12-09T00:00:00Z")
        self.assertTrue(pd.Timestamp(df_plain_a.iloc[0]["dod"][:10]) <= cutoff)
        self.assertTrue(pd.Timestamp(df_plain_b.iloc[0]["dod"][:10]) <= cutoff)

        row_dec09_prec = {
            **row_dec09_plain,
            "dobStmt": "sb", "dobRaw": "1945-06-10T00:00:00Z", "dobValueKind": "time", "dobPrecision": "11", "dobCalendar": "Q1985727",
            "dodStmt": "sd1", "dodRaw": "2026-12-09T00:00:00Z", "dodValueKind": "time", "dodPrecision": "11", "dodCalendar": "Q1985727",
        }
        row_dec11_prec = {
            **row_dec11_plain,
            "dobStmt": "sb", "dobRaw": "1945-06-10T00:00:00Z", "dobValueKind": "time", "dobPrecision": "11", "dobCalendar": "Q1985727",
            "dodStmt": "sd2", "dodRaw": "2026-12-11T00:00:00Z", "dodValueKind": "time", "dodPrecision": "11", "dodCalendar": "Q1985727",
        }
        df_prec_a = fw.clean_raw_df(pd.DataFrame([row_dec09_prec, row_dec11_prec]))
        df_prec_b = fw.clean_raw_df(pd.DataFrame([row_dec11_prec, row_dec09_prec]))
        self.assertEqual(df_prec_a.iloc[0]["dod"], "2026-12-09T00:00:00Z")
        self.assertEqual(df_prec_b.iloc[0]["dod"], "2026-12-09T00:00:00Z")
        self.assertTrue(pd.Timestamp(df_prec_a.iloc[0]["dod"][:10]) <= cutoff)
        self.assertTrue(pd.Timestamp(df_prec_b.iloc[0]["dod"][:10]) <= cutoff)

    def test_partial_child_cache_and_missing_child_statement_recovery(self) -> None:
        def stmt_row(qid: str, dob: str, stmt_id: str, prec: str = "11") -> dict[str, str]:
            return {
                "person": f"http://www.wikidata.org/entity/{qid}",
                "dobStmt": stmt_id,
                "dob": dob,
                "dobRaw": dob,
                "dobValueKind": "time",
                "dobPrecision": prec,
                "dobCalendar": "Q1985727",
                "dodStmt": "",
                "dod": "",
                "dodRaw": "",
                "dodValueKind": "",
                "dodPrecision": "",
                "dodCalendar": "",
                "sitelinks": "40",
            }

        rows_50_54 = [
            stmt_row("Q1", "1951-01-01T00:00:00Z", "s1a", "9"),
            stmt_row("Q1", "1951-05-01T00:00:00Z", "s1b", "11"),
            stmt_row("Q2", "1952-03-04T00:00:00Z", "s2a", "11"),
            stmt_row("Q3", "1954-07-08T00:00:00Z", "s3a", "11"),
        ]
        rows_55_59 = [
            stmt_row("Q4", "1955-02-02T00:00:00Z", "s4a", "11"),
            stmt_row("Q4", "1956-02-02T00:00:00Z", "s4b", "9"),
            stmt_row("Q5", "1957-08-09T00:00:00Z", "s5a", "11"),
            stmt_row("Q6", "1959-11-12T00:00:00Z", "s6a", "11"),
        ]
        rows_60_69 = [stmt_row("Q7", "1962-04-05T00:00:00Z", "s7a", "11")]

        def make_side_effect(fail_1960s: bool):
            def _fn(q, **kw):
                if '1950-01-01T00:00:00Z' in q and '1960-01-01T00:00:00Z' in q:
                    raise fw.QueryTimeoutError("Forced 1950s timeout")
                if '1950-01-01T00:00:00Z' in q and '1955-01-01T00:00:00Z' in q:
                    return pd.DataFrame(rows_50_54)
                if '1955-01-01T00:00:00Z' in q and '1960-01-01T00:00:00Z' in q:
                    return pd.DataFrame(rows_55_59)
                if fail_1960s:
                    raise RuntimeError("Simulated mid-run failure on 1960s")
                return pd.DataFrame(rows_60_69)
            return _fn

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "waves"

            # Baseline uninterrupted pull for exact QID and per-QID statement count reference
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(False)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                res_base = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1960,
                    min_sitelinks=25,
                    include_precision=True,
                    output_root=root,
                    wave_label="baseline",
                )
            base_people = sorted(pd.read_csv(res_base["combined_path"])["id"].tolist())
            base_stmt_counts = pd.read_csv(res_base["stmt_combined_path"]).groupby("id").size().to_dict()

            # Scenario A: truncated child people CSV (1 row) before interrupted 1960s
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(True)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                with self.assertRaises(RuntimeError):
                    fw.run_cohort_pull(
                        start_decade=1950,
                        end_decade=1960,
                        min_sitelinks=25,
                        include_precision=True,
                        output_root=root,
                        wave_label="trunc_child",
                    )
            w_raw = root / "trunc_child" / "raw"
            child_50_54 = w_raw / "subchunks" / "wikidata_birth_1950_1954_sl25_prec.csv"
            # Simulate interrupted partial write of child CSV AND unfinalized decade cache
            pd.read_csv(child_50_54).iloc[:1].to_csv(child_50_54, index=False)
            (w_raw / "wikidata_birth_1950_1959_sl25_prec.provenance.json").unlink()

            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(False)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                res_a = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1960,
                    min_sitelinks=25,
                    include_precision=True,
                    output_root=root,
                    wave_label="trunc_child",
                    resume=True,
                )
            self.assertEqual(sorted(pd.read_csv(res_a["combined_path"])["id"].tolist()), base_people)
            st_a = pd.read_csv(res_a["stmt_combined_path"])
            self.assertEqual(len(st_a), 9)
            self.assertEqual(st_a.groupby("id").size().to_dict(), base_stmt_counts)

            # Scenario B: missing child statement file while parent 1950s times out again on resume
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(True)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                with self.assertRaises(RuntimeError):
                    fw.run_cohort_pull(
                        start_decade=1950,
                        end_decade=1960,
                        min_sitelinks=25,
                        include_precision=True,
                        output_root=root,
                        wave_label="missing_stmt",
                    )
            wb_raw = root / "missing_stmt" / "raw"
            stmt_55_59 = wb_raw / "statements" / "wikidata_statements_1955_1959_sl25_prec.csv"
            stmt_55_59.rename(stmt_55_59.with_suffix(".csv.bak"))
            # Leave decade provenance intact: _load_verified_decade must detect the missing child
            # statement file, force rebuild of the decade, and _load_verified_subchunk must re-fetch 1955-59.

            with mock.patch.object(fw, "execute_sparql_csv", side_effect=make_side_effect(False)), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                res_b = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1960,
                    min_sitelinks=25,
                    include_precision=True,
                    output_root=root,
                    wave_label="missing_stmt",
                    resume=True,
                )
            self.assertEqual(sorted(pd.read_csv(res_b["combined_path"])["id"].tolist()), base_people)
            st_b = pd.read_csv(res_b["stmt_combined_path"])
            self.assertEqual(len(st_b), 9)
            self.assertEqual(st_b.groupby("id").size().to_dict(), base_stmt_counts)

    def test_resume_requires_existing_wave_matching_settings_and_preserves_completed_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "waves"
            calls = []

            def mock_two_decades(q, **kw):
                calls.append(q)
                if '1950-01-01T00:00:00Z' in q:
                    return pd.DataFrame([
                        {"person": "http://www.wikidata.org/entity/Q1", "dob": "1951-01-01T00:00:00Z", "dod": "", "sitelinks": "30"},
                        {"person": "http://www.wikidata.org/entity/Q1", "dob": "1952-02-02T00:00:00Z", "dod": "", "sitelinks": "30"},
                    ])
                return pd.DataFrame([
                    {"person": "http://www.wikidata.org/entity/Q2", "dob": "1963-03-03T00:00:00Z", "dod": "", "sitelinks": "35"},
                ])

            # 1. Unknown wave label with resume=True issues 0 queries and creates NO directory
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=mock_two_decades):
                with self.assertRaises(FileNotFoundError):
                    fw.run_cohort_pull(
                        start_decade=1950,
                        end_decade=1960,
                        min_sitelinks=25,
                        output_root=root,
                        wave_label="unknown_wave",
                        resume=True,
                    )
            self.assertEqual(len(calls), 0)
            self.assertFalse((root / "unknown_wave").exists())

            # 2. Complete a two-decade wave (2 people, 3 statements)
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=mock_two_decades), mock.patch.object(
                fw.time, "sleep", return_value=None
            ):
                res = fw.run_cohort_pull(
                    start_decade=1950,
                    end_decade=1960,
                    min_sitelinks=25,
                    output_root=root,
                    wave_label="completed_wave",
                )
            comb_sha = sha256_bytes(res["combined_path"])
            stmt_sha = sha256_bytes(res["stmt_combined_path"])
            calls.clear()

            # 3. Attempt resume with shorter range (1950-1950 instead of 1950-1960) -> rejected, 0 queries, hashes intact
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=mock_two_decades):
                with self.assertRaises(ValueError):
                    fw.run_cohort_pull(
                        start_decade=1950,
                        end_decade=1950,
                        min_sitelinks=25,
                        output_root=root,
                        wave_label="completed_wave",
                        resume=True,
                    )
            self.assertEqual(len(calls), 0)
            self.assertEqual(sha256_bytes(res["combined_path"]), comb_sha)
            self.assertEqual(sha256_bytes(res["stmt_combined_path"]), stmt_sha)

            # 4. Attempt resume with identical settings on already-completed wave -> rejected, hashes intact
            with mock.patch.object(fw, "execute_sparql_csv", side_effect=mock_two_decades):
                with self.assertRaises(RuntimeError):
                    fw.run_cohort_pull(
                        start_decade=1950,
                        end_decade=1960,
                        min_sitelinks=25,
                        output_root=root,
                        wave_label="completed_wave",
                        resume=True,
                    )
            self.assertEqual(len(calls), 0)
            self.assertEqual(sha256_bytes(res["combined_path"]), comb_sha)
            self.assertEqual(sha256_bytes(res["stmt_combined_path"]), stmt_sha)

    def test_canonical_frozen_extract_unchanged(self) -> None:
        if CANONICAL_CSV.exists():
            self.assertEqual(sha256_bytes(CANONICAL_CSV), EXPECTED_CANONICAL_SHA256)


if __name__ == "__main__":
    unittest.main()
