"""Test settings: no background model warm-up inside test apps (it would slow every test app start)."""
import os

os.environ["PREWARM_COUNTRIES"] = ""
