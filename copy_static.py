"""Copies static/ into public/static/ (Vercel serves static files from public/).

Run `python copy_static.py` after you edit anything in the static folder
if you deploy to Vercel. Local runs and Render do not need this.
"""
import shutil
from pathlib import Path

root = Path(__file__).parent
shutil.copytree(root / "static", root / "public" / "static", dirs_exist_ok=True)
print("Copied static/ to public/static/")
