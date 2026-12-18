import json
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def con():
    return duckdb.connect(str(ROOT / "lgps.duckdb"), read_only=True)


@pytest.fixture(scope="module")
def figures():
    return json.loads((ROOT / "report" / "key_figures.json").read_text())


def modified_dietz(start, end, flows):
    return (end - start - flows) / (start + 0.5 * flows)


def test_modified_dietz_examples():
    assert modified_dietz(100, 110, 0) == pytest.approx(0.10)
    assert modified_dietz(100, 98, -10) == pytest.approx(8 / 95)


def test_sector_return_matches_independent_calculation(con):
    funds = con.sql("select * from fct_fund_year").df()
    sector = con.sql("select year, implied_net_return from fct_sector_year").df().set_index("year")
    for year, g in funds.groupby("year"):
        expected = modified_dietz(g.assets_start.sum(), g.assets_end.sum(), g.external_flows.sum())
        assert sector.loc[year, "implied_net_return"] == pytest.approx(expected, rel=1e-9)


def test_headline_figures_match_warehouse(con, figures):
    last = con.sql("select * from fct_sector_year order by year desc limit 1").df().iloc[0]
    assert figures["assets_end_last_bn"] == pytest.approx(last.assets_end / 1e6, abs=0.05)
    assert figures["net_member_cash_flow_last_bn"] == pytest.approx(last.net_member_cash_flow / 1e6, abs=0.005)
    assert figures["funds_negative_last"] == last.funds_cash_flow_negative
    assert figures["funds_last"] == last.funds


def test_sector_sums_equal_published_totals(con):
    gaps = con.sql("""
        select s.year, s.assets_end, p.assets_end as published
        from fct_sector_year s
        join int_fund_year_pivoted p on p.year = s.year and p.ecode = 'EW001'
        where abs(s.assets_end - p.assets_end) > p.assets_end * 0.001
    """).df()
    assert gaps.empty, gaps


def test_pensioners_overtake_actives_only_in_latest_year(con, figures):
    rows = con.sql("select year from fct_sector_year where pensioners > contributing_members").df()
    assert rows.year.tolist() == [figures["last_year"]]
