with fund_totals as (
    select year, measure, sum(value) as summed_value
    from {{ ref('stg_sf3__tidy') }}
    where row_type = 'fund'
    group by year, measure
),

published as (
    select year, measure, value as published_value
    from {{ ref('stg_sf3__tidy') }}
    where ecode = 'EW001'
)

select f.year, f.measure, f.summed_value, p.published_value,
       f.summed_value - p.published_value as difference
from fund_totals f
join published p using (year, measure)
where abs(f.summed_value - p.published_value) > greatest(1, abs(p.published_value) * 0.001)
