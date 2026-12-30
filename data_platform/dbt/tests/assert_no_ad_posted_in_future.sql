select ad_key, posted_date from {{ ref('int_real_ads') }} where posted_date > current_date + 1
