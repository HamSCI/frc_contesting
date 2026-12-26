"""nginx static serving: gzip_static only where a .gz cannot go stale.

App JS and CSS change with every git pull, and a pull does not run the build
step, so a .gz beside them could outlive its source and nginx would serve the
old code.  Only vendor/ and the GeoJSON files (which change only on upgrade)
get prebuilt .gz files; app JS/CSS are gzipped on the fly.
"""
import gzip
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.join(HERE, '..')
BUILD = os.path.join(CLIENT, 'scripts', 'build-static-gz.sh')
LOCATION = os.path.join(CLIENT, 'nginx', 'frc-location.conf')

BIG = 'x' * 4096


def _blocks(text):
    """{location argument: its own directives (nested blocks removed)}."""
    out, stack = {}, []
    text = re.sub(r'#.*', '', text)
    for tok in re.finditer(r'location\s+([^{]+?)\s*\{|\{|\}|[^{};]+;', text):
        s = tok.group(0)
        if s.startswith('location'):
            stack.append(tok.group(1).strip())
            out[stack[-1]] = []
        elif s == '{':
            stack.append(None)
        elif s == '}':
            stack.pop()
        elif stack and stack[-1] is not None:
            out[stack[-1]].append(' '.join(s.rstrip(';').split()))
    return out


def test_gzip_static_only_for_vendor_and_geojson():
    b = _blocks(open(LOCATION).read())
    static = b['^~ /frc/static/']
    vendor = b['^~ /frc/static/vendor/']
    geo = b['~ ^/frc/static/(.+\\.geojson)$']
    assert 'gzip_static on' not in static
    assert 'gzip on' in static
    types = next(d for d in static if d.startswith('gzip_types')).split()[1:]
    assert {'application/javascript', 'text/css'} <= set(types)
    assert 'gzip_static on' in vendor and 'gzip_static on' in geo
    others = [k for k, v in b.items() if 'gzip_static on' in v]
    assert sorted(others) == sorted(['^~ /frc/static/vendor/', '~ ^/frc/static/(.+\\.geojson)$'])


def _tree(tmp_path):
    d = tmp_path / 'static'
    for rel in ('vendor/leaflet/leaflet.js', 'vendor/basemap/land.json', 'js/cqzones.geojson',
                'js/app.js', 'css/style.css', 'img/logo.svg', 'js/small.js'):
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('tiny' if rel == 'js/small.js' else BIG)
    return d


def test_build_gzips_only_vendor_and_geojson(tmp_path):
    d = _tree(tmp_path)
    subprocess.run(['bash', BUILD, str(d)], check=True, capture_output=True)
    gz = sorted(str(p.relative_to(d)) for p in d.rglob('*.gz'))
    assert gz == ['js/cqzones.geojson.gz', 'vendor/basemap/land.json.gz',
                  'vendor/leaflet/leaflet.js.gz']
    assert gzip.decompress((d / 'js/cqzones.geojson.gz').read_bytes()).decode() == BIG


def test_build_removes_stale_app_gz(tmp_path):
    d = _tree(tmp_path)
    for rel in ('js/app.js.gz', 'css/style.css.gz', 'img/logo.svg.gz'):
        (d / rel).write_bytes(gzip.compress(b'old code'))
    r = subprocess.run(['bash', BUILD, str(d)], check=True, capture_output=True, text=True)
    assert not (d / 'js/app.js.gz').exists()
    assert not (d / 'css/style.css.gz').exists()
    assert not (d / 'img/logo.svg.gz').exists()
    assert (d / 'vendor/leaflet/leaflet.js.gz').exists()
    assert (d / 'js/cqzones.geojson.gz').exists()
    assert 'removed 3' in r.stdout
