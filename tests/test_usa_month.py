import pytest
from usa_month_jobs import quick_text

from ingestion.core.models import html_to_text


@pytest.mark.parametrize("raw", [
    "<p>One</p><p>Two <b>bold</b> C++ &amp; C#</p><ul><li>a</li><li>b</li></ul>",
    "&lt;p&gt;Pay &amp;amp; perks&lt;/p&gt;&lt;p&gt;x &amp;lt; y&lt;/p&gt;",
    "Title: Nurse<br class='x'>Place: Leeds<br/>Band 6<BR>End",
    "<style>p{color:red}</style><h2>Role</h2><script>var a='<p>';</script><div>Text\u00a0here</div><!-- note -->",
    "", None,
])
def test_quick_text_matches_the_shared_reader(raw):
    assert quick_text(raw) == (html_to_text(raw) or "")
