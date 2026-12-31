from unittest.mock import Mock

import pytest

from app.sheets import mark_pending, sheet_id


def test_shared_link():
    assert sheet_id("https://docs.google.com/spreadsheets/d/abc-123/edit?usp=sharing") == "abc-123"
    with pytest.raises(ValueError):
        sheet_id("https://example.org/spreadsheets/d/abc")


def test_first_blank_status():
    sheet = Mock()
    sheet.get.return_value = [
        ["company", "website", "status"],
        ["A", "a.com", "done"],
        ["B", "b.com"],
        ["C", "c.com"],
    ]
    assert mark_pending(sheet) == 3
    sheet.update_acell.assert_called_once_with("C3", "pending")


def test_pickup_all_new_rows_only():
    from app.sheets import pickup

    sheet = Mock()
    sheet.get.return_value = [
        ["company", "website", "status"],
        ["A", "a.com", "pending"],
        ["B", "b.com", "done"],
        ["C", "c.com", ""],
        ["D", "d.com"],
        ["E", ""],
    ]
    expected = [("A", "a.com"), ("C", "c.com"), ("D", "d.com")]
    assert pickup(sheet) == expected
    sheet.batch_update.assert_called_once_with([
        {"range": "C4", "values": [["pending"]]},
        {"range": "C5", "values": [["pending"]]},
    ])
    sheet.get.return_value[3:5] = [[*row, "pending"] for row in expected[1:]]
    assert pickup(sheet) == expected
    assert sheet.batch_update.call_count == 1
