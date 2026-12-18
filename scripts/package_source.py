#!/usr/bin/env python3
"""Create a source-only ZIP from explicit paths, never runtime or build output."""
import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    '.gitignore', 'README.md', 'README.zh-CN.md', 'LICENSE',
    'PUBLISHING.md', 'PUBLISHING.zh-CN.md',
    'vision-stock-transfer.py', 'vision-upload.py', 'vision-netprobe.c', 'benchmark.py',
    'lan-file-share/README.md', 'lan-file-share/README.zh-CN.md',
    'lan-file-share/build.py', 'lan-file-share/lan_share.py',
    'lan-file-share/ShareModel.swift', 'lan-file-share/LANFileShareApp.swift',
    'lan-file-share/assets/share.css', 'lan-file-share/assets/share.js',
    'lan-file-share/tests/test_server.py', 'lan-file-share/tests/DesktopChecks.swift',
)
PATTERNS = ('docs/*.md', 'data/*.csv', 'data/*.json', 'data/*.jsonl', 'data/*.txt',
            'assets/*.svg', 'assets/*.png',
            'examples/*.swift', 'scripts/*.py', 'tests/*.py')


def source_files():
    paths = {ROOT/name for name in FILES}
    for pattern in PATTERNS:
        paths.update(ROOT.glob(pattern))
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'Expected a regular source file: {path}')
    return sorted(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT.parent/(ROOT.name+'.zip'))
    args = parser.parse_args()
    paths = source_files()
    output = args.output.resolve()
    if output in paths:
        parser.error('Output cannot replace a source file')
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, ROOT.name+'/'+str(path.relative_to(ROOT)))
    print(f'{output}: {len(paths)} source files')


if __name__ == '__main__':
    main()
