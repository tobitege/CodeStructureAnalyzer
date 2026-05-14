import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


def run_packaging_command(args, cwd):
    """Run packaging commands with captured output for reliable diagnostics."""
    with tempfile.TemporaryFile(mode='w+', encoding='utf-8', errors='replace') as log:
        result = subprocess.run(
            args,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        log.seek(0)
        output = log.read()
    assert result.returncode == 0, output


def test_wheel_includes_subpackages_and_cli_runs(tmp_path):
    """Wheel build/install smoke test for packaged runtime behavior."""
    repo_root = Path(__file__).resolve().parents[1]
    dist_dir = tmp_path / 'dist'
    install_dir = tmp_path / 'install'
    smoke_dir = tmp_path / 'smoke'
    dist_dir.mkdir()
    install_dir.mkdir()
    smoke_dir.mkdir()

    run_packaging_command(
        [
            sys.executable,
            '-m',
            'pip',
            'wheel',
            str(repo_root),
            '--no-deps',
            '-w',
            str(dist_dir),
        ],
        repo_root,
    )

    wheels = sorted(dist_dir.glob('csa-*.whl'))
    assert wheels, 'Expected a built csa wheel'
    wheel_path = wheels[-1]

    with zipfile.ZipFile(wheel_path) as wheel_zip:
        names = wheel_zip.namelist()
    assert any(name.startswith('csa/reporters/') for name in names)
    assert any(name.startswith('csa/retrieval/') for name in names)

    run_packaging_command(
        [
            sys.executable,
            '-m',
            'pip',
            'install',
            '--no-deps',
            '--target',
            str(install_dir),
            str(wheel_path),
        ],
        repo_root,
    )

    env = os.environ.copy()
    existing_pythonpath = env.get('PYTHONPATH', '')
    env['PYTHONPATH'] = (
        str(install_dir)
        if not existing_pythonpath
        else f'{install_dir}{os.pathsep}{existing_pythonpath}'
    )

    import_check = subprocess.run(
        [
            sys.executable,
            '-c',
            'import csa.reporters; import csa.retrieval; print("ok")',
        ],
        cwd=smoke_dir,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    assert import_check.returncode == 0, import_check.stderr

    help_check = subprocess.run(
        [sys.executable, '-m', 'csa.cli', '--help'],
        cwd=smoke_dir,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    assert help_check.returncode == 0, help_check.stderr
    assert 'Code Structure Analyzer' in help_check.stdout
