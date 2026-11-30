"""The Pages front page: the demo report under the slogan and the animation."""

HEADER_END = '<p class="sub" id="sub"></p></header>'
HERO = (
    '<p style="font:italic 28px Georgia,serif;margin:6px 0 14px">Bring 10x speedup to your agents by micro-managing them.</p>'
    '<img src="assets/demo.gif" width="880" height="656" style="max-width:100%;height:auto;display:block;margin:0 0 18px" '
    'alt="A 25 second demo: the headline number, the timeline, a zoom on the worst offender, and the minutes left to fix.">'
)


def front_page(demo_html: str) -> str:
    """The Pages front page: the demo report under the slogan and the animation."""
    assert demo_html.count(HEADER_END) == 1
    return demo_html.replace(HEADER_END, HEADER_END + HERO)
