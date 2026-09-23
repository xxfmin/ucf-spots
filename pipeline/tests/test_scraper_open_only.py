"""Unit tests for the "Show Open Classes Only" opt-out.

PeopleSoft decides the filter from the hidden companion field, not from the
checkbox's visual state. The checkbox renders unchecked while the hidden
field is blank, and PeopleSoft reads a blank as "open classes only" -- so
every full section is dropped unless the hidden field is explicitly 'N'.
"""

import pytest
from selenium.common.exceptions import JavascriptException

from scraper import (
    OPEN_ONLY_CHECKBOX_ID,
    OPEN_ONLY_HIDDEN_ID,
    disable_open_only,
)


class FakeDriver:
    """Records execute_script calls and replays a scripted return value."""

    def __init__(self, result="N", raises=None):
        self.result = result
        self.raises = raises
        self.calls = []

    def execute_script(self, script, *args):
        self.calls.append((script, args))
        if self.raises:
            raise self.raises
        return self.result


def test_targets_both_checkbox_and_hidden_field():
    """The hidden field is what PeopleSoft reads; the checkbox is cosmetic."""
    driver = FakeDriver()

    assert disable_open_only(driver) is True

    script, args = driver.calls[0]
    assert args == (OPEN_ONLY_CHECKBOX_ID, OPEN_ONLY_HIDDEN_ID)
    assert "hidden.value = 'N'" in script
    assert "cb.checked = false" in script


def test_reports_failure_when_hidden_field_missing():
    """A missing field must not pass silently -- that is the whole bug."""
    driver = FakeDriver(result="no-hidden-field")

    assert disable_open_only(driver) is False


def test_reports_failure_when_value_does_not_stick():
    """PeopleSoft re-renders aggressively; an unstuck value is a real failure."""
    driver = FakeDriver(result="")

    assert disable_open_only(driver) is False


def test_survives_javascript_error():
    """A JS error should degrade to a warning, not abort the whole subject."""
    driver = FakeDriver(raises=JavascriptException("boom"))

    assert disable_open_only(driver) is False


def test_catalog_filter_sets_operator_and_number():
    """The catalog fields are not interactable, so they must be set via JS."""
    from scraper import CATALOG_NBR_ID, CATALOG_OP_ID, apply_catalog_filter

    driver = FakeDriver(result="T|2999")

    assert apply_catalog_filter(driver, "T", "2999") is True

    script, args = driver.calls[0]
    assert args == (CATALOG_OP_ID, CATALOG_NBR_ID, "T", "2999")
    assert "dispatchEvent" in script


def test_catalog_filter_reports_missing_fields():
    """Silently skipping the filter would re-issue the overflowing search."""
    from scraper import apply_catalog_filter

    assert apply_catalog_filter(FakeDriver(result="missing-field"), "T", "2999") is False
    assert apply_catalog_filter(FakeDriver(result="G|3000"), "T", "2999") is False


class FakeSelectDriver:
    """Minimal stand-in exposing a single-select location dropdown."""

    def __init__(self, text=None, raises=None):
        self.text = text
        self.raises = raises

    def find_element(self, by, value):
        if self.raises:
            raise self.raises
        option = type("Opt", (), {"text": self.text, "is_selected": lambda self: True})()
        return type("Sel", (), {
            "tag_name": "select",
            "get_dom_attribute": lambda self, name: None,
            "get_attribute": lambda self, name: None,
            "find_elements": lambda self, by, value: [option],
        })()


def test_main_campus_accepted():
    from scraper import verify_main_campus

    assert verify_main_campus(FakeSelectDriver("Main Campus (Orlando)")) is True


def test_other_campus_rejected():
    """A lost campus filter pulls in Downtown rooms; that must fail loudly."""
    from scraper import verify_main_campus

    assert verify_main_campus(FakeSelectDriver("Downtown")) is False


def test_unreadable_dropdown_rejected():
    from selenium.common.exceptions import StaleElementReferenceException
    from scraper import verify_main_campus

    driver = FakeSelectDriver(raises=StaleElementReferenceException("stale"))
    assert verify_main_campus(driver) is False
