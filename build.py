"""Build script for creating the MonthlyFinanceTracker standalone executable.

Usage:
    python build.py

This script invokes PyInstaller to create a single-file Windows executable.
The output is placed in the `dist/` directory as `MonthlyFinanceTracker.exe`.

Prerequisites:
    pip install pyinstaller

Alternative manual build command:
    pyinstaller --onefile --windowed --name MonthlyFinanceTracker src/app.py
"""

import subprocess
import sys
from pathlib import Path


def build() -> int:
    """Run PyInstaller with the project's build.spec configuration.

    Returns:
        The process exit code (0 for success).
    """
    root_dir = Path(__file__).parent
    spec_file = root_dir / "build.spec"

    if not spec_file.exists():
        print(f"Error: build.spec not found at {spec_file}")
        return 1

    print("Building MonthlyFinanceTracker executable...")
    print(f"  Spec file: {spec_file}")
    print(f"  Output directory: {root_dir / 'dist'}")
    print()

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        str(spec_file),
        "--distpath", str(root_dir / "dist"),
        "--workpath", str(root_dir / "build"),
        "--clean",
    ]

    result = subprocess.run(cmd, cwd=str(root_dir))

    if result.returncode == 0:
        exe_path = root_dir / "dist" / "MonthlyFinanceTracker.exe"
        print()
        print(f"Build successful!")
        print(f"  Executable: {exe_path}")
        print(f"  Size: {exe_path.stat().st_size / (1024 * 1024):.1f} MB")
    else:
        print()
        print("Build failed. Check the output above for errors.")

    return result.returncode


if __name__ == "__main__":
    sys.exit(build())
