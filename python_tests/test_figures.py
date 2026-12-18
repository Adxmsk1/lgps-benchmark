from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def con():
    return duckdb.connect(str(ROOT / "lgps.duckdb"), read_only=True)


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


def test_sector_sums_equal_published_totals(con):
    gaps = con.sql("""
        select s.year, s.assets_end, p.assets_end as published
        from fct_sector_year s
        join int_fund_year_pivoted p on p.year = s.year and p.ecode = 'EW001'
        where abs(s.assets_end - p.assets_end) > p.assets_end * 0.001
    """).df()
    assert gaps.empty, gaps


def test_pensioners_overtake_actives_only_in_latest_year(con):
    last = con.sql("select max(year) as y from fct_sector_year").df().y[0]
    rows = con.sql("select year from fct_sector_year where pensioners > contributing_members").df()
    assert rows.year.tolist() == [last]
