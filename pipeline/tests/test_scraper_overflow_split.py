"""Tests for narrowing a subject that exceeds PeopleSoft's 300-class cap.

Escalation is two-stage: a blank-career search that overflows is split into
career levels, and any career that still overflows is split into
catalog-number ranges. Buckets that succeed must survive a sibling bucket
that does not -- dropping the whole subject is how ACG vanished.
"""

import pytest

import scraper
from scraper import (
    NO_RESULTS_SENTINEL,
    OVERFLOW_SENTINEL,
    scrape_subject_with_retry,
)
from parsers import Course, Location, Section, TimeSlot


def _course(number, room="BA1 101"):
    section = Section(
        time=TimeSlot(start="10:00AM", end="10:50AM"),
        location=Location(building=room.split()[0], room=room.split()[1]),
        days=["Mo"], start_date="2026-08-24", end_date="2026-12-10",
    )
    return Course(number=number, title=number, sections=[section])


@pytest.fixture(autouse=True)
def no_backoff_sleep(monkeypatch):
    monkeypatch.setattr(scraper.time, "sleep", lambda _s: None)


def _wire(monkeypatch, responses, parsed):
    """Route (career, catalog) -> sentinel/html, and html -> parsed courses."""
    seen = []

    def fake_search(driver, code, career="", debug=False, term_code="SP26", catalog=None):
        seen.append((career, catalog))
        return responses.get((career, catalog), OVERFLOW_SENTINEL)

    monkeypatch.setattr(scraper, "search_subject", fake_search)
    monkeypatch.setattr(scraper, "scrape_search_results", lambda html: parsed.get(html, []))
    return seen


def test_blank_overflow_escalates_to_career_then_catalog(monkeypatch):
    """ACG's shape: blank and UGRD both overflow, catalog ranges rescue it."""
    responses = {
        ("", None): OVERFLOW_SENTINEL,
        ("UGRD", None): OVERFLOW_SENTINEL,
        ("UGRD", ("T", "2999")): "lower",
        ("UGRD", ("G", "3000")): "upper",
        ("GRAD", None): "grad",
        ("MED", None): NO_RESULTS_SENTINEL,
        ("OTHR", None): NO_RESULTS_SENTINEL,
    }
    parsed = {
        "lower": [_course("ACG 2021")],
        "upper": [_course("ACG 3131")],
        "grad": [_course("ACG 6305")],
    }
    seen = _wire(monkeypatch, responses, parsed)

    courses = scrape_subject_with_retry(None, "ACG", debug=False)

    assert sorted(c.number for c in courses) == ["ACG 2021", "ACG 3131", "ACG 6305"]
    assert ("UGRD", ("T", "2999")) in seen and ("UGRD", ("G", "3000")) in seen


def test_partial_catalog_success_is_kept(monkeypatch):
    """One range still over the cap must not discard the range that worked."""
    responses = {
        ("", None): OVERFLOW_SENTINEL,
        ("UGRD", None): OVERFLOW_SENTINEL,
        ("UGRD", ("T", "2999")): OVERFLOW_SENTINEL,
        ("UGRD", ("G", "3000")): "upper",
        ("GRAD", None): NO_RESULTS_SENTINEL,
        ("MED", None): NO_RESULTS_SENTINEL,
        ("OTHR", None): NO_RESULTS_SENTINEL,
    }
    _wire(monkeypatch, responses, {"upper": [_course("ACG 3131")]})

    courses = scrape_subject_with_retry(None, "ACG", debug=False)

    assert [c.number for c in courses] == ["ACG 3131"]


def test_no_split_when_blank_search_succeeds(monkeypatch):
    """The common case must stay a single search."""
    seen = _wire(monkeypatch, {("", None): "all"}, {"all": [_course("ADV 3008")]})

    courses = scrape_subject_with_retry(None, "ADV", debug=False)

    assert [c.number for c in courses] == ["ADV 3008"]
    assert seen == [("", None)]


def test_duplicate_sections_across_buckets_are_not_doubled(monkeypatch):
    """A course on a split boundary can appear twice; sections must not."""
    dup = _course("ACG 2021")
    responses = {
        ("", None): OVERFLOW_SENTINEL,
        ("UGRD", None): "a",
        ("GRAD", None): "b",
        ("MED", None): NO_RESULTS_SENTINEL,
        ("OTHR", None): NO_RESULTS_SENTINEL,
    }
    _wire(monkeypatch, responses, {"a": [dup], "b": [_course("ACG 2021")]})

    courses = scrape_subject_with_retry(None, "ACG", debug=False)

    assert len(courses) == 1
    assert len(courses[0].sections) == 1


def test_total_failure_is_distinct_from_an_empty_subject(monkeypatch):
    """None means "failed", [] means "no classes" -- conflating them hid 20
    silently-dropped subjects behind a run that reported zero failures."""
    _wire(monkeypatch, {}, {})  # everything overflows, no catalog rescue

    assert scrape_subject_with_retry(None, "XXX", debug=False) is None


def test_legitimately_empty_subject_returns_empty_list(monkeypatch):
    """A subject PeopleSoft says has no classes is a success, not a failure."""
    _wire(monkeypatch, {("", None): NO_RESULTS_SENTINEL}, {})

    assert scrape_subject_with_retry(None, "ADE", debug=False) == []


def test_blank_overflow_never_catalog_splits_before_career_split(monkeypatch):
    """PSY's failure: a partial catalog split on the blank pass hid the overflow.

    Splitting the blank search by catalog number first found two courses,
    which made the subject look handled and skipped the career split -- so
    the 3000+ bucket stayed over the cap and PSY came back nearly empty.
    Career must be the first axis.
    """
    responses = {
        ("", None): OVERFLOW_SENTINEL,
        ("UGRD", None): "ugrd",
        ("GRAD", None): "grad",
        ("MED", None): NO_RESULTS_SENTINEL,
        ("OTHR", None): NO_RESULTS_SENTINEL,
    }
    parsed = {"ugrd": [_course("PSY 2012"), _course("PSY 3204")], "grad": [_course("PSY 6217")]}
    seen = _wire(monkeypatch, responses, parsed)

    courses = scrape_subject_with_retry(None, "PSY", debug=False)

    assert sorted(c.number for c in courses) == ["PSY 2012", "PSY 3204", "PSY 6217"]
    assert ("", ("T", "2999")) not in seen, "blank pass must not catalog-split"
    assert ("UGRD", None) in seen
