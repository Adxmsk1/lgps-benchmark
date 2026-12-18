select distinct s.year
from {{ ref('stg_sf3__tidy') }} s
where s.year not in (select year from {{ ref('stg_sf3__tidy') }} where ecode = 'EW001')
