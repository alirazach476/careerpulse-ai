import pytest
from five_open_apply import Country


@pytest.mark.parametrize("tag, place, yes", [
    ("newzealand", "Auckland, NZ", 1), ("newzealand", "Foodstuffs Landing Drive, Mangere, Auckland", 1), ("newzealand", "Wellington, FL", 0), ("newzealand", "Bishop Auckland", 0),
    ("newzealand", "UK-Christchurch", 0), ("newzealand", "Queenstown", 0), ("newzealand", "Dunedin, FL", 0), ("newzealand", "Leeds Wellington Place", 0),
    ("southafrica", "Cape Town, SA", 1), ("southafrica", "ZA - Centurion", 1), ("southafrica", "Jacksonville - Centurion", 0), ("southafrica", "CO-Pacesetter RSA - Denver", 0),
    ("westindies", "Jamaica - Kingston", 1), ("westindies", "Portmore, Jamaica", 1), ("westindies", "Jamaica Plain, MA", 0), ("westindies", "Jamaica, NY", 0), ("westindies", "Grenada, MS", 0),
    ("westindies", "Antigua Guatemala", 0), ("westindies", "St Lucia Campus, Australia", 0), ("westindies", "St. Lucia_Vide_Boutielle", 1), ("westindies", "Havana, IL", 0), ("westindies", "Cuba - Havana", 1),
    ("westindies", "Toulouse - Saint-Martin, France", 0), ("westindies", "", 0), ("bangladesh", "BD - Dhaka, Bangladesh", 1), ("bangladesh", "Baltimore", 0),
    ("russia", "Moscow", 1), ("russia", "Moscow (City) (Sandoz)", 1), ("russia", "Moscow, ID", 0), ("russia", "St. Petersburg, FL", 0), ("russia", "St. Petersburg", 0), ("russia", "King of Prussia, PA", 0),
    ("russia", "Russia, Ohio", 0), ("russia", "MEX03-01-Mexico City-SAMARA", 0), ("russia", "Russian Hill - San Francisco, CA", 0),
])
def test_look_alike_places(tag, place, yes):
    assert bool(Country(tag).places([place])) is bool(yes)


def test_long_lists_of_countries_are_shortened():
    long = "Remote locations: Australia, Bangladesh, Belgium, Canada, Chile, Colombia, Ecuador, Ghana, Hong Kong, India, Indonesia, Italy, Jordan, Kenya"
    assert Country("bangladesh").places([long]) == ["Remote, several countries including Bangladesh"]
