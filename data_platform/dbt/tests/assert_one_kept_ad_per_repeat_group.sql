{# Each repeat group keeps exactly one ad. #}
select group_id from {{ source('nlp', 'dup') }} group by 1 having count(*) filter (where is_kept) <> 1
