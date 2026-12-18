select
    ecode,
    trim(regexp_replace(local_authority, '\s*[\[\(][^\]\)]*[\]\)]\s*$', '')) as local_authority,
    year,
    cast(left(year, 4) as integer) + 1 as year_end,
    measure,
    cast(value as double) as value,
    case when ecode in ('EW001', 'E9999', 'W9999') then 'published_total' else 'fund' end as row_type
from read_csv('data/processed/lgps_sf3_tidy.csv', header = true,
              columns = {'ecode': 'VARCHAR', 'local_authority': 'VARCHAR', 'year': 'VARCHAR',
                         'measure': 'VARCHAR', 'value': 'DOUBLE'})
