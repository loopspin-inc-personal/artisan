"""Build the isolated Windows app. Run build-test.cmd from the checkout."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import libusb_package
import psutil

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
WORK = SRC / 'build' / 'phase-test'
NAME = 'ArtisanPhaseTest'
EXE = NAME + '.exe'
TARGET = SRC / 'dist' / NAME


def check_closed():
    if any(p.info['name'] == EXE for p in psutil.process_iter(['name'])):
        sys.exit(f'Close {EXE} before rebuilding.')


def stage_sources(stage):
    # Copy working files, including uncommitted changes. Never edit the checkout.
    for package in ('artisanlib', 'plus', 'uic', 'proto', 'help'):
        shutil.copytree(SRC / package, stage / package,
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copy2(SRC / 'artisan.py', stage)

    def replace(file, old, new):
        path = stage / file
        text = path.read_text(encoding='utf-8')
        if text.count(old) != 1:
            sys.exit(f'Check the test-build override for {file}: expected one match for {old!r}')
        path.write_text(text.replace(old, new), encoding='utf-8')

    # Keep these identities stable across builds. Fail before packaging if an
    # upstream change would make the test copy share production settings.
    for old, new in [('Artisan', 'Artisan Phase Test'), ('ArtisanViewer', 'Artisan Phase Test Viewer'),
                     ('artisan-scope', 'artisan-phase-test'), ('artisan-scope.org', 'artisan-phase-test.local')]:
        replace('artisanlib/util.py', f"= '{old}'\n", f"= '{new}'\n")
    docs = 'QStandardPaths.StandardLocation.DocumentsLocation\n    )[0]'
    replace('artisanlib/util.py', docs, docs + " + '/Artisan Phase Test'")
    replace('plus/config.py', "app_name: Final[str] = 'artisan.plus'",
            "app_name: Final[str] = 'artisan.plus.phase-test'")
    replace('artisanlib/mqttport.py', "'artisan.mqtt'", "'artisan.mqtt.phase-test'")
    replace('artisan.py', "os.environ['OMP_NUM_THREADS']",
            "os.environ['MPLCONFIGDIR'] = os.path.join(os.environ['LOCALAPPDATA'], 'artisan-phase-test', 'mpl')\n"
            "os.environ['OMP_NUM_THREADS']")
    main = 'artisanlib/main.py'
    replace(main, '9068bd2fa8e54945a6be1f1a0a589e92', 'a6749aacc3924951b6489010b202d2e8')
    replace(main, '9068bd2fa8e54945a6be1f1a0a589e93', '82a0cbd90aa64f6fabb86fa3fac46492')
    replace(main, r"'\\artisan.exe'", r"'\\ArtisanPhaseTest.exe'")
    if (stage / 'artisanlib/live_phases.py').is_file():
        replace(main, "'LivePhaseBar',False", "'LivePhaseBar',True")
        replace('artisanlib/canvas.py', 'self.live_phases:bool = False', 'self.live_phases:bool = True')


def freeze(stage):
    # Use the Windows runtime hook and dynamic imports from artisan-win.spec.
    imports = ('matplotlib.backends.backend_pdf', 'matplotlib.backends.backend_svg',
               'scipy.spatial.transform._rotation_groups', 'scipy.special.cython_special',
               'scipy._lib.messagestream', 'pywintypes', 'win32cred', 'win32timezone',
               'babel.numbers', 'importlib_resources', 'winrt.windows.foundation.collections')
    os.environ['PATH'] = str(Path(libusb_package.__file__).parent) + os.pathsep + os.environ['PATH']
    subprocess.run([
        sys.executable, '-m', 'PyInstaller', '--windowed', '--onedir', '--noupx',
        '--name', NAME, '--optimize', '2', '--icon', SRC / 'artisan.ico',
        '--runtime-hook', SRC / 'pyinstaller_hooks/rthooks/pyi_rth_mplconfig.py',
        '--collect-data', 'bleak', '--collect-binaries', 'bleak',
        *(f'--hidden-import={module}' for module in imports),
        *(f'--exclude-module={module}' for module in
          ('tkinter', 'pytest', 'setuptools', 'matplotlib.tests', 'numpy.tests', 'scipy.tests')),
        'artisan.py',
    ], cwd=stage, check=True)
    return stage / 'dist' / NAME


def copy_resources(out):
    site = Path(sys.prefix) / 'Lib/site-packages'
    shutil.copytree(SRC / 'includes', out, dirs_exist_ok=True)
    shutil.copytree(SRC / 'Wheels', out / 'Wheels')
    for file in ['artisan.png', 'README.txt', *SRC.glob('artisan*.ico')]:
        shutil.copy2(SRC / file, out)
    shutil.copy2(ROOT / 'LICENSE', out / 'LICENSE.txt')
    shutil.copy2(SRC / 'test/data/profile1.alog', out / 'Sample roast.alog')
    translations = out / 'translations'
    translations.mkdir()
    for folder, pattern in [(SRC / 'translations', '*.qm'), (site / 'PyQt6/Qt6/translations', 'qtbase_*.qm')]:
        for file in folder.glob(pattern):
            shutil.copy2(file, translations)
    yocto = out / '_internal/yoctopuce/cdll'
    yocto.mkdir(exist_ok=True, parents=True)
    shutil.copy2(site / 'yoctopuce/cdll/yapi64.dll', yocto)
    shutil.copy2(ROOT / 'tools/phase-test.txt', out / 'Start here.txt')


def publish(out):
    check_closed()
    TARGET.parent.mkdir(exist_ok=True)
    backup = WORK / 'previous'
    if TARGET.exists():
        if not (TARGET / EXE).is_file() or TARGET.is_junction() or TARGET.is_symlink():
            sys.exit(f'Unexpected build directory: {TARGET}')
        if backup.exists():
            if backup.resolve() != WORK.resolve() / 'previous' or not (backup / EXE).is_file():
                sys.exit(f'Unexpected backup directory: {backup}')
            shutil.rmtree(backup)
        TARGET.rename(backup)
        try:
            out.rename(TARGET)
        except OSError:
            backup.rename(TARGET)
            raise
    else:
        out.rename(TARGET)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Build and verify without replacing the test app')
    parser.add_argument('--no-pause', action='store_true', help='Return immediately on failure in the CMD launcher')
    args = parser.parse_args()
    if not args.check:
        check_closed()
    with TemporaryDirectory(dir=WORK) as tmp:
        stage = Path(tmp)
        stage_sources(stage)
        out = freeze(stage)
        copy_resources(out)
        subprocess.run([out / EXE, '--Version'], cwd=out, check=True, timeout=60)
        if not args.check:
            publish(out)
    print('Build verified. No files deployed.' if args.check else f'Built {TARGET / EXE}')
