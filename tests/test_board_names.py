from board_names import cut, in_ads, vocabulary

ADS = ["Oldcastle Building Envelope makes glass. The building team fixes the envelope of each building."] * 6
VOCAB = vocabulary(ADS)


def test_name_is_taken_from_the_ads():
    assert in_ads("equipmentsharecom", ["Join EquipmentShare today. EquipmentShare rents machines."]) == "EquipmentShare"
    assert in_ads("equipmentsharecom", ["Join us today."]) == ""


def test_address_is_cut_only_into_words_the_ads_use():
    assert cut("oldcastlebuildingenvelope", ADS, VOCAB) == "Oldcastle Building Envelope"
    assert cut("oldcastlebuildingxyzq", ADS, VOCAB) == ""
    assert cut("truebill", ["True Bill true bill"] * 9, vocabulary(["true bill"] * 9)) == ""
