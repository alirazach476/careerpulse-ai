select company_key, normalized_name, display_name as company_name
from {{ source('wh', 'dim_company') }}
