import openpyxl
import pytest

import ingest


def sheet_with_header_at(row, col=2):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.cell(1, 1, "Local government pension scheme funds")
    ws.cell(row, col, "Local Authority")
    ws.cell(row, col + 1, "E code")
    ws.cell(row, col + 2, "Employee contributions")
    ws.cell(row + 1, col, "Barnet")
    ws.cell(row + 1, col + 1, "E5030")
    ws.cell(row + 1, col + 2, 1234)
    return ws


@pytest.mark.parametrize("row", [3, 5, 8])
def test_header_found_wherever_it_moves(row):
    assert ingest.find_header_row(sheet_with_header_at(row)) == row


def test_missing_header_raises():
    wb = openpyxl.Workbook()
    with pytest.raises(ValueError):
        ingest.find_header_row(wb.active)


def test_id_columns_located_by_label():
    ws = sheet_with_header_at(4, col=3)
    assert ingest.find_id_columns(ws, 4, max_col=10) == (3, 4)


def test_only_real_fund_codes_are_read():
    for code in ["E5030", "W1234", "EW001", "E9999", "G008", "G008-1"]:
        assert ingest.ECODE_RE.match(code), code
    for code in ["Total", "E50", "note a", ""]:
        assert not ingest.ECODE_RE.match(code), code
