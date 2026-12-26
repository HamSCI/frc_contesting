"""scripts/install-nginx.sh: the nginx pieces on every install path.

sigmond runs install.sh on `smd install` and deploy.toml's [build] steps on
`smd update`; both must leave /frc/ served by the station's nginx.  The script
never edits station-web's server block: it prints the include line instead.
"""
import os
import pwd
import subprocess
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.abspath(os.path.join(HERE, '..'))
SCRIPT = os.path.join(CLIENT, 'scripts', 'install-nginx.sh')
INSTALL = os.path.join(CLIENT, 'scripts', 'install.sh')
INCLUDE = 'include snippets/frc-location.conf;'
ME = pwd.getpwuid(os.getuid()).pw_name


def run(tmp_path, *args, nginx=True, readable=True, check=True):
    ng = tmp_path / 'nginx'
    root = tmp_path / 'frc'
    js = root / 'static' / 'js'
    js.mkdir(parents=True, exist_ok=True)
    if (js / 'spotfeed.js').exists():
        (js / 'spotfeed.js').chmod(0o644)
    (js / 'spotfeed.js').write_text('//')
    (js / 'spotfeed.js').chmod(0o644 if readable else 0o000)
    if nginx:
        (ng / 'conf.d').mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, FRC_NGINX_DIR=str(ng), FRC_ROOT=str(root), FRC_WEB_USER=ME)
    r = subprocess.run(['bash', SCRIPT, *args], env=env, capture_output=True, text=True)
    if check:
        assert r.returncode == 0, r.stdout + r.stderr
    return r, ng, root


def test_renders_http_conf_and_location_snippet(tmp_path):
    (tmp_path / 'nginx' / 'conf.d').mkdir(parents=True)
    site = tmp_path / 'nginx' / 'conf.d' / 'station-web.conf'
    site.write_text('server { listen 80; }\n')
    r, ng, root = run(tmp_path)
    http = (ng / 'conf.d' / 'frc-http.conf').read_text()
    assert http == open(os.path.join(CLIENT, 'nginx', 'frc-http.conf')).read()
    loc = (ng / 'snippets' / 'frc-location.conf').read_text()
    assert '@FRC_ROOT@' not in loc and f'alias {root}/static/;' in loc
    assert not (ng / 'conf.d' / 'frc-standalone.conf').exists()
    # station-web's block is the operator's: untouched, and told what to add.
    assert site.read_text() == 'server { listen 80; }\n'
    out = r.stdout + r.stderr
    assert INCLUDE in out and 'nginx -t' in out and 'reload nginx' in out


def test_second_run_changes_nothing_and_asks_no_reload(tmp_path):
    (tmp_path / 'nginx' / 'conf.d').mkdir(parents=True)
    (tmp_path / 'nginx' / 'conf.d' / 'station-web.conf').write_text(
        f'server {{ listen 80; {INCLUDE} }}\n')
    r, _, _ = run(tmp_path)
    assert 'reload nginx' in r.stdout
    r, ng, _ = run(tmp_path)
    assert 'unchanged' in r.stdout and 'reload' not in r.stdout


def test_include_line_not_asked_once_present(tmp_path):
    run(tmp_path)
    (tmp_path / 'nginx' / 'conf.d' / 'station-web.conf').write_text(
        f'server {{ listen 80; {INCLUDE} }}\n')
    r, _, _ = run(tmp_path)
    assert INCLUDE not in r.stdout


def test_standalone(tmp_path):
    r, ng, _ = run(tmp_path, '--standalone')
    assert (ng / 'conf.d' / 'frc-standalone.conf').read_text() == \
        open(os.path.join(CLIENT, 'nginx', 'frc-standalone.conf')).read()
    # A later run without the flag keeps the standalone block current.
    (ng / 'conf.d' / 'frc-standalone.conf').write_text('old\n')
    run(tmp_path)
    assert (ng / 'conf.d' / 'frc-standalone.conf').read_text() != 'old\n'


def test_no_nginx_is_skipped_quietly(tmp_path):
    r, ng, _ = run(tmp_path, nginx=False)
    assert not ng.exists() and 'skipped' in r.stdout


def test_no_nginx_with_standalone_fails(tmp_path):
    r, ng, _ = run(tmp_path, '--standalone', nginx=False, check=False)
    assert r.returncode != 0 and not ng.exists()


def test_warns_when_www_data_cannot_read_static(tmp_path):
    r, _, _ = run(tmp_path, readable=False)
    assert 'cannot read' in r.stderr
    r, _, _ = run(tmp_path)
    assert 'cannot read' not in r.stderr


def test_sigmond_paths_run_it():
    with open(os.path.join(CLIENT, 'deploy.toml'), 'rb') as f:
        deploy = tomllib.load(f)
    assert any(s.endswith('/scripts/install-nginx.sh') for s in deploy['build']['steps'])
    assert 'scripts/install-nginx.sh' in open(INSTALL).read()


def test_install_sh_accepts_yes():
    # sigmond's installer passes --yes.  Stop at the next, unknown option, so
    # nothing gets built: the error must name that one, not --yes.
    r = subprocess.run(['bash', INSTALL, '--yes', '--no-such-option'],
                       capture_output=True, text=True)
    assert r.returncode == 2 and '--no-such-option' in r.stderr and '--yes' not in r.stderr
