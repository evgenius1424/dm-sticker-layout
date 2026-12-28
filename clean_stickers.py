#!/usr/bin/env python3
"""Run the packaged sticker cleaner from the repository root."""
from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).parent / 'skills/dm-sticker-layout/scripts/clean_stickers.py'), run_name='__main__')
