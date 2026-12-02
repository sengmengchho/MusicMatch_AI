"""Deterministic unit tests for the Step 2.3 dataset verifier."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ml.data_collection import verify_dataset as verifier

ABC_MD5 = "900150983cd24fb0d6963f7d28e17f72"
ABC_SHA256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
VALID_TIMESTAMP = "2009-04-08T01:57:47Z"


def event_line(
    user: str = "user_000001",
    timestamp: str = VALID_TIMESTAMP,
    artist_mbid: str = "artist-mbid",
    artist_name: str = "Artist",
    track_mbid: str = "track-mbid",
    track_name: str = "Song",
    ending: bytes = b"\n",
) -> bytes:
    return (
        "\t".join((user, timestamp, artist_mbid, artist_name, track_mbid, track_name)).encode(
            "utf-8"
        )
        + ending
    )


def write_events(path: Path, lines: list[bytes]) -> None:
    path.write_bytes(b"".join(lines))


def make_synthetic_data_dir(
    tmp_path: Path,
    event_lines: list[bytes],
    profile_lines: list[bytes] | None = None,
    readme_bytes: bytes = b"Synthetic dataset README\n",
) -> Path:
    data_dir = tmp_path / "data" / "raw" / "lastfm-dataset-1K"
    data_dir.mkdir(parents=True)
    write_events(data_dir / verifier.EVENT_FILENAME, event_lines)
    (data_dir / verifier.PROFILE_FILENAME).write_bytes(
        b"user_000001\tm\t30\tMexico\tApr 27, 2005\n"
        if profile_lines is None
        else b"".join(profile_lines)
    )
    (data_dir / verifier.README_FILENAME).write_bytes(readme_bytes)
    return data_dir


def make_config(
    tmp_path: Path,
    data_dir: Path,
    *,
    sample_size: int = 10,
    expected_event_count: int | None = None,
    expected_unique_users: int | None = None,
    with_real_references: bool = False,
) -> verifier.VerificationConfig:
    output = tmp_path / "artifacts" / "metrics" / "dataset_verification.json"
    sizes = {
        name: (data_dir / name).stat().st_size for name in verifier.REQUIRED_FILES
    }
    if with_real_references:
        events_md5 = verifier.PUBLISHER_MD5[verifier.EVENT_FILENAME]
        profile_md5 = verifier.PUBLISHER_MD5[verifier.PROFILE_FILENAME]
    else:
        events_md5 = verifier.compute_checksums(data_dir / verifier.EVENT_FILENAME)[0]
        profile_md5 = verifier.compute_checksums(data_dir / verifier.PROFILE_FILENAME)[0]
    return verifier.VerificationConfig(
        project_root=tmp_path,
        data_dir=data_dir,
        output_path=output,
        sample_size=sample_size,
        expected_sizes_bytes=sizes,
        expected_event_count=expected_event_count,
        expected_unique_users=expected_unique_users,
        events_reference_md5=events_md5,
        profile_reference_md5=profile_md5,
    )


def test_md5_calculation_matches_known_digest(tmp_path: Path) -> None:
    path = tmp_path / "abc.bin"
    path.write_bytes(b"abc")
    assert verifier.compute_checksums(path)[0] == ABC_MD5


def test_sha256_calculation_matches_known_digest(tmp_path: Path) -> None:
    path = tmp_path / "abc.bin"
    path.write_bytes(b"abc")
    assert verifier.compute_checksums(path)[1] == ABC_SHA256


def test_checksum_comparison_correct() -> None:
    assert verifier.compare_checksum(ABC_MD5, ABC_MD5.upper()) == "MATCH"


def test_checksum_comparison_incorrect() -> None:
    assert verifier.compare_checksum(ABC_MD5, "0" * 32) == "MISMATCH"


def test_checksum_comparison_missing_reference() -> None:
    assert verifier.compare_checksum(ABC_MD5, None) == "REFERENCE_NOT_AVAILABLE"


def test_correct_record_count(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(path, [event_line(), event_line(user="user_000002"), event_line()])
    result = verifier.scan_events_file(path)
    assert result["counts"]["total_records"] == 3
    assert result["counts"]["valid_six_field_records"] == 3


def test_record_count_without_final_newline(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(path, [event_line(ending=b"\n"), event_line(ending=b"")])
    result = verifier.scan_events_file(path)
    assert result["counts"]["total_records"] == 2
    assert result["counts"]["valid_six_field_records"] == 2


def test_crlf_line_endings(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(path, [event_line(ending=b"\r\n"), event_line(ending=b"\r\n")])
    result = verifier.scan_events_file(path)
    assert result["counts"]["total_records"] == 2
    assert result["counts"]["valid_six_field_records"] == 2


def test_blank_records_are_counted_separately(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(
        path,
        [event_line(), b"\n", event_line(), b"\r\n", b"   \n"],
    )
    result = verifier.scan_events_file(path)
    assert result["counts"]["total_records"] == 5
    assert result["counts"]["blank_records"] == 3
    assert result["counts"]["valid_six_field_records"] == 2


def test_fewer_and_more_than_six_fields_are_detected(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(
        path,
        [
            event_line(),
            b"user_000001\t2009-04-08T01:57:47Z\tartist\n",
            b"user_000001\t2009-04-08T01:57:47Z\ta\tb\tc\td\te\tf\n",
        ],
    )
    result = verifier.scan_events_file(path)
    counts = result["counts"]
    assert counts["too_few_field_records"] == 1
    assert counts["too_many_field_records"] == 1
    assert result["field_count_examples"] == [
        {"line_number": 2, "field_count": 3},
        {"line_number": 3, "field_count": 8},
    ]
    assert counts["accounting_invariant_passed"] is True


def test_empty_mbid_fields_preserve_six_field_structure(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(
        path,
        [event_line(artist_mbid="", track_mbid="", artist_name="Unknown", track_name="Unknown")],
    )
    result = verifier.scan_events_file(path, sample_size=1)
    assert result["counts"]["valid_six_field_records"] == 1
    assert result["sample"]["blank_artist_mbid_records"] == 1
    assert result["sample"]["blank_track_mbid_records"] == 1


def test_valid_utf8_sample_decoding(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(path, [event_line(artist_name="Björk")])
    result = verifier.scan_events_file(path, sample_size=1)
    assert result["sample"]["strict_utf8_decode_failures"] == 0
    assert result["sample"]["possible_text_anomaly_records"] == 0


def test_invalid_utf8_sample_detection(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    invalid_line = (
        b"user_000001\t" + VALID_TIMESTAMP.encode() + b"\tartist\tbad\xff\tsong\tname\n"
    )
    write_events(path, [invalid_line])
    result = verifier.scan_events_file(path, sample_size=1)
    assert result["sample"]["strict_utf8_decode_failures"] == 1
    assert result["sample"]["strict_utf8_decode_failure_lines"] == [1]


def test_valid_utc_timestamp_parsing() -> None:
    assert verifier.is_valid_utc_timestamp(VALID_TIMESTAMP) is True
    assert verifier.is_valid_utc_timestamp("2009-04-08 01:57:47Z") is False
    assert verifier.is_valid_utc_timestamp("2009-04-08T01:57:47+00:00") is False


def test_invalid_timestamp_detection_in_sample(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(path, [event_line(timestamp="2009-04-08 01:57:47Z")])
    result = verifier.scan_events_file(path, sample_size=1)
    assert result["sample"]["timestamp_parse_failures"] == 1
    assert result["sample"]["timestamp_parse_failure_lines"] == [1]


def test_profile_structure_and_header_detection(tmp_path: Path) -> None:
    no_header = tmp_path / "profile_no_header.tsv"
    no_header.write_bytes(
        b"user_000001\tm\t30\tMexico\tApr 27, 2005\n"
        b"user_000002\t\t\t\t\n"
    )
    result = verifier.scan_profile_file(no_header)
    assert result["header_present"] is False
    assert result["counts"]["valid_five_field_records"] == 2

    with_header = tmp_path / "profile_header.tsv"
    with_header.write_bytes(b"userid\tgender\tage\tcountry\tsignup\n")
    header_result = verifier.scan_profile_file(with_header)
    assert header_result["header_present"] is True
    assert header_result["header_field_names"] == [
        "userid",
        "gender",
        "age",
        "country",
        "signup",
    ]


def test_sample_size_is_bounded(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    write_events(path, [event_line(user=f"user_{index:06d}") for index in range(20)])
    result = verifier.scan_events_file(path, sample_size=3)
    assert result["sample"]["records_examined"] == 3
    assert result["counts"]["total_records"] == 20


def test_missing_required_dataset_file_creates_failed_check(tmp_path: Path) -> None:
    data_dir = tmp_path / "data" / "raw" / "lastfm-dataset-1K"
    data_dir.mkdir(parents=True)
    (data_dir / verifier.README_FILENAME).write_bytes(b"README\n")
    config = verifier.VerificationConfig(
        project_root=tmp_path,
        data_dir=data_dir,
        output_path=tmp_path / "report.json",
        sample_size=1,
        expected_event_count=1,
        expected_unique_users=1,
        events_reference_md5=None,
        profile_reference_md5=None,
    )
    report = verifier.run_verification(config)
    assert report["overall_status"] == "FAIL"
    assert any("file inventory" in item for item in report["failed_checks"])


def test_json_report_generation(tmp_path: Path) -> None:
    data_dir = make_synthetic_data_dir(tmp_path, [event_line(), event_line(user="user_000002")])
    config = make_config(
        tmp_path,
        data_dir,
        sample_size=2,
        expected_event_count=2,
        expected_unique_users=2,
    )
    report = verifier.run_verification(config)
    assert report["overall_status"] == "PASS"
    written = verifier.write_report(report, config.output_path)
    loaded = json.loads(written.read_text(encoding="utf-8"))
    assert loaded["schema_version"] == "1.0"
    assert loaded["events"]["counts"]["total_records"] == 2
    assert loaded["events"]["unique_users"] == 2
    assert loaded["failed_checks"] == []


@pytest.mark.parametrize("inside_raw", [True, False])
def test_unsafe_output_paths_are_rejected(tmp_path: Path, inside_raw: bool) -> None:
    data_dir = make_synthetic_data_dir(tmp_path, [event_line()])
    if inside_raw:
        unsafe = data_dir / "dataset_verification.json"
    else:
        unsafe = data_dir / verifier.EVENT_FILENAME
    with pytest.raises(ValueError):
        verifier.validate_output_path(unsafe, data_dir)


def test_overall_status_and_exit_code_behavior(tmp_path: Path) -> None:
    data_dir = make_synthetic_data_dir(tmp_path, [event_line()])
    events_md5, _ = verifier.compute_checksums(data_dir / verifier.EVENT_FILENAME)
    profile_md5, _ = verifier.compute_checksums(data_dir / verifier.PROFILE_FILENAME)
    sizes = {name: (data_dir / name).stat().st_size for name in verifier.REQUIRED_FILES}
    output = tmp_path / "report.json"
    common_args = [
        "--project-root",
        str(tmp_path),
        "--data-dir",
        str(data_dir),
        "--output",
        str(output),
        "--sample-size",
        "1",
        "--expected-event-count",
        "1",
        "--expected-unique-users",
        "1",
        "--events-md5-reference",
        events_md5,
        "--profile-md5-reference",
        profile_md5,
        "--expected-events-size",
        str(sizes[verifier.EVENT_FILENAME]),
        "--expected-profile-size",
        str(sizes[verifier.PROFILE_FILENAME]),
        "--expected-readme-size",
        str(sizes[verifier.README_FILENAME]),
        "--quiet",
    ]
    assert verifier.main(common_args) == 0

    mismatched_args = common_args.copy()
    mismatched_args[mismatched_args.index("--events-md5-reference") + 1] = "0" * 32
    assert verifier.main(mismatched_args) == 1
