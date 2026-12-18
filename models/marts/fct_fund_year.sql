with base as (
    select
        *,
        pensions_paid + lump_sums_retirement + lump_sums_optional + lump_sums_death + other_benefits as benefits_paid,
        contributions_employee + contributions_employer as contributions,
        (assets_start + assets_end) / 2 as assets_average
    from {{ ref('int_fund_year_pivoted') }}
    where row_type = 'fund'
),

flows as (
    select
        *,
        contributions + transfers_in - benefits_paid - transfers_out - pensions_act_premiums as net_member_cash_flow,
        (total_income - investment_income) - (total_expenditure - management_costs) as external_flows
    from base
)

select
    fund_year_key,
    ecode,
    local_authority,
    year,
    year_end,
    assets_start,
    assets_end,
    assets_average,
    contributions_employee,
    contributions_employer,
    contributions,
    benefits_paid,
    transfers_in,
    transfers_out,
    investment_income,
    management_costs,
    net_member_cash_flow,
    external_flows,
    employers,
    contributing_members,
    pensioners,
    deferred_members,
    total_members,

    {{ safe_divide('net_member_cash_flow', 'assets_start') }} as net_member_cash_flow_pct_assets,
    {{ safe_divide('investment_income', 'assets_average') }} as income_yield,
    {{ safe_divide('investment_income + net_member_cash_flow', 'investment_income') }} as income_cover_after_member_flows,
    {{ safe_divide('management_costs * 10000', 'assets_average') }} as management_cost_bps,
    {{ safe_divide('management_costs * 1000', 'total_members') }} as management_cost_per_member_gbp,
    {{ safe_divide('assets_end - assets_start - external_flows', 'assets_start + 0.5 * external_flows') }} as implied_net_return,
    {{ safe_divide('pensioners', 'contributing_members') }} as pensioners_per_active,
    {{ safe_divide('contributions_employer * 1000', 'contributing_members') }} as employer_contribution_per_active_gbp,
    case
        when assets_start < 2000000 then '1. Under £2bn'
        when assets_start < 5000000 then '2. £2bn to £5bn'
        when assets_start < 10000000 then '3. £5bn to £10bn'
        else '4. Over £10bn'
    end as size_band
from flows
