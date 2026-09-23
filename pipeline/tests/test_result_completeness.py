"""Tests for verifying a results page against PeopleSoft's own section count.

Every results page states "N class section(s) found". A page that renders
fewer section rows than it claims is a partial result -- the failure mode
that silently reduced DIG from 88 sections to 4 while the search reported
success.
"""

from parsers import count_rendered_sections, count_reported_sections


ROW = '<tr id="trSSR_CLSRCH_MTG1${g}_row{n}"><td>x</td></tr>'


def _page(reported, rows):
    body = "".join(ROW.format(g=i // 3, n=i % 3) for i in range(rows))
    return f"<html><span>{reported} class section(s) found</span><table>{body}</table></html>"


def test_reads_the_reported_count():
    assert count_reported_sections(_page(43, 43)) == 43


def test_reported_count_absent_returns_none():
    """No count means the page is not a results page; callers must not guess."""
    assert count_reported_sections("<html>No classes found</html>") is None


def test_counts_rendered_rows():
    assert count_rendered_sections(_page(43, 43)) == 43


def test_duplicate_row_ids_are_not_double_counted():
    html = _page(1, 1)
    assert count_rendered_sections(html + html) == 1


def test_partial_page_is_detectable():
    """The DIG case: page claims 88, renders 4."""
    html = _page(88, 4)
    assert count_reported_sections(html) == 88
    assert count_rendered_sections(html) == 4
