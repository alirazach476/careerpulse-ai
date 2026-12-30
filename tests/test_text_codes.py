from fix_text_codes import fix


def test_line_break_codes_become_line_breaks():
    assert fix("Date: 1 May&#xa;&#xa;Country: UK &#xa; Pay &amp; perks") == "Date: 1 May\n\nCountry: UK\nPay &amp; perks"
    assert fix("a&#xa;&#xa;&#xa;&#xa;b") == "a\n\nb"
