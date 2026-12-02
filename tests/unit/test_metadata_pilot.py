"""Deterministic mocked tests for the Step 2.6 metadata pilot. No live requests."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ml.data_collection import metadata_pilot as pilot

TEST_UA = "MusicMatchAI/0.1 (test-contact@example.org)"


def event_line(track_mbid: str, artist: str = "Artist A", track: str = "Song A") -> str:
    return "\t".join(
        ("user_000001", "2009-04-08T01:57:47Z", "", artist, track_mbid, track)
    )


def fake_result(payload: object | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        payload=payload,
        cache_hit=False,
        attempts=1,
        network_requests=1,
        redirected=False,
        status_code=200,
        redirect_count=0,
    )


class FakeClient:
    def __init__(
        self,
        lookup_payloads: dict[str, object | None],
        search_payloads: list[object | None] | None = None,
    ) -> None:
        self.lookup_payloads = lookup_payloads
        self.search_payloads = list(search_payloads or [])
        self.network_requests = 0
        self.cache_hits = 0
        self.retry_waits_seconds = 0.0

    def lookup_recording(self, mbid: str) -> SimpleNamespace:
        self.network_requests += 1
        return fake_result(self.lookup_payloads.get(mbid))

    def search_recordings(self, query: str, limit: int = 5) -> SimpleNamespace:
        self.network_requests += 1
        payload = self.search_payloads.pop(0) if self.search_payloads else {"recordings": []}
        return fake_result(payload)


class FailingClient:
    network_requests = 1
    cache_hits = 0
    retry_waits_seconds = 0.0

    def lookup_recording(self, mbid: str) -> None:
        raise RuntimeError("network unavailable")

    def search_recordings(self, query: str, limit: int = 5) -> None:
        raise RuntimeError("network unavailable")


def test_scan_event_file_counts_tracks_and_blank_pairs(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    path.write_text(
        "\n".join(
            [
                event_line("mbid-a"),
                event_line("mbid-a"),
                event_line(""),
                event_line("", track="Song B"),
                event_line("", track="Song B"),
                "broken\tline",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    scan = pilot.scan_event_file(path)
    assert scan.total_records == 6
    assert scan.valid_records == 5
    assert scan.malformed_records == 1
    assert scan.nonblank_track_events == 2
    assert scan.blank_track_events == 3
    assert scan.eligible_missing_events == 3
    assert scan.track_counts == {"mbid-a": 2}
    assert scan.missing_pairs == {("Artist A", "Song A"): 1, ("Artist A", "Song B"): 2}


def test_stratified_mbid_sample_is_deterministic_and_distinct() -> None:
    counts = {
        f"00000000-0000-4000-8000-{index:012d}": 1 + (index % 5)
        for index in range(30_000)
    }
    strata = pilot.build_strata(counts)
    assert [stratum.denominator for stratum in strata] == [300, 2700, 27000]
    first = pilot.sample_track_mbids(strata)
    second = pilot.sample_track_mbids(strata)
    assert first == second
    assert len(first) == 300
    assert len({row["original_track_mbid"] for row in first}) == 300
    assert {row["frequency_stratum"] for row in first} == {
        "popular",
        "medium",
        "long_tail",
    }
    assert sum(row["frequency_stratum"] == "popular" for row in first) == 100


def test_missing_pair_sample_is_distinct_and_reproducible() -> None:
    pairs = {(f"Artist {index}", f"Song {index}"): index + 1 for index in range(100)}
    first = pilot.sample_missing_pairs(pairs)
    second = pilot.sample_missing_pairs(pairs)
    assert first == second
    assert len(first) == 30
    assert len({(row["artist_name"], row["track_name"]) for row in first}) == 30
    assert all(row["assigned_track_mbid"] is None for row in first)


def test_query_escaping_and_text_normalisation() -> None:
    assert pilot.build_search_query('A\\B "X"', "Song") == (
        'artist:"A\\\\B \\"X\\"" AND recording:"Song"'
    )
    assert pilot.normalize_text("The Beatles!") == pilot.normalize_text("the beatles")


def test_parse_recording_result_separates_original_and_resolved_mbids() -> None:
    sample = {"original_track_mbid": "old", "resolved_track_mbid": None}
    payload = {
        "id": "new",
        "title": "Song",
        "length": 210000,
        "artist-credit": [
            {"name": "Artist A", "artist": {"id": "artist-1", "name": "Artist A"}}
        ],
        "genres": [{"name": "rock", "count": 3}],
        "tags": [{"name": "live", "count": 2}],
        "first-release-date": "2005-01-01",
        "disambiguation": "",
    }
    row = pilot.parse_recording_result(sample, payload, fake_result(payload))
    assert row["status"] == "found"
    assert row["original_track_mbid"] == "old"
    assert row["resolved_track_mbid"] == "new"
    assert row["mbid_changed_by_lookup"] is True
    assert row["duration_ms"] == 210000
    assert row["genres"] == [{"name": "rock", "count": 3}]
    assert row["missing_fields"] == []


def test_parse_recording_result_flags_missing_metadata_without_fabrication() -> None:
    payload = {"id": "abc", "title": "Song", "artist-credit": []}
    row = pilot.parse_recording_result(
        {"original_track_mbid": "abc", "resolved_track_mbid": None},
        payload,
        fake_result(payload),
    )
    assert row["status"] == "found"
    assert row["duration_ms"] is None
    assert set(row["missing_fields"]) == {"artist", "duration", "genres", "tags"}


def test_classify_search_confirmed_ambiguous_and_unmatched() -> None:
    payload = {
        "recordings": [
            {
                "id": "mbid-1",
                "title": "Song A",
                "score": 95,
                "length": 200000,
                "artist-credit": [
                    {"artist": {"id": "artist-1", "name": "Artist A"}}
                ],
            }
        ]
    }
    sample = {
        "artist_name": "Artist A",
        "track_name": "Song A",
        "original_track_mbid": None,
        "resolved_track_mbid": None,
        "assigned_track_mbid": None,
    }
    candidate = pilot.classify_search_result(sample, payload, fake_result(payload))
    assert candidate["status"] == "high_confidence_candidate"
    assert "not independently verified" in candidate["classification_reason"]
    assert candidate["assigned_track_mbid"] is None

    ambiguous_payload = {
        "recordings": [
            dict(payload["recordings"][0]),
            dict(payload["recordings"][0], id="mbid-2"),
        ]
    }
    ambiguous = pilot.classify_search_result(
        sample, ambiguous_payload, fake_result(ambiguous_payload)
    )
    assert ambiguous["status"] == "ambiguous"
    assert len(ambiguous["candidates"]) == 2

    weak_payload = {
        "recordings": [
            {
                "id": "mbid-3",
                "title": "Different Song",
                "score": 10,
                "artist-credit": [
                    {"artist": {"id": "artist-3", "name": "Different Artist"}}
                ],
            }
        ]
    }
    unmatched = pilot.classify_search_result(
        sample, weak_payload, fake_result(weak_payload)
    )
    assert unmatched["status"] == "unmatched"


def test_collect_recordings_reports_network_errors_without_invented_metadata() -> None:
    sample = {"original_track_mbid": "abc", "resolved_track_mbid": None}
    rows = pilot.collect_recordings(FailingClient(), [sample])
    assert rows[0]["status"] == "error"
    assert rows[0]["error_type"] == "RuntimeError"
    assert rows[0]["resolved_track_mbid"] is None
    assert "title" not in rows[0]


def test_collect_searches_reports_errors_without_assignment() -> None:
    sample = {
        "artist_name": "Artist A",
        "track_name": "Song A",
        "original_track_mbid": None,
        "resolved_track_mbid": None,
        "assigned_track_mbid": None,
    }
    rows = pilot.collect_searches(FailingClient(), [sample])
    assert rows[0]["status"] == "error"
    assert rows[0]["candidates"] == []
    assert rows[0]["assigned_track_mbid"] is None


def test_report_uses_explicit_denominators_and_hides_contact(tmp_path: Path) -> None:
    counts = {
        f"00000000-0000-4000-8000-{index:012d}": index + 1 for index in range(30_000)
    }
    strata = pilot.build_strata(counts)
    samples = pilot.sample_track_mbids(strata)
    pairs = pilot.sample_missing_pairs(
        {(f"Artist {index}", f"Song {index}"): index + 1 for index in range(40)}
    )
    lookup_payloads = {
        row["original_track_mbid"]: {
            "id": row["original_track_mbid"],
            "title": "Song",
            "length": 100000,
            "artist-credit": [
                {"artist": {"id": "artist-1", "name": "Artist A"}}
            ],
            "genres": [{"name": "rock", "count": 1}],
            "tags": [{"name": "live", "count": 1}],
        }
        for row in samples
    }
    client = FakeClient(lookup_payloads)
    lookups = pilot.collect_recordings(client, samples)
    searches = pilot.collect_searches(client, pairs)
    scan = pilot.ScanResult(2, 2, 0, 2, 0, 0, counts, {})
    config = {
        "user_agent_source": "local .env (value not emitted)",
        "base_url": "https://musicbrainz.org/ws/2",
        "min_interval_seconds": 1.1,
        "timeout_seconds": (5.0, 15.0),
        "max_attempts": 4,
        "backoff_base_seconds": 1.0,
        "max_backoff_seconds": 30.0,
        "cache_dir": tmp_path / "cache",
    }
    report = pilot.make_report(
        root=tmp_path,
        event_path=tmp_path / "events.tsv",
        sha256=pilot.EXPECTED_EVENT_SHA256,
        scan=scan,
        strata=strata,
        samples=samples,
        pairs=pairs,
        lookup_rows=lookups,
        search_rows=searches,
        client=client,  # type: ignore[arg-type]
        user_agent_valid=True,
        config=config,
    )
    assert report["overall_status"] == "PASS"
    assert report["metadata"]["coverage_among_found"]["denominator"] == 300
    assert report["metadata"]["coverage_among_found"]["title_percent"] == 100.0
    assert report["missing_mbid_search"]["requested_pairs"] == 30
    assert len(report["metadata"]["by_stratum"]) == 3
    assert "population_weighted_estimates" in report["metadata"]
    assert "reconciliation" in report["request_accounting"]
    assert "capacity_planning" in report
    assert report["missing_mbid_search"]["identity_verification_status"].startswith("none")
    serialized = json.dumps(report)
    assert TEST_UA not in serialized
    assert "user_000001" not in serialized


def test_write_report_refuses_to_emit_contact(tmp_path: Path) -> None:
    report = {"contact": TEST_UA, "checks": {}}
    with pytest.raises(pilot.MetadataPilotError):
        pilot.write_report(tmp_path / "report.json", report, TEST_UA)
    assert not (tmp_path / "report.json").exists()


def test_stratum_coverage_and_weighted_estimates_are_explicit() -> None:
    strata = [
        pilot.Stratum("popular", "top", 100, []),
        pilot.Stratum("medium", "next", 200, []),
        pilot.Stratum("long_tail", "rest", 700, []),
    ]
    rows = [
        {
            "frequency_stratum": "popular",
            "status": "found",
            "genres": [{"name": "rock", "count": 1}],
            "tags": [{"name": "live", "count": 1}],
            "duration_ms": 200000,
            "request": {"redirected": False, "redirect_count": 0},
        },
        {
            "frequency_stratum": "medium",
            "status": "found",
            "genres": [{"name": "pop", "count": 1}],
            "tags": [],
            "duration_ms": None,
            "request": {"redirected": False, "redirect_count": 0},
        },
        {
            "frequency_stratum": "medium",
            "status": "not_found",
            "missing_fields": ["recording"],
            "request": {"redirected": False, "redirect_count": 0},
        },
        {
            "frequency_stratum": "long_tail",
            "status": "found",
            "genres": [],
            "tags": [{"name": "indie", "count": 1}],
            "duration_ms": None,
            "request": {"redirected": False, "redirect_count": 0},
        },
    ]
    by_stratum = pilot.compute_stratum_coverage(rows, strata)
    assert [row["lookup_percent_of_sample"] for row in by_stratum] == [100.0, 50.0, 100.0]
    assert [row["genres_percent_of_sample"] for row in by_stratum] == [100.0, 50.0, 0.0]
    assert [row["tags_percent_of_sample"] for row in by_stratum] == [100.0, 0.0, 100.0]

    weighted = pilot.compute_population_weighted_estimates(rows, strata)
    assert weighted["lookup_success_percent_of_pool"] == 90.0
    assert weighted["genres_percent_of_pool"] == 20.0
    assert weighted["tags_percent_of_pool"] == 80.0
    assert weighted["estimated_found_recordings"] == 900
    assert weighted["estimated_recordings_with_genres"] == 200
    assert weighted["genres_percent_of_found"] == 22.222222
    assert weighted["estimated_recordings_with_tags"] == 800


def test_request_reconciliation_separates_attempts_retries_redirects_and_cache() -> None:
    lookups = [
        {"request": {"attempts": 1, "redirected": False, "redirect_count": 0}},
        {"request": {"attempts": 2, "redirected": True, "redirect_count": 1}},
    ]
    searches = [{"request": {"attempts": 2, "redirected": False, "redirect_count": 0}}]
    client = SimpleNamespace(network_requests=5, cache_hits=0, retry_waits_seconds=1.0)
    result = pilot.compute_request_reconciliation(lookups, searches, client)
    assert result["logical_item_calls"] == 3
    assert result["recorded_http_attempts"] == 5
    assert result["retries_after_first_attempt"] == 2
    assert result["redirected_lookups"] == 1
    assert result["minimum_redirect_hops"] == 1
    assert result["minimum_wire_http_requests"] == 6
    assert result["network_requests_field"] == 5
    assert result["legacy_wire_undercount"] == 1
    assert result["total_attempts_plus_cache_hits"] == 5


def test_capacity_planning_extrapolates_cache_bytes_and_request_time(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    (cache_dir / "a.json").write_text("x" * 100, encoding="utf-8")
    (cache_dir / "b.json").write_text("x" * 200, encoding="utf-8")
    lookups = [{"request": {"attempts": 1}}, {"request": {"attempts": 1}}]
    result = pilot.compute_capacity_planning(
        pool_size=10_000_000,
        blank_pair_count=1_000_000,
        min_interval_seconds=1.0,
        cache_dir=cache_dir,
        lookup_rows=lookups,
    )
    assert result["cache_files_measured"] == 2
    assert result["cache_bytes_measured"] == 300
    assert result["mean_cache_bytes_per_success"] == 150
    assert result["estimated_json_cache_gb"] == 1.5
    assert result["estimated_wire_requests_for_pool"] == 10_000_000
    assert "database dumps" in result["alternatives"]


def test_cached_redirect_has_no_wire_cost() -> None:
    cached = {"request": {"cache_hit": True, "attempts": 0, "redirect_count": 1}}
    client = SimpleNamespace(network_requests=0, cache_hits=1, retry_waits_seconds=0.0)
    counts = pilot.compute_request_reconciliation([cached], [], client)
    assert counts["minimum_wire_http_requests"] == counts["retries_after_first_attempt"] == 0


def test_cli_protects_raw_file_before_collection(tmp_path: Path) -> None:
    path = tmp_path / pilot.EVENT_FILENAME
    path.write_bytes(b"original")
    with pytest.raises(ValueError, match="inside the raw"):
        pilot.main(["--data-dir", str(tmp_path), "--output", str(path)])
    assert path.read_bytes() == b"original"

def test_cached_lookup_sample_cannot_predict_cold_cache_runtime(tmp_path: Path) -> None:
    result = pilot.compute_capacity_planning(
        pool_size=100, blank_pair_count=10, min_interval_seconds=1.1, cache_dir=tmp_path,
        lookup_rows=[{"request": {"attempts": 0}}, {"request": {"attempts": 2}}],
    )
    assert result["estimated_wire_requests_for_pool"] is None
    assert result["estimated_combined_days"] is None
