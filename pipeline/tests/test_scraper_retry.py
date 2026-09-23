"""Unit tests for _search_single_career_with_retry's sentinel handling.

A results-wait timeout and PeopleSoft's "narrow your search" message are
different failures that used to share OVERFLOW_SENTINEL. A timeout is
transient and must be retried; an overflow is not, because the result set
will not shrink on its own.
"""

import pytest

import scraper
from scraper import (
    NO_RESULTS_SENTINEL,
    OVERFLOW_SENTINEL,
    TIMEOUT_SENTINEL,
    _search_single_career_with_retry,
)


@pytest.fixture(autouse=True)
def no_backoff_sleep(monkeypatch):
    """Retries use exponential backoff; don't pay it in unit tests."""
    monkeypatch.setattr(scraper.time, "sleep", lambda _s: None)


def _stub_search(monkeypatch, results):
    """Make search_subject return each value in `results` on successive calls."""
    calls = []

    def fake_search(driver, code, career="", debug=False, term_code="SP26", catalog=None):
        calls.append(career)
        return results[min(len(calls) - 1, len(results) - 1)]

    monkeypatch.setattr(scraper, "search_subject", fake_search)
    return calls


def test_timeout_is_retried_and_recovers(monkeypatch):
    """A transient timeout must not end the search: a later attempt wins."""
    calls = _stub_search(monkeypatch, [TIMEOUT_SENTINEL, "<html>results</html>"])

    result = _search_single_career_with_retry(None, "ACG", "", debug=False)

    assert result == "<html>results</html>"
    assert len(calls) == 2


def test_persistent_timeout_falls_back_to_overflow(monkeypatch):
    """Exhausted timeout retries report overflow so the caller narrows down.

    Each timeout costs RESULTS_WAIT_TIMEOUT seconds, so the budget is
    TIMEOUT_MAX_RETRIES rather than the full MAX_RETRIES.
    """
    calls = _stub_search(monkeypatch, [TIMEOUT_SENTINEL])

    result = _search_single_career_with_retry(None, "EEL", "", debug=False)

    assert result == OVERFLOW_SENTINEL
    assert len(calls) == scraper.TIMEOUT_MAX_RETRIES + 1


def test_explicit_overflow_is_not_retried(monkeypatch):
    """PeopleSoft's cap message is final -- retrying only wastes a minute."""
    calls = _stub_search(monkeypatch, [OVERFLOW_SENTINEL])

    result = _search_single_career_with_retry(None, "PHY", "", debug=False)

    assert result == OVERFLOW_SENTINEL
    assert len(calls) == 1


def test_no_results_is_not_retried(monkeypatch):
    """An empty subject is a legitimate answer, not a failure."""
    calls = _stub_search(monkeypatch, [NO_RESULTS_SENTINEL])

    result = _search_single_career_with_retry(None, "ADE", "", debug=False)

    assert result == NO_RESULTS_SENTINEL
    assert len(calls) == 1
