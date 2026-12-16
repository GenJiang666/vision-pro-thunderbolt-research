#!/usr/bin/env python3
"""Create tiny synthetic UI fixtures, not a real video or benchmark dataset."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
args = parser.parse_args()
root = args.directory.expanduser().resolve()
root.mkdir(parents=True, exist_ok=True)
(root/'Videos').mkdir(exist_ok=True)
(root/'Documents').mkdir(exist_ok=True)
(root/'Videos'/'Notes.txt').write_text('This file lives in a subfolder.\n')
(root/'Read me.txt').write_text('Synthetic LAN File Share UI fixtures.\n')
(root/'Shooting plan.pdf').write_bytes(b'%PDF-1.4\nSynthetic UI fixture only\n')
(root/'Sunset.mp4').write_bytes(bytes(range(256))*4096)
(root/'Inventory.csv').write_text('name,bytes\nsunset,1048576\n')
print(root)
