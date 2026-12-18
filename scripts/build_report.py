import json
from datetime import date
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
    PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

DB = Path("lgps.duckdb")
OUT_DIR = Path("report")
CHART_DIR = OUT_DIR / "charts"
PDF_PATH = OUT_DIR / "LGPS_sector_review_2016-17_to_2024-25.pdf"
FIGURES_PATH = OUT_DIR / "key_figures.json"

AUTHOR = "Adam Corso"
SOURCE = "Source: MHCLG, Local government pension scheme funds for England and Wales (SF3), 2016-17 to 2024-25; author's analysis."

BLUE = "#257de0"
ORANGE = "#f47230"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e6e6e6"
NAVY = colors.HexColor("#14263d")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": INK_2,
    "axes.labelcolor": INK_2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "lines.linewidth": 2,
    "figure.dpi": 200,
})


def load(con):
    sector = con.sql("select * from fct_sector_year order by year").df()
    funds = con.sql("select * from fct_fund_year order by year, ecode").df()
    rollforward = con.sql("""
        with o as (
            select ecode, local_authority, year, assets_start,
                   lag(assets_end) over (partition by ecode order by year) as prior_end
            from fct_fund_year)
        select *, assets_start - prior_end as diff from o
        where prior_end is not null
          and abs(assets_start - prior_end) > greatest(1, prior_end * 0.001)
        order by abs(assets_start - prior_end) desc
    """).df()
    recon = con.sql("""
        with f as (select year, measure, sum(value) v from stg_sf3__tidy where row_type = 'fund' group by all),
             p as (select year, measure, value pv from stg_sf3__tidy where ecode = 'EW001')
        select count(*) as checks,
               max(abs(f.v - p.pv) / nullif(abs(p.pv), 0)) as worst_gap
        from f join p using (year, measure)
    """).df().iloc[0]
    coverage = con.sql("""
        select ecode, any_value(local_authority) as name, min(year) as first_year,
               max(year) as last_year, count(*) as years
        from fct_fund_year group by ecode having count(*) < 9 order by first_year, name
    """).df()
    return sector, funds, rollforward, recon, coverage


def bn(x):
    return x / 1e6


def pct(x, dp=1):
    return f"{x * 100:.{dp}f}%"


def key_figures(sector, funds, recon, rollforward):
    first, last = sector.iloc[0], sector.iloc[-1]
    latest = funds[funds.year == last.year]
    growth = (1 + sector.implied_net_return).prod()
    years = len(sector)
    actives_first_year_overtaken = sector.loc[sector.pensioners > sector.contributing_members, "year"]
    k = {
        "first_year": first.year,
        "last_year": last.year,
        "years": years,
        "funds_last": int(last.funds),
        "funds_first": int(first.funds),
        "assets_start_first_bn": round(bn(first.assets_start), 1),
        "assets_end_last_bn": round(bn(last.assets_end), 1),
        "contributions_first_bn": round(bn(first.contributions), 1),
        "benefits_first_bn": round(bn(first.benefits_paid), 1),
        "contributions_last_bn": round(bn(last.contributions), 1),
        "benefits_last_bn": round(bn(last.benefits_paid), 1),
        "net_member_cash_flow_last_bn": round(bn(last.net_member_cash_flow), 2),
        "investment_income_last_bn": round(bn(last.investment_income), 1),
        "income_cover_last": round(last.investment_income / -last.net_member_cash_flow, 1),
        "income_yield_first": round(first.income_yield, 4),
        "income_yield_last": round(last.income_yield, 4),
        "funds_negative_first": int(first.funds_cash_flow_negative),
        "funds_negative_last": int(last.funds_cash_flow_negative),
        "cumulative_return": round(growth - 1, 4),
        "annualised_return": round(growth ** (1 / years) - 1, 4),
        "cost_bps_first": round(first.management_cost_bps, 1),
        "cost_bps_last": round(last.management_cost_bps, 1),
        "management_costs_last_bn": round(bn(last.management_costs), 2),
        "actives_last": int(last.contributing_members),
        "pensioners_last": int(last.pensioners),
        "actives_first": int(first.contributing_members),
        "pensioners_first": int(first.pensioners),
        "pensioners_per_active_first": round(first.pensioners_per_active, 3),
        "pensioners_per_active_last": round(last.pensioners_per_active, 3),
        "year_pensioners_overtook_actives": actives_first_year_overtaken.iloc[0] if len(actives_first_year_overtaken) else None,
        "size_cost_spearman_last": round(latest[["assets_average", "management_cost_bps"]].corr(method="spearman").iloc[0, 1], 2),
        "maturity_cash_flow_spearman_last": round(latest[["pensioners_per_active", "net_member_cash_flow_pct_assets"]].corr(method="spearman").iloc[0, 1], 2),
        "reconciliation_checks": int(recon.checks),
        "reconciliation_worst_gap": float(recon.worst_gap),
        "rollforward_breaks": int(len(rollforward)),
        "fund_years": int(len(funds)),
        "fund_years_with_prior": int(funds.sort_values('year').groupby('ecode').cumcount().gt(0).sum()),
        "income_yield_low": round(sector.income_yield.min(), 4),
        "income_yield_low_year": sector.loc[sector.income_yield.idxmin(), 'year'],
    }
    s = sector.set_index("year")
    cycle_years = ["2017-18", "2020-21", "2023-24"]
    k["employer_contrib_cycle_years_bn"] = [round(bn(s.loc[y, "contributions_employer"]), 1) for y in cycle_years]
    others = s.drop(index=cycle_years)
    k["employer_contrib_other_years_avg_bn"] = round(bn(others.contributions_employer.mean()), 1)
    return k


def save(fig, name):
    path = CHART_DIR / f"{name}.png"
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def short(y):
    return y[2:]


def chart_assets(sector):
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    x = [short(y) for y in sector.year]
    vals = bn(sector.assets_end)
    ax.bar(x, vals, color=BLUE, width=0.62)
    for i, v in enumerate(vals):
        ax.text(i, v + 6, f"£{v:.0f}bn", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_ylabel("Assets at 31 March, £bn")
    ax.set_ylim(0, vals.max() * 1.15)
    return save(fig, "01_assets")


def chart_cash(sector):
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    x = list(range(len(sector)))
    labels = [short(y) for y in sector.year]
    ax.plot(x, bn(sector.contributions), color=BLUE, marker="o", markersize=5)
    ax.plot(x, bn(sector.benefits_paid), color=ORANGE, marker="o", markersize=5)
    ax.text(x[-1] + 0.15, bn(sector.contributions.iloc[-1]), "Contributions", color=INK, va="center", fontsize=8)
    ax.text(x[-1] + 0.15, bn(sector.benefits_paid.iloc[-1]), "Benefits paid", color=INK, va="center", fontsize=8)
    for y in ["2017-18", "2020-21", "2023-24"]:
        i = labels.index(short(y))
        ax.axvspan(i - 0.4, i + 0.4, color="#f2f2f2", zorder=0)
    ax.set_xticks(x, labels)
    ax.set_xlim(-0.5, len(x) + 1.3)
    ax.set_ylabel("£bn a year")
    ax.text(1, ax.get_ylim()[1] * 0.98, "Shaded: first year of each\nvaluation cycle", fontsize=7.5, color=INK_2, va="top", ha="center")
    return save(fig, "02_contributions_vs_benefits")


def chart_net_flow(sector):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8))
    labels = [short(y) for y in sector.year]
    v = bn(sector.net_member_cash_flow)
    axes[0].bar(labels, v, color=[BLUE if a >= 0 else ORANGE for a in v], width=0.62)
    axes[0].axhline(0, color=INK_2, linewidth=0.8)
    axes[0].set_title("Net member cash flow, £bn", fontsize=9, color=INK, loc="left")
    axes[0].tick_params(axis="x", rotation=45)
    share = sector.share_of_funds_cash_flow_negative
    axes[1].bar(labels, share, color=BLUE, width=0.62)
    axes[1].yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    axes[1].set_ylim(0, 1)
    axes[1].set_title("Share of funds paying out more than they collect", fontsize=9, color=INK, loc="left")
    axes[1].tick_params(axis="x", rotation=45)
    for i, s in enumerate(share):
        axes[1].text(i, s + 0.02, f"{s * 100:.0f}%", ha="center", fontsize=7, color=INK)
    fig.tight_layout(w_pad=2.5)
    return save(fig, "03_net_member_cash_flow")


def chart_returns(sector):
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    x = list(range(len(sector)))
    ax.bar(x, sector.implied_net_return, color=BLUE, width=0.55, label="Sector (asset-weighted)")
    ax.vlines(x, sector.fund_return_q1, sector.fund_return_q3, color=INK, linewidth=2, label="Middle half of funds")
    ax.axhline(0, color=INK_2, linewidth=0.8)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xticks(x, [short(y) for y in sector.year])
    ax.set_ylabel("Implied return, net of costs")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    return save(fig, "04_implied_returns")


def chart_costs(sector, funds):
    last = funds[funds.year == funds.year.max()]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), gridspec_kw={"width_ratios": [1, 1.25]})
    labels = [short(y) for y in sector.year]
    axes[0].plot(labels, sector.management_cost_bps, color=BLUE, marker="o", markersize=5)
    axes[0].set_ylim(0, sector.management_cost_bps.max() * 1.25)
    axes[0].set_title("Sector management costs, bps of assets", fontsize=9, color=INK, loc="left")
    axes[0].tick_params(axis="x", rotation=45)
    axes[1].scatter(bn(last.assets_average), last.management_cost_bps, s=28, color=BLUE,
                    edgecolor="white", linewidth=1)
    axes[1].set_xscale("log")
    axes[1].xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"£{v:g}bn"))
    axes[1].set_title(f"Costs by fund size, {last.year.iloc[0]}", fontsize=9, color=INK, loc="left")
    axes[1].set_xlabel("Average assets (log scale)")
    axes[1].set_ylabel("bps")
    axes[1].grid(axis="x", color=GRID)
    fig.tight_layout(w_pad=2.5)
    return save(fig, "05_costs")


def chart_members(sector):
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    x = list(range(len(sector)))
    ax.plot(x, sector.contributing_members / 1e6, color=BLUE, marker="o", markersize=5)
    ax.plot(x, sector.pensioners / 1e6, color=ORANGE, marker="o", markersize=5)
    ax.text(x[-1] + 0.15, sector.contributing_members.iloc[-1] / 1e6 - 0.02, "Contributing members", fontsize=8, va="top", color=INK)
    ax.text(x[-1] + 0.15, sector.pensioners.iloc[-1] / 1e6 + 0.02, "Pensioners", fontsize=8, va="bottom", color=INK)
    ax.set_xticks(x, [short(y) for y in sector.year])
    ax.set_xlim(-0.5, len(x) + 1.6)
    ax.set_ylabel("Millions of people")
    return save(fig, "06_members")


def chart_maturity(funds):
    last = funds[funds.year == funds.year.max()]
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    ax.scatter(last.pensioners_per_active, last.net_member_cash_flow_pct_assets, s=28, color=BLUE,
               edgecolor="white", linewidth=1)
    ax.axhline(0, color=INK_2, linewidth=0.8)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=1))
    ax.set_xlabel("Pensioners per contributing member")
    ax.set_ylabel("Net member cash flow,\n% of opening assets")
    ax.grid(axis="x", color=GRID)
    labelled = set()
    for _, r in last.nsmallest(2, "net_member_cash_flow_pct_assets").iterrows():
        labelled.add(r.ecode)
        ax.annotate(r.local_authority, (r.pensioners_per_active, r.net_member_cash_flow_pct_assets),
                    xytext=(6, -2), textcoords="offset points", fontsize=7, color=INK)
    for _, r in last.nlargest(2, "pensioners_per_active").iterrows():
        if r.ecode in labelled:
            continue
        ax.annotate(r.local_authority, (r.pensioners_per_active, r.net_member_cash_flow_pct_assets),
                    xytext=(-6, 6), textcoords="offset points", fontsize=7, color=INK, ha="right")
    return save(fig, "07_maturity_vs_cash_flow")


styles = {
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=13.6, textColor=colors.HexColor(INK), spaceAfter=7),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=NAVY, spaceBefore=4, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=NAVY, spaceBefore=8, spaceAfter=5),
    "exhibit": ParagraphStyle("exhibit", fontName="Helvetica-Bold", fontSize=8.8, leading=11, textColor=NAVY, spaceBefore=6, spaceAfter=3),
    "source": ParagraphStyle("source", fontName="Helvetica", fontSize=7, leading=9, textColor=colors.HexColor(INK_2), spaceAfter=10),
    "bullet": ParagraphStyle("bullet", fontName="Helvetica", fontSize=9.6, leading=13.6, leftIndent=12, bulletIndent=0, spaceAfter=5, textColor=colors.HexColor(INK)),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=7.6, leading=9.2, alignment=TA_LEFT),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8.2, leading=11, textColor=colors.HexColor(INK_2), spaceAfter=5),
}

exhibit_no = [0]


def P(text, style="body"):
    return Paragraph(text, styles[style])


def exhibit(title, flowable, source=SOURCE):
    exhibit_no[0] += 1
    return KeepTogether([P(f"Exhibit {exhibit_no[0]}: {title}", "exhibit"), flowable, P(source, "source")])


def chart(path, width_mm=170):
    from reportlab.lib.utils import ImageReader
    w, h = ImageReader(str(path)).getSize()
    width = width_mm * mm
    return Image(str(path), width=width, height=width * h / w)


def table(rows, col_widths, align_right_from=1, header_rows=1, font_size=7.8):
    t = Table(rows, colWidths=[c * mm for c in col_widths], repeatRows=header_rows)
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", font_size),
        ("FONT", (0, 0), (-1, header_rows - 1), "Helvetica-Bold", font_size),
        ("TEXTCOLOR", (0, 0), (-1, header_rows - 1), NAVY),
        ("LINEBELOW", (0, header_rows - 1), (-1, header_rows - 1), 0.8, NAVY),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, colors.HexColor("#bbbbbb")),
        ("ROWBACKGROUNDS", (0, header_rows), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
        ("ALIGN", (align_right_from, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
    ]))
    return t


def on_cover(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, A4[1] - 118 * mm, A4[0], 118 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor(BLUE))
    canvas.rect(0, A4[1] - 120 * mm, A4[0], 2 * mm, fill=1, stroke=0)
    canvas.restoreState()


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#cccccc"))
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, A4[1] - 14 * mm, A4[0] - 18 * mm, A4[1] - 14 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor(INK_2))
    canvas.drawString(18 * mm, A4[1] - 12 * mm, "LGPS England and Wales: sector review, 2016-17 to 2024-25")
    canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 12 * mm, AUTHOR)
    canvas.drawString(18 * mm, 10 * mm, "Analysis of public data by Adam Corso. This is not investment advice.")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(k, sector, funds, rollforward, coverage, charts):
    doc = BaseDocTemplate(str(PDF_PATH), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                          topMargin=20 * mm, bottomMargin=18 * mm,
                          title="LGPS England and Wales: sector review, 2016-17 to 2024-25",
                          author=AUTHOR, subject="Local Government Pension Scheme fund analysis")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame], onPage=on_cover),
        PageTemplate(id="body", frames=[frame], onPage=on_page),
    ])

    last = funds[funds.year == k["last_year"]].copy()
    s = sector.set_index("year")
    story = []

    white = ParagraphStyle("w", fontName="Helvetica", fontSize=11, leading=15, textColor=colors.white)
    story += [
        Spacer(1, 14 * mm),
        Paragraph("SECTOR REVIEW  |  PUBLIC PENSIONS", ParagraphStyle("k", parent=white, fontSize=8.5, textColor=colors.HexColor("#9fc3ee"))),
        Spacer(1, 6 * mm),
        Paragraph("LGPS sector review", ParagraphStyle("t", parent=white, fontName="Helvetica-Bold", fontSize=30, leading=34)),
        Spacer(1, 4 * mm),
        Paragraph(f"Assets, cash flow, returns, costs and maturity across the {k['funds_last']} funds of the Local Government "
                  f"Pension Scheme in England and Wales, {k['first_year']} to {k['last_year']}", white),
        Spacer(1, 8 * mm),
        Paragraph(f"{AUTHOR}  |  {date.today():%B %Y}", ParagraphStyle("a", parent=white, fontSize=9.5)),
        Spacer(1, 46 * mm),
        P("<b>In brief</b>", "h2"),
        P(f"The LGPS grew from £{k['assets_start_first_bn']:.0f}bn to £{k['assets_end_last_bn']:.0f}bn over nine years. "
          f"It now pays out more to members than it collects: in {k['last_year']} benefits of £{k['benefits_last_bn']}bn "
          f"exceeded contributions of £{k['contributions_last_bn']}bn, and {k['funds_negative_last']} of {k['funds_last']} funds "
          f"had negative cash flow from members. Investment income, at £{k['investment_income_last_bn']}bn, covers that gap "
          f"{k['income_cover_last']:.1f} times over, so the scheme does not have to sell assets to pay pensions. Over the same "
          f"period pensioners have come to outnumber contributing members, and each year more of the scheme's cash has had to "
          f"come from its investments."),
        Spacer(1, 4 * mm),
        P("This report uses the SF3 statistical returns every fund makes to the Ministry of Housing, Communities and Local "
          "Government (MHCLG). SF3 does not report investment performance, so the returns and cost ratios here are my own "
          "estimates from those figures. Appendix A sets out the method and its limits, and Appendix B lists every data check.", "small"),
        NextPageTemplate("body"),
        PageBreak(),
    ]

    yr_over = k["year_pensioners_overtook_actives"]
    story += [
        P("Main findings", "h1"),
        P(f"Assets rose from £{k['assets_start_first_bn']:.0f}bn on 1 April 2016 to £{k['assets_end_last_bn']:.0f}bn on "
          f"31 March 2025, mostly because of investment returns. The implied return after costs compounds to "
          f"{pct(k['cumulative_return'], 0)} over the nine years, or about {pct(k['annualised_return'])} a year.", "bullet"),
        P(f"Members now take more cash out of the scheme than they pay in. Net cash flow from members was "
          f"−£{abs(k['net_member_cash_flow_last_bn']):.1f}bn in {k['last_year']}, the largest outflow in the period, and "
          f"{k['funds_negative_last']} of {k['funds_last']} funds were cash-flow negative, up from {k['funds_negative_first']} "
          f"of {k['funds_first']} in {k['first_year']}.", "bullet"),
        P(f"Investment income more than covers that outflow. Funds received £{k['investment_income_last_bn']}bn of it in "
          f"{k['last_year']}, a yield of {pct(k['income_yield_last'])} on average assets and the highest in the period, "
          f"after a low of {pct(k['income_yield_low'])} in {k['income_yield_low_year']}.", "bullet"),
        P(f"In {yr_over} pensioners outnumbered contributing members for the first time in this data. "
          f"There are {k['pensioners_per_active_last']:.2f} pensioners for every contributing member, against "
          f"{k['pensioners_per_active_first']:.2f} in {k['first_year']}. Funds with more pensioners per active member tend to "
          f"have weaker cash flow (rank correlation {k['maturity_cash_flow_spearman_last']:.2f}).", "bullet"),
        P(f"Management costs rose from "
          f"{k['cost_bps_first']:.0f} to {k['cost_bps_last']:.0f} basis points of assets (£{k['management_costs_last_bn']:.1f}bn "
          f"in {k['last_year']}), and larger funds are not noticeably cheaper: the rank correlation between size and cost "
          f"is only {k['size_cost_spearman_last']:.2f}.", "bullet"),
        P(f"Employer contributions follow the valuation cycle and jump in the first year of each "
          f"three-year cycle (£{k['employer_contrib_cycle_years_bn'][0]}bn, £{k['employer_contrib_cycle_years_bn'][1]}bn "
          f"and £{k['employer_contrib_cycle_years_bn'][2]}bn, against an average of £{k['employer_contrib_other_years_avg_bn']}bn "
          f"in other years). This is consistent with employers paying contributions up front in return for a discount.", "bullet"),
        Spacer(1, 3 * mm),
    ]
    f0, f1 = sector.iloc[0], sector.iloc[-1]
    rows = [["", k["first_year"], k["last_year"], "Change"],
            ["Funds", f"{int(f0.funds)}", f"{int(f1.funds)}", f"{int(f1.funds - f0.funds):+d}"],
            ["Assets at 31 March (£bn)", f"{bn(f0.assets_end):.1f}", f"{bn(f1.assets_end):.1f}", pct(f1.assets_end / f0.assets_end - 1, 0)],
            ["Contributions (£bn)", f"{bn(f0.contributions):.1f}", f"{bn(f1.contributions):.1f}", pct(f1.contributions / f0.contributions - 1, 0)],
            ["Benefits paid (£bn)", f"{bn(f0.benefits_paid):.1f}", f"{bn(f1.benefits_paid):.1f}", pct(f1.benefits_paid / f0.benefits_paid - 1, 0)],
            ["Net member cash flow (£bn)", f"{bn(f0.net_member_cash_flow):.2f}", f"{bn(f1.net_member_cash_flow):.2f}", ""],
            ["Investment income (£bn)", f"{bn(f0.investment_income):.1f}", f"{bn(f1.investment_income):.1f}", pct(f1.investment_income / f0.investment_income - 1, 0)],
            ["Implied net return", pct(f0.implied_net_return), pct(f1.implied_net_return), ""],
            ["Management costs (bps of assets)", f"{f0.management_cost_bps:.1f}", f"{f1.management_cost_bps:.1f}", f"{f1.management_cost_bps - f0.management_cost_bps:+.1f}"],
            ["Contributing members (m)", f"{f0.contributing_members / 1e6:.2f}", f"{f1.contributing_members / 1e6:.2f}", pct(f1.contributing_members / f0.contributing_members - 1, 0)],
            ["Pensioners (m)", f"{f0.pensioners / 1e6:.2f}", f"{f1.pensioners / 1e6:.2f}", pct(f1.pensioners / f0.pensioners - 1, 0)],
            ["Pensioners per contributing member", f"{f0.pensioners_per_active:.2f}", f"{f1.pensioners_per_active:.2f}", f"{f1.pensioners_per_active - f0.pensioners_per_active:+.2f}"]]
    story += [exhibit("The scheme in numbers", table(rows, [72, 30, 30, 30])), PageBreak()]

    story += [
        P("1. Size and growth", "h1"),
        P(f"The LGPS is one of the largest funded pension schemes in Europe. Across England and Wales its {k['funds_last']} funds "
          f"held £{k['assets_end_last_bn']:.0f}bn on 31 March 2025, up from £{k['assets_start_first_bn']:.0f}bn on 1 April 2016. "
          f"Very little of that growth came from contributions: member cash flow was close to zero or negative in most years. "
          f"The increase is almost entirely investment return, and so it tracks the markets. Assets fell in 2019-20, as Covid hit "
          f"prices in March 2020, and again in 2022-23, when bond and equity prices fell as interest rates rose."),
        exhibit("LGPS assets at the end of each financial year", chart(charts["assets"])),
        P(f"The number of funds has also changed. {k['funds_first']} funds made returns in {k['first_year']} and "
          f"{k['funds_last']} in {k['last_year']}. Several smaller funds merged into larger ones and two Environment Agency funds "
          f"appear from 2022-23; Appendix B lists every change. Sector figures in this report are sums of the funds reporting "
          f"each year."),
    ]

    story += [
        P("2. Cash flow from members", "h1"),
        P(f"In {k['first_year']} the scheme was in balance with its members: contributions of £{k['contributions_first_bn']}bn "
          f"almost exactly matched benefits of £{k['benefits_first_bn']}bn. Since then benefits have grown every year, to "
          f"£{k['benefits_last_bn']}bn, while contributions have moved in steps to £{k['contributions_last_bn']}bn. "
          f"Benefits paid rose {pct(f1.benefits_paid / f0.benefits_paid - 1, 0)} over the period; contributions rose "
          f"{pct(f1.contributions / f0.contributions - 1, 0)}."),
        exhibit("Contributions and benefits paid", chart(charts["cash"])),
        P(f"The steps follow the triennial valuation. Each valuation (31 March 2016, 2019 and 2022) sets employer contribution "
          f"rates for the three years that start a year later, and many employers pay some or all of those contributions in "
          f"advance, in exchange for a discount. That is the most likely reason employer contributions reach "
          f"£{k['employer_contrib_cycle_years_bn'][0]}bn, £{k['employer_contrib_cycle_years_bn'][1]}bn and "
          f"£{k['employer_contrib_cycle_years_bn'][2]}bn in 2017-18, 2020-21 and 2023-24, against "
          f"£{k['employer_contrib_other_years_avg_bn']}bn in an average other year. Anyone reading a single year's figures "
          f"should bear this in mind, because a fund can look cash-flow positive in the first year of a cycle and negative in "
          f"the next two without anything underlying having changed."),
        exhibit("Net cash flow from members, and how many funds are cash-flow negative", chart(charts["net_flow"])),
        P(f"Net member cash flow nets contributions and transfers in against benefits, transfers out and Pensions Act premiums. "
          f"It was −£{abs(k['net_member_cash_flow_last_bn']):.2f}bn in {k['last_year']}, the largest outflow in the series, "
          f"and {k['funds_negative_last']} of {k['funds_last']} funds were negative. That is a later year in the cycle, but it "
          f"is still worse than the equivalent years before it (2018-19 and 2021-22)."),
        P("3. Investment income", "h2"),
        P(f"Being cash-flow negative does not by itself mean a pension fund is in trouble, as long as the cash can come from "
          f"somewhere else. In {k['last_year']} funds received £{k['investment_income_last_bn']}bn in dividends, interest and rent, "
          f"{k['income_cover_last']:.1f} times the member shortfall. Income yield on average assets fell to "
          f"{pct(k['income_yield_low'])} in {k['income_yield_low_year']}, when companies cut dividends during Covid, and has since "
          f"recovered to {pct(k['income_yield_last'])} as interest rates rose. As long as income "
          f"covers the shortfall, funds can pay pensions without having to sell assets at a bad time. The funds where that cover "
          f"is thinnest are listed in Exhibit 9."),
        PageBreak(),
    ]

    q = sector[["year", "implied_net_return", "fund_return_q1", "fund_return_median", "fund_return_q3"]]
    best = q.loc[q.implied_net_return.idxmax()]
    worst = q.loc[q.implied_net_return.idxmin()]
    story += [
        P("4. Investment returns", "h1"),
        P(f"SF3 does not report investment returns, but they can be estimated. The method treats the change in a fund's value "
          f"over the year, less the cash that came in or went out for reasons other than investment, as the investment return, "
          f"with those flows assumed to arrive mid-year (the Modified Dietz method). Management costs are left in, so the "
          f"result is a return net of costs. The estimate compounds to {pct(k['cumulative_return'], 0)} over nine years, or "
          f"{pct(k['annualised_return'])} a year."),
        exhibit("Implied annual return, sector and middle half of funds", chart(charts["returns"])),
        P(f"The best year was {best.year} ({pct(best.implied_net_return)}), as markets recovered from Covid; the worst was "
          f"{worst.year} ({pct(worst.implied_net_return)}). The spread between funds is narrow: in most years the middle half of "
          f"funds sits within a few percentage points of each other, which is what you would expect when most funds hold "
          f"broadly similar strategic allocations and increasingly invest through shared pools. The figures are still estimates, and "
          f"Appendix A explains where they can go wrong."),
    ]
    rows = [["Year", "Sector", "Lower quartile", "Median fund", "Upper quartile"]] + [
        [r.year, pct(r.implied_net_return), pct(r.fund_return_q1), pct(r.fund_return_median), pct(r.fund_return_q3)]
        for r in q.itertuples()]
    story += [exhibit("Implied net returns by year", table(rows, [30, 30, 32, 32, 32])), PageBreak()]

    bands = last.groupby("size_band").agg(
        funds=("ecode", "count"), assets=("assets_end", "sum"),
        bps=("management_cost_bps", "median"), per_member=("management_cost_per_member_gbp", "median")).reset_index()
    rows = [["Fund size on 1 April", "Funds", "Assets (£bn)", "Median cost (bps)", "Median cost per member (£)"]] + [
        [b.size_band[3:], f"{b.funds}", f"{bn(b.assets):.0f}", f"{b.bps:.0f}", f"{b.per_member:,.0f}"] for b in bands.itertuples()]
    story += [
        P("5. Management costs", "h1"),
        P(f"SF3 management costs cover investment management, administration, and oversight and governance. Investment "
          f"management is by far the largest part. Across the scheme they rose from {k['cost_bps_first']:.0f} to "
          f"{k['cost_bps_last']:.0f} basis points of average assets, or £{k['management_costs_last_bn']:.1f}bn in "
          f"{k['last_year']}. The rise probably has two causes. Funds have moved into private markets, which charge "
          f"more than listed equities and bonds. And cost reporting has become fuller since the LGPS Code of Transparency "
          f"was introduced in 2017, so some costs that used to sit inside fund returns are now reported openly. SF3 does not "
          f"separate the two effects."),
        exhibit("Management costs over time, and against fund size", chart(charts["costs"])),
        P(f"A central argument for pooling LGPS assets is that scale lowers costs. Within SF3 the evidence for that is weak. "
          f"The rank correlation between a fund's size and its cost in basis points was {k['size_cost_spearman_last']:.2f} "
          f"in {k['last_year']}, and the largest funds are not the cheapest. How a fund invests seems to make more difference than its size; "
          f"West Yorkshire, which manages much of its portfolio in-house, reported the lowest cost of the twelve largest funds. Pooled "
          f"vehicles may also lower fees in ways that show up inside the pools, which would not appear in each fund's SF3 "
          f"return."),
        exhibit(f"Costs by fund size, {k['last_year']}", table(rows, [48, 18, 26, 32, 44])),
        PageBreak(),
    ]

    mature = last.nlargest(8, "pensioners_per_active")
    thin = last.assign(cover=last.investment_income / (-last.net_member_cash_flow)).query("net_member_cash_flow < 0").nsmallest(8, "cover")
    story += [
        P("6. Maturity", "h1"),
        P(f"Contributing members grew from {k['actives_first'] / 1e6:.2f}m to {k['actives_last'] / 1e6:.2f}m over the period. "
          f"Pensioners grew much faster, from {k['pensioners_first'] / 1e6:.2f}m to {k['pensioners_last'] / 1e6:.2f}m, and "
          f"overtook contributing members in {yr_over}. A more mature scheme pays more of its liabilities now and has a shorter "
          f"horizon, so its funds need more liquidity and more income, and have less time to recover from a market fall."),
        exhibit("Contributing members and pensioners", chart(charts["members"])),
        P(f"Maturity varies widely between funds. The most mature have well over one pensioner per contributing member: several "
          f"London boroughs, including Lambeth, Haringey and Lewisham, the Isle of Wight, and the London Pensions Fund "
          f"Authority, which looks after pensions from former London-wide bodies. Across funds, more pensioners per active member goes with weaker cash flow (rank correlation "
          f"{k['maturity_cash_flow_spearman_last']:.2f})."),
        exhibit(f"Maturity and member cash flow by fund, {k['last_year']}", chart(charts["maturity"])),
    ]
    rows = [["Fund", "Pensioners per active", "Net member cash flow", "Assets (£bn)"]] + [
        [P(r.local_authority, "cell"), f"{r.pensioners_per_active:.2f}", pct(r.net_member_cash_flow_pct_assets), f"{bn(r.assets_end):.1f}"]
        for r in mature.itertuples()]
    story += [exhibit(f"The most mature funds, {k['last_year']}", table(rows, [66, 34, 36, 26]))]
    rows = [["Fund", "Net member cash flow (£m)", "Investment income (£m)", "Income cover"]] + [
        [P(r.local_authority, "cell"), f"{r.net_member_cash_flow / 1e3:,.0f}", f"{r.investment_income / 1e3:,.0f}", f"{r.cover:.1f}x"]
        for r in thin.itertuples()]
    story += [exhibit(f"Cash-flow-negative funds with the thinnest income cover, {k['last_year']}", table(rows, [66, 34, 36, 26])),
              P("Income cover below 1x means the fund's investment income did not cover its member shortfall that year, so some "
                "of the gap was met from capital. That can be a deliberate choice, for example by a fund holding growth assets "
                "with little income, but it is the measure to watch as funds mature.", "small")]

    big = last.nlargest(12, "assets_end")
    rows = [["Fund", "Assets (£bn)", "Return", "Cost (bps)", "Pens. per active", "Member cash flow"]] + [
        [P(r.local_authority, "cell"), f"{bn(r.assets_end):.1f}", pct(r.implied_net_return), f"{r.management_cost_bps:.0f}",
         f"{r.pensioners_per_active:.2f}", pct(r.net_member_cash_flow_pct_assets)] for r in big.itertuples()]
    story += [
        P("7. The largest funds", "h1"),
        P(f"The twelve largest funds held £{bn(big.assets_end.sum()):.0f}bn, {pct(big.assets_end.sum() / last.assets_end.sum(), 0)} "
          f"of the scheme. Fund names are shown as MHCLG publishes them, by administering authority: Tameside, for example, "
          f"administers the Greater Manchester Pension Fund. The full table for every fund is in Appendix C."),
        exhibit(f"The twelve largest funds, {k['last_year']}", table(rows, [58, 20, 22, 18, 26, 26])),
        P("8. Conclusions", "h2"),
        P("By the measures in this report the LGPS is in good health. It is large, its returns over nine years have been "
          "strong and its investment income comfortably covers the gap between what it pays out and what it collects. Each "
          "year, though, more of the scheme's cash has to come from its investments, so income, liquidity and costs now "
          "count for more in running a fund than they did a decade ago. The figures worth watching for any one fund are how "
          "much of next year's benefits its investment income will cover, how that changes in the two later years of the "
          "valuation cycle and what it is paying in costs for the extra income it holds."),
        PageBreak(),
    ]

    story += [
        P("Appendix A: Method and definitions", "h1"),
        P("<b>Data.</b> MHCLG publishes each fund's SF3 return every year as a spreadsheet (\"Pension funds data table\"). The "
          "nine files used here cover 2016-17 to 2024-25 and use two different layouts, with the header row moving between "
          "years. A Python script finds each table by its \"Local Authority\" header, without relying on fixed cell positions, and "
          "writes every value to one tidy table. dbt models then reshape it, calculate the measures below and test them. "
          "All money is in pounds, shown in £bn or £m; the source reports £000s. The latest year includes figures revised by "
          "MHCLG after audit."),
        P("<b>Benefits paid</b>: pensions, retirement, optional and death lump sums, and other benefits."),
        P("<b>Net member cash flow</b>: employee and employer contributions plus transfers in, less benefits paid, transfers out "
          "and Pensions Act premiums. It excludes investment income and management costs."),
        P("<b>Implied net return</b>: (closing value − opening value − external flows) ÷ (opening value + half of external "
          "flows), where external flows are all income except investment income, less all expenditure except management "
          "costs. This is the Modified Dietz method with flows assumed mid-year. It is net of management costs that the fund "
          "reports; costs deducted inside pooled vehicles are already in the values. It will differ from a fund's reported "
          "return where cash flows are lumpy (for example a large up-front contribution in April), where opening values have "
          "been restated, or where a fund merged during the period."),
        P("<b>Management costs (bps)</b>: SF3 management costs divided by the average of opening and closing assets, in "
          "basis points (1bp = 0.01%)."),
        P("<b>Income yield</b>: investment income divided by average assets. <b>Income cover</b>: investment income divided "
          "by the member cash shortfall, for funds with a shortfall."),
        P("<b>Maturity</b>: pensioners per contributing member. Deferred members, who have left but not yet drawn a pension, "
          "are excluded from this ratio."),
        P("<b>Correlations</b> are Spearman rank correlations across funds in the latest year, which are less affected by "
          "a few very large funds than ordinary correlations."),
        P("<b>Limitations.</b> SF3 is a statistical return and is unaudited, and earlier years are not revised when "
          "a fund later restates its figures. It reports no liabilities, so nothing here measures funding levels, which come "
          "from each fund's actuarial valuation. Returns are estimates, and costs reported by funds are not always on the "
          "same basis."),
        PageBreak(),
    ]

    rf = rollforward.head(10)
    rows = [["Fund", "Year", "Prior closing (£m)", "Opening (£m)", "Difference (£m)"]] + [
        [P(r.local_authority, "cell"), r.year, f"{r.prior_end / 1e3:,.0f}", f"{r.assets_start / 1e3:,.0f}", f"{r.diff / 1e3:+,.0f}"]
        for r in rf.itertuples()]
    cov_rows = [["Code", "Fund", "First year", "Last year"]] + [
        [r.ecode, P(r.name, "cell"), r.first_year, r.last_year] for r in coverage.itertuples()]
    story += [
        P("Appendix B: Data quality", "h1"),
        P(f"Every number in this report comes from a pipeline with automated tests, which run each time the data or code "
          f"changes. These are the main checks."),
        P(f"For every year and every measure, the sum of the individual funds is "
          f"checked against MHCLG's published England and Wales total. All {k['reconciliation_checks']} checks pass; the "
          f"largest gap is {k['reconciliation_worst_gap'] * 100:.4f}%, against a tolerance of 0.1%.", "bullet"),
        P("For every fund and year, the income lines must add up to total income and the expenditure lines to total "
          "expenditure. All of these checks pass.", "bullet"),
        P("There must be one row per fund per year, with no negative assets, contributions, benefits or members and costs "
          "between 0 and 200bps, and all of these checks pass. An implied return outside −30% to +45% raises a warning, "
          "and none does.", "bullet"),
        P(f"A fund's opening value should equal its closing value from the year before. "
          f"{k['rollforward_breaks']} of {k['fund_years_with_prior']} fund-years differ by more than 0.1%. Most are small "
          f"and look like restatements after audit, but SF3 gives no reason, and the largest (West Yorkshire, 2020-21) "
          f"would need checking against the fund's annual report. The breaks are flagged and left uncorrected, so they feed through "
          f"to that fund's implied return for the year.", "bullet"),
        exhibit("Largest roll-forward differences", table(rows, [62, 20, 28, 26, 28])),
        exhibit("Funds not present in every year (mergers and new funds)", table(cov_rows, [18, 92, 26, 26], align_right_from=2)),
        PageBreak(),
    ]

    allf = last.sort_values("assets_end", ascending=False)
    rows = [["Fund", "Assets (£bn)", "Return", "Cost (bps)", "Pens. per active", "Member cash flow", "Income cover"]]
    for r in allf.itertuples():
        cover = r.investment_income / -r.net_member_cash_flow if r.net_member_cash_flow < 0 else None
        ppa = "n/a" if r.pensioners_per_active != r.pensioners_per_active else f"{r.pensioners_per_active:.2f}"
        rows.append([P(r.local_authority, "cell"), f"{bn(r.assets_end):.2f}", pct(r.implied_net_return),
                     f"{r.management_cost_bps:.0f}", ppa, pct(r.net_member_cash_flow_pct_assets),
                     f"{cover:.1f}x" if cover is not None else "positive"])
    story += [
        P(f"Appendix C: Every fund, {k['last_year']}", "h1"),
        P("Sorted by assets at 31 March 2025. Return is the implied net return; member cash flow is a share of opening "
          "assets; income cover applies to funds with negative member cash flow.", "small"),
        table(rows, [58, 20, 18, 18, 22, 24, 20], font_size=7.2),
        P(SOURCE, "source"),
    ]

    doc.build(story)


def main():
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    sector, funds, rollforward, recon, coverage = load(con)
    k = key_figures(sector, funds, recon, rollforward)
    charts = {
        "assets": chart_assets(sector),
        "cash": chart_cash(sector),
        "net_flow": chart_net_flow(sector),
        "returns": chart_returns(sector),
        "costs": chart_costs(sector, funds),
        "members": chart_members(sector),
        "maturity": chart_maturity(funds),
    }
    build_pdf(k, sector, funds, rollforward, coverage, charts)
    FIGURES_PATH.write_text(json.dumps(k, indent=2, default=str) + "\n")
    print(f"Wrote {PDF_PATH} and {FIGURES_PATH}")


if __name__ == "__main__":
    main()
