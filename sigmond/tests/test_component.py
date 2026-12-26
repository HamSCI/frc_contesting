"""The frc-contesting component: root deploy.toml, scripts/install.sh, the
joined contract command, and the CPU drop-in rule."""
import json
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / 'sigmond/bin/frc-contesting'


def deploy():
    return tomllib.loads((ROOT / 'deploy.toml').read_text())


def script(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('#!/bin/bash\n' + body)
    path.chmod(0o755)


def test_every_source_the_manifest_names_exists():
    for step in deploy()['install']['steps']:
        if '/venv/' not in step['src']:            # built by the installer
            assert (ROOT / step['src']).exists(), step['src']


def test_units_match_the_two_services():
    systemd = deploy()['systemd']
    for service in ('frc-spot-store', 'frc-dashboard'):
        sub = tomllib.loads((ROOT / f'sigmond/{service}/deploy.toml').read_text())
        assert set(sub['systemd']['units']) <= set(systemd['units'])
        assert set(sub['systemd']['templated_units']) <= set(systemd['templated_units'])
    linked = {Path(s['dst']).name for s in deploy()['install']['steps']}
    assert set(systemd['units'] + systemd['templated_units']) <= linked


def test_env_dir_is_where_the_installer_writes_default_env():
    text = (ROOT / 'sigmond/frc-dashboard/scripts/install.sh').read_text()
    assert 'CLIENT=frc-dashboard' in text and '"/etc/$CLIENT/env/default.env"' in text
    assert deploy()['systemd']['env_dir'] == '/etc/frc-dashboard/env'


@pytest.fixture
def checkout(tmp_path):
    """A checkout whose two installers only record how they were called."""
    root = tmp_path / 'suite/frc-contesting'
    (root / 'scripts').mkdir(parents=True)
    shutil.copy(ROOT / 'scripts/install.sh', root / 'scripts/install.sh')
    script(root / 'sigmond/bin/frc-contesting', 'exit 0\n')
    for c in ('frc-spot-store', 'frc-dashboard'):
        script(root / f'sigmond/{c}/scripts/install.sh',
               f'echo "{c} $*" >> "{tmp_path}/calls"\n')
    (tmp_path / 'bin').mkdir()
    return root


def install(root, tmp_path, *args):
    env = {**os.environ, 'FRC_SUITE_ROOT': str(tmp_path / 'suite'),
           'FRC_BIN_DIR': str(tmp_path / 'bin')}
    return subprocess.run(['bash', str(root / 'scripts/install.sh'), *args], env=env,
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)


def calls(tmp_path):
    return [ln.strip() for ln in (tmp_path / 'calls').read_text().splitlines()]


def test_install_runs_the_writer_first_and_swallows_yes(checkout, tmp_path):
    r = install(checkout, tmp_path, '--yes', '--enable')
    assert r.returncode == 0, r.stderr
    assert calls(tmp_path) == ['frc-spot-store --enable', 'frc-dashboard --enable']
    assert (tmp_path / 'bin/frc-contesting').resolve() == checkout / 'sigmond/bin/frc-contesting'


def test_build_only_links_nothing(checkout, tmp_path):
    assert install(checkout, tmp_path, '--build-only').returncode == 0
    assert calls(tmp_path) == ['frc-spot-store --build-only', 'frc-dashboard --build-only']
    assert not (tmp_path / 'bin/frc-contesting').exists()


def test_a_failing_installer_fails_the_install(checkout, tmp_path):
    script(checkout / 'sigmond/frc-spot-store/scripts/install.sh', 'exit 3\n')
    assert install(checkout, tmp_path).returncode == 3
    assert not (tmp_path / 'calls').exists()           # the dashboard never ran


def test_only_old_links_into_this_checkout_go(checkout, tmp_path):
    suite = tmp_path / 'suite'
    (suite / 'frc-dashboard').symlink_to(checkout / 'sigmond/frc-dashboard')
    other = tmp_path / 'elsewhere'
    other.mkdir()
    (suite / 'frc-spot-store').symlink_to(other)
    assert install(checkout, tmp_path).returncode == 0
    assert not os.path.lexists(suite / 'frc-dashboard')
    assert (suite / 'frc-spot-store').resolve() == other


@pytest.mark.parametrize('client', ['frc-spot-store', 'frc-dashboard'])
def test_both_installers_accept_yes(client):
    text = (ROOT / f'sigmond/{client}/scripts/install.sh').read_text()
    assert re.search(r'^\s*--yes\)', text, re.M)


def cli(tmp_path, *args):
    r = subprocess.run([str(CLI), *args], capture_output=True, text=True,
                       env={**os.environ, 'FRC_BIN_DIR': str(tmp_path)})
    return r.returncode, json.loads(r.stdout)


def test_inventory_joins_both_services(tmp_path):
    script(tmp_path / 'frc-spot-store',
           '''echo '{"instances":[{"instance":"default"}],"issues":[]}'\n''')
    script(tmp_path / 'frc-dashboard',
           '''echo '{"instances":[{"instance":"default"}],"issues":[{"severity":"warn","message":"m"}]}'\n''')
    rc, doc = cli(tmp_path, 'inventory', '--json')
    assert rc == 0 and doc['client'] == 'frc-contesting'
    assert [i['service'] for i in doc['instances']] == ['frc-spot-store', 'frc-dashboard']
    assert doc['issues'][0]['message'] == 'frc-dashboard: m'


def test_inventory_exits_0_when_a_service_is_missing(tmp_path):
    rc, doc = cli(tmp_path, 'inventory', '--json')
    assert rc == 0 and [i['severity'] for i in doc['issues']] == ['fail', 'fail']


def test_validate_fails_when_either_fails(tmp_path):
    script(tmp_path / 'frc-spot-store', '''echo '{"ok":true,"issues":[]}'\n''')
    script(tmp_path / 'frc-dashboard', '''echo '{"ok":false,"issues":[]}'; exit 1\n''')
    rc, doc = cli(tmp_path, 'validate', '--json')
    assert rc == 1 and doc['ok'] is False


def pin(tmp_path):
    return subprocess.run(['bash', str(ROOT / 'sigmond/scripts/cpu-affinity.sh'),
                           'frc-dashboard@.service'], capture_output=True, text=True,
                          env={**os.environ, 'FRC_SYSTEMD_DIR': str(tmp_path)})


def test_cpu_drop_in_is_copied_then_left_to_sigmond(tmp_path):
    ref = tmp_path / 'hs-uploader.service.d/smd-cpu-affinity.conf'
    ref.parent.mkdir()
    ref.write_text('[Service]\nCPUAffinity=2-7\n')
    own = tmp_path / 'frc-dashboard@.service.d/smd-cpu-affinity.conf'
    assert pin(tmp_path).returncode == 0 and 'CPUAffinity=2-7' in own.read_text()
    ref.write_text('[Service]\nCPUAffinity=3-7\n')      # its own copy follows
    assert pin(tmp_path).returncode == 0 and 'CPUAffinity=3-7' in own.read_text()
    own.write_text('# sigmond\n[Service]\nCPUAffinity=4-7\n')
    assert pin(tmp_path).returncode == 0 and 'CPUAffinity=4-7' in own.read_text()
