select
    ecode || '_' || year as fund_year_key,
    ecode,
    any_value(local_authority) as local_authority,
    year,
    year_end,
    row_type,

    max(case when measure = 'pension' then value end) as pensions_paid,
    max(case when measure = 'lump_retire' then value end) as lump_sums_retirement,
    max(case when measure = 'lump_opt' then value end) as lump_sums_optional,
    max(case when measure = 'lump_death' then value end) as lump_sums_death,
    max(case when measure = 'othben' then value end) as other_benefits,
    max(case when measure = 'transf_out' then value end) as transfers_out,
    max(case when measure = 'penprem' then value end) as pensions_act_premiums,
    max(case when measure = 'mgmtexp' then value end) as management_costs,
    max(case when measure = 'othexp' then value end) as other_expenditure,
    max(case when measure = 'totpens_exp' then value end) as total_expenditure,

    max(case when measure = 'contrib_empee' then value end) as contributions_employee,
    max(case when measure = 'contrib_emper' then value end) as contributions_employer,
    max(case when measure = 'invinc' then value end) as investment_income,
    max(case when measure = 'transf_in' then value end) as transfers_in,
    coalesce(max(case when measure = 'othinc' then value end), 0) as other_income,
    max(case when measure = 'totpens_inc' then value end) as total_income,

    max(case when measure = 'empler_tot' then value end) as employers,
    max(case when measure = 'contmem_tot' then value end) as contributing_members,
    max(case when measure = 'pensioner_tot' then value end) as pensioners,
    max(case when measure = 'defmemb_tot' then value end) as deferred_members,
    max(case when measure = 'totmember_tot' then value end) as total_members,

    max(case when measure = 'mktval_startyr' then value end) as assets_start,
    max(case when measure = 'mktval_endyr' then value end) as assets_end

from {{ ref('stg_sf3__tidy') }}
group by ecode, year, year_end, row_type
