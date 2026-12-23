"""The scraper, with the real Scrapy and crochet, against a page on localhost.

The other tests mock the scraper, so a Scrapy release that no longer starts
under crochet (2.13 did that) would only show up when scoring a stage.
"""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.model import PCSRaceResult
from app.utils import pcs_race_scraper

# The markup of a stage page that the scraper relies on: the table in view,
# another classification hidden behind a tab, and two spellings of the team.
STAGE = """
<div class="resTab"><table>
  <tr><th>Rnk</th><th>Rider</th><th>Team</th></tr>
  <tr><td>1</td><td><a href="rider/tadej-pogacar"><span class="uppercase">Pogačar</span> Tadej</a></td><td>UAE</td></tr>
  <tr><td>2</td><td><a href="rider/jonas-vingegaard"><span class="uppercase">Vingegaard</span> Jonas</a></td>
      <td>Visma</td></tr>
  <tr><td>DNF</td><td><a href="rider/x"><span class="uppercase">Landa</span> Mikel</a></td><td>Soudal</td></tr>
</table></div>
<div class="resTab hide"><table>
  <tr><th>Rnk</th><th>Rider</th></tr><tr><td>1</td><td>Not in view</td></tr>
</table></div>
"""

TEAM_TIME_TRIAL = """
<div class="resTab"><ul class="ttt-results">
  <li><div class="w10">1</div><div class="w90"><a href="team/uae">UAE</a><table><tr>
    <td><a href="rider/tadej-pogacar"><span class="uppercase">Pogačar</span> Tadej</a>
        <div class="showIfMobile">UAE</div></td></tr></table></div></li>
  <li class="hideIfMobile"><div class="w10">9</div></li>
</ul></div>
"""


@pytest.fixture
def pages(monkeypatch):
    """Serve STAGE and TEAM_TIME_TRIAL on localhost instead of procyclingstats.com."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = {"/stage-1": STAGE, "/stage-2": TEAM_TIME_TRIAL}.get(self.path)
            self.send_response(200 if body else 403)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<html><body>{}</body></html>".format(body or "Just a moment...").encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(pcs_race_scraper, "BASE_URL", "http://127.0.0.1:{}/".format(server.server_port))
    yield
    server.shutdown()
    server.server_close()


def read(url, **options):
    rows = pcs_race_scraper.scrape_race_result(url, **options)
    return [(r.position, r.name, r.link) for r in map(PCSRaceResult.from_custom_scraper_model, rows)]


def test_reads_the_results_in_view(pages):
    assert read("stage-1") == [
        (1, "Tadej POGAČAR", "rider/tadej-pogacar"),
        (2, "Jonas VINGEGAARD", "rider/jonas-vingegaard"),
        (999, "Mikel LANDA", "rider/x"),
    ]


def test_reads_a_team_time_trial(pages):
    assert read("stage-2", isTTT=True) == [(1, "Tadej POGAČAR", "rider/tadej-pogacar")]


def test_a_refused_page_gives_no_results(pages):
    """PointUpdater then rejects the stage instead of saving half of it."""
    assert read("blocked") == []
