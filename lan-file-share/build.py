#!/usr/bin/env python3
"""Build the local macOS app using Xcode Command Line Tools and system frameworks."""
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
APP = BASE/'LANFileShare.app'
contents = APP/'Contents'
macos = contents/'MacOS'
resources = contents/'Resources'
macos.mkdir(parents=True, exist_ok=True)
(resources/'lan-file-share'/'assets').mkdir(parents=True, exist_ok=True)
architecture = 'arm64' if platform.machine() == 'arm64' else 'x86_64'
subprocess.run(['xcrun', 'swiftc', '-parse-as-library', '-swift-version', '5', '-O',
    '-target', architecture+'-apple-macosx13.0', '-module-cache-path', str(BASE/'lan-file-share'/'build-cache'),
    str(HERE/'ShareModel.swift'), str(HERE/'LANFileShareApp.swift'),
    '-o', str(macos/'LANFileShare')], check=True)
shutil.copy2(BASE/'vision-stock-transfer.py', resources/'vision-stock-transfer.py')
shutil.copy2(HERE/'lan_share.py', resources/'lan-file-share'/'lan_share.py')
for asset in ('share.css', 'share.js'):
    shutil.copy2(HERE/'assets'/asset, resources/'lan-file-share'/'assets'/asset)
info = {'CFBundleExecutable': 'LANFileShare', 'CFBundleIdentifier': 'local.visionprothunderbolt.lanfileshare',
    'CFBundleName': 'LAN File Share', 'CFBundleDisplayName': 'LAN File Share',
    'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1', 'CFBundleShortVersionString': '1.0',
    'LSMinimumSystemVersion': '13.0', 'LSApplicationCategoryType': 'public.app-category.utilities',
    'NSHighResolutionCapable': True, 'NSPrincipalClass': 'NSApplication',
    'NSLocalNetworkUsageDescription': 'Let nearby devices browse and download the folder you choose to share.',
    'CFBundleDocumentTypes': [{'CFBundleTypeName': 'Shared folder', 'CFBundleTypeRole': 'Viewer',
                              'LSHandlerRank': 'Alternate', 'LSItemContentTypes': ['public.folder']}]}
(contents/'Info.plist').write_bytes(plistlib.dumps(info, sort_keys=False))
subprocess.run(['/usr/bin/codesign', '--force', '--deep', '--sign', '-', str(APP)], check=True)
print(APP)
if '--checks' in sys.argv:
    checks = HERE/'build-cache'/'desktop-checks'
    subprocess.run(['xcrun', 'swiftc', '-parse-as-library', '-swift-version', '5',
        '-D', 'LAN_SHARE_CHECKS', '-module-cache-path', str(HERE/'build-cache'),
        str(HERE/'ShareModel.swift'), str(HERE/'LANFileShareApp.swift'),
        str(HERE/'tests'/'DesktopChecks.swift'), '-o', str(checks)], check=True)
    print(checks)
