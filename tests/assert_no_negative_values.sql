select fund_year_key
from {{ ref('fct_fund_year') }}
where assets_start < 0 or assets_end < 0 or contributions < 0 or benefits_paid < 0
   or contributing_members < 0 or pensioners < 0
