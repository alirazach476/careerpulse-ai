select location_key, location_raw from {{ source('wh', 'dim_location') }}
