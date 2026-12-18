select fund_year_key, total_expenditure
from {{ ref('int_fund_year_pivoted') }}
where abs(total_expenditure - (pensions_paid + lump_sums_retirement + lump_sums_optional + lump_sums_death
                               + other_benefits + transfers_out + pensions_act_premiums
                               + management_costs + other_expenditure)) > 2
