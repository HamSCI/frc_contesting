"""Served under /frc/ behind nginx: no page may link to a root-absolute URL
outside the prefix, and no script may fetch one."""
import glob
import os
import re
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))

from test_spots_compact import make_app  # noqa: E402

PAGES = ['/', '/map', '/table', '/states', '/bands', '/waterfall', '/spectrum']
ABSOLUTE = re.compile(r'''\b(?:href|src|data-src|action)\s*=\s*["'](/[^"']*)["']''')


def links(html):
    return ABSOLUTE.findall(html)


@pytest.fixture
def client(tmp_path, monkeypatch):
    return make_app(tmp_path, monkeypatch, []).test_client()


@pytest.mark.parametrize('page', PAGES)
def test_prefixed_pages_link_only_inside_prefix(client, page):
    r = client.get(page, headers={'X-Forwarded-Prefix': '/frc'})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    bad = [u for u in links(html) if not u.startswith('/frc/')]
    assert bad == []


@pytest.mark.parametrize('page', PAGES)
def test_unprefixed_pages_still_resolve_static_at_root(client, page):
    html = client.get(page).get_data(as_text=True)
    for u in links(html):
        assert not u.startswith('/frc/'), u
    bare = re.findall(r'''\b(?:href|src)=["'](?!https?:|/|#|data:|mailto:|javascript:)([^"']*)["']''', html)
    assert bare == [], 'bare relative URL breaks under /frc/'


def test_static_served_under_static_path(client):
    r = client.get('/static/js/config.js')
    assert r.status_code == 200
    r.close()


def test_iframe_srcs_follow_prefix(client):
    html = client.get('/?view=table', headers={'X-Forwarded-Prefix': '/frc'}).get_data(as_text=True)
    assert 'src="/frc/map?view=table"' in html
    assert 'data-src="/frc/states?view=table"' in html


JS_DIR = os.path.join(ROOT, 'static', 'js')
JS_ABSOLUTE = re.compile(
    r'''(?:fetch|sendBeacon|\.open)\(\s*["'`]/(?!/)'''
    r'''|(?:location(?:\.href)?|href)\s*=\s*["'`]/(?!/)''')


@pytest.mark.parametrize('path', sorted(glob.glob(os.path.join(JS_DIR, '*.js'))),
                         ids=os.path.basename)
def test_no_root_absolute_url_in_js(path):
    with open(path, encoding='utf-8') as f:
        text = f.read()
    hits = [m.group(0) for m in JS_ABSOLUTE.finditer(text)]
    assert hits == []


def test_no_static_asset_fetched_without_static_prefix():
    pat = re.compile(r'''fetch\(\s*["'`](?:js|vendor|css|img)/''')
    for path in glob.glob(os.path.join(JS_DIR, '*.js')):
        with open(path, encoding='utf-8') as f:
            assert not pat.search(f.read()), path


def test_chart_js_removed():
    assert not os.path.exists(os.path.join(JS_DIR, 'chart.js'))
