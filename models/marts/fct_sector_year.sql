with s as (
    select
        year,
        year_end,
        count(*) as funds,
        sum(assets_start) as assets_start,
        sum(assets_end) as assets_end,
        sum(contributions_employee) as contributions_employee,
        sum(contributions_employer) as contributions_employer,
        sum(contributions) as contributions,
        sum(benefits_paid) as benefits_paid,
        sum(transfers_in) as transfers_in,
        sum(transfers_out) as transfers_out,
        sum(investment_income) as investment_income,
        sum(management_costs) as management_costs,
        sum(net_member_cash_flow) as net_member_cash_flow,
        sum(external_flows) as external_flows,
        sum(contributing_members) as contributing_members,
        sum(pensioners) as pensioners,
        sum(deferred_members) as deferred_members,
        sum(total_members) as total_members,
        count(*) filter (where net_member_cash_flow < 0) as funds_cash_flow_negative,
        quantile_cont(implied_net_return, 0.25) as fund_return_q1,
        quantile_cont(implied_net_return, 0.5) as fund_return_median,
        quantile_cont(implied_net_return, 0.75) as fund_return_q3,
        quantile_cont(management_cost_bps, 0.5) as fund_cost_bps_median
    from {{ ref('fct_fund_year') }}
    group by year, year_end
)

select
    *,
    {{ safe_divide('net_member_cash_flow', 'assets_start') }} as net_member_cash_flow_pct_assets,
    {{ safe_divide('investment_income', '(assets_start + assets_end) / 2') }} as income_yield,
    {{ safe_divide('management_costs * 10000', '(assets_start + assets_end) / 2') }} as management_cost_bps,
    {{ safe_divide('assets_end - assets_start - external_flows', 'assets_start + 0.5 * external_flows') }} as implied_net_return,
    {{ safe_divide('pensioners', 'contributing_members') }} as pensioners_per_active,
    {{ safe_divide('funds_cash_flow_negative', 'funds') }} as share_of_funds_cash_flow_negative
from s
