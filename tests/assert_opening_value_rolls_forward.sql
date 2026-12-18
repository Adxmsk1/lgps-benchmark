{{ config(severity = 'warn') }}

with ordered as (
    select ecode, local_authority, year, assets_start,
           lag(assets_end) over (partition by ecode order by year) as prior_assets_end
    from {{ ref('fct_fund_year') }}
)

select *, assets_start - prior_assets_end as difference
from ordered
where prior_assets_end is not null
  and abs(assets_start - prior_assets_end) > greatest(1, prior_assets_end * 0.001)
