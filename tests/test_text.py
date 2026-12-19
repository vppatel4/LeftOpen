from leftopen.features.text import html_stats


def test_html_stats_counts_and_strips_tags():
    html = (
        "<p>My query is slow, see <a href='x'>docs</a>.</p>"
        "<pre><code>SELECT * FROM t;</code></pre>"
        "<img src='plan.png'>"
    )
    s = html_stats(html)
    assert s["n_code_blocks"] == 1
    assert s["n_links"] == 1
    assert s["n_images"] == 1
    assert "<" not in s["text"]
    assert "SELECT * FROM t;" in s["text"]


def test_html_stats_empty_body():
    s = html_stats("")
    assert s["text"] == ""
    assert s["n_code_blocks"] == 0
