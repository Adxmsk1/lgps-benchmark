select fund_year_key, total_income,
       contributions_employee + contributions_employer + investment_income + transfers_in + other_income as summed
from {{ ref('int_fund_year_pivoted') }}
where abs(total_income - (contributions_employee + contributions_employer + investment_income
                          + transfers_in + other_income)) > 2
