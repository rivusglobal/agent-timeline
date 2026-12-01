"""The Pages front page: the demo report under the slogan and the animation."""

HEADER_END = '<p class="sub" id="sub"></p></header>'
HERO = (
    '<p style="font:italic 28px Georgia,serif;margin:6px 0 14px">Bring 10x speedup to your agents by micro-managing them.</p>'
    '<p style="max-width:80ch;margin:0 0 14px"><b>agent-timeline</b> shows where your agent&#39;s time went. <b>micromanage</b> turns that diagnosis into standing rules for the agent, then measures again.</p>'
    '<h2 style="margin:0 0 8px">demo</h2><img src="assets/demo.gif" title="demo" width="640" height="478" style="max-width:100%;height:auto;display:block;margin:0 0 18px" '
    'alt="A 25 second demo: the headline number, the timeline, a zoom on the worst offender, and the minutes left to fix.">'
)
OLD_TITLE, NEW_TITLE = "<title>agent-timeline</title>", "<title>micromanage my agents</title>"
OLD_H1, NEW_H1 = "<h1>agent-timeline</h1>", "<h1>micromanage my agents</h1>"


def front_page(demo_html: str) -> str:
    """The Pages front page: the demo report under the slogan and the animation."""
    assert demo_html.count(HEADER_END) == 1
    page = demo_html.replace(HEADER_END, HEADER_END + HERO)
    assert page.count(OLD_TITLE) == 1 and page.count(OLD_H1) == 1
    return page.replace(OLD_TITLE, NEW_TITLE).replace(OLD_H1, NEW_H1)
