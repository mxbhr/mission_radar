from datetime import datetime, timedelta, timezone

import yaml

from radar.models import Mission
from radar.notify import format_mission
from radar.scoring import KeywordFilter, fold
from radar.sources import parse_listing
from radar.state import SeenStore

CONFIG = yaml.safe_load(open("config.yaml", encoding="utf-8"))
SOURCES = {s["name"]: s for s in CONFIG["sources"]}

CODEUR_HTML = """
<html><body><nav><a href="/projects">Projets</a><a href="/projects/new">Publier</a></nav>
<div class="project">
  <h3><a href="/projects/493665-secretaire-virtuelle-pour-les-artisant-du-btp">
    Secrétaire virtuelle pour artisans du BTP (IA)</a></h3>
  <span>1 000 € à 10 000 €</span><span>126 offres</span>
  <p>Création d'un assistant IA téléphonique avec automatisation des prises de rendez-vous.</p>
</div>
<div class="project">
  <h3><a href="https://www.codeur.com/projects/493700-site-wordpress">Site WordPress vitrine</a></h3>
  <span>Moins de 500 €</span>
</div>
<a href="https://evil.example/projects/1-fake">fake</a>
</body></html>
"""

FREEWORK_HTML = """
<div><a href="https://www.free-work.com/fr/tech-it/job-mission/developpeur-python/dev-python-n8n-remote?ref=list">
Mission freelance Développeur Python n8n (remote)</a><span>TJM 400 €</span></div>
<div><a href="/fr/tech-it/jobs?contracts=contractor">page 2</a></div>
"""


def test_parse_codeur_keeps_only_project_links():
    missions = parse_listing(CODEUR_HTML, SOURCES["Codeur.com"])
    urls = {m.url for m in missions}
    assert urls == {
        "https://www.codeur.com/projects/493665-secretaire-virtuelle-pour-les-artisant-du-btp",
        "https://www.codeur.com/projects/493700-site-wordpress",
    }
    btp = next(m for m in missions if "493665" in m.url)
    assert btp.title.startswith("Secrétaire virtuelle")
    assert btp.budget == "1 000 € à 10 000 €"


def test_parse_freework_strips_query():
    (mission,) = parse_listing(FREEWORK_HTML, SOURCES["Free-Work"])
    assert mission.url.endswith("/job-mission/developpeur-python/dev-python-n8n-remote")
    assert "TJM 400" in mission.budget


def test_keyword_filter_scores_and_excludes():
    f = CONFIG["filter"]
    kf = KeywordFilter(f["include"], f["exclude"], f["min_score"])
    missions = {m.url: m for m in parse_listing(CODEUR_HTML, SOURCES["Codeur.com"])}
    btp = next(m for u, m in missions.items() if "493665" in u)
    wp = next(m for u, m in missions.items() if "493700" in u)
    assert kf.apply(btp) and {"ia", "automatisation"} <= set(btp.matched)
    assert not kf.apply(wp)


def test_word_boundaries_and_accents():
    kf = KeywordFilter({"ia": 2, "embarque": 4, "c++": 2}, [], 1)
    assert not kf.apply(Mission("s", "u", "Social media manager"))
    assert kf.apply(Mission("s", "u", "Logiciel embarqué en C++"))
    assert fold("Électronique Embarquée") == "electronique embarquee"


def test_format_escapes_html():
    m = Mission("Codeur.com", "https://x.fr/a?b=1&c=2", "API <urgent> & IA", budget="500 €")
    text = format_mission(m)
    assert "&lt;urgent&gt; &amp; IA" in text and 'href="https://x.fr/a?b=1&amp;c=2"' in text


def test_seen_store_roundtrip_and_prune(tmp_path):
    path = tmp_path / "seen.json"
    store = SeenStore(str(path), retention_days=10)
    assert not store.exists
    now = datetime.now(timezone.utc)
    store.add("old", now - timedelta(days=20))
    store.add("new", now)
    store.prune(now)
    store.save()
    reloaded = SeenStore(str(path), retention_days=10)
    assert reloaded.exists and "new" in reloaded and "old" not in reloaded
