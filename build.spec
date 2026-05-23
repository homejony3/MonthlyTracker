# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec file for Monthly Finance Tracker.

Build command:
    pyinstaller build.spec

This produces a single standalone Windows executable that includes
all necessary tkinter and SQLite dependencies.
"""

import sys
from pathlib import Path

block_cipher = None

# Project root directory
ROOT_DIR = Path(SPECPATH)

a = Analysis(
    [str(ROOT_DIR / 'src' / 'app.py')],
    pathex=[str(ROOT_DIR)],
    binaries=[],
    datas=[],
    hiddenimports=[
        # tkinter modules (ensure all submodules are bundled)
        'tkinter',
        'tkinter.ttk',
        'tkinter.messagebox',
        'tkinter.filedialog',
        'tkinter.simpledialog',
        # SQLite (included in Python stdlib but ensure it's bundled)
        'sqlite3',
        '_sqlite3',
        # decimal module for monetary calculations
        'decimal',
        # dataclasses used for models
        'dataclasses',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude unnecessary modules to reduce executable size
        'matplotlib',
        'numpy',
        'pandas',
        'scipy',
        'PIL',
        'cv2',
        'torch',
        'tensorflow',
        'unittest',
        'pytest',
        'hypothesis',
        'pytest_mock',
        'pytest_cov',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='MonthlyFinanceTracker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # --windowed: no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
