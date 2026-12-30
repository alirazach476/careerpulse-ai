select source_key, source_id, name as source_name, url as source_home_url, collection_method,
       permission_status, attribution, redistribution_restrictions, geographic_coverage
from {{ source('wh', 'dim_source') }}
