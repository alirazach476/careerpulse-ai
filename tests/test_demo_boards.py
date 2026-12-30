"""Sandbox boards are dropped; companies whose name holds the word are not."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from remove_demo_ads import BOARD


@pytest.mark.parametrize("url", ["https://jobs.gem.com/atssandboxyello-co/a", "https://jobs.gem.com/y-combinator-sandbox/a", "https://jobs.gem.com/belli-test1/a"])
def test_demo(url):
    assert BOARD.search(url)


@pytest.mark.parametrize("url", ["https://jobs.lever.co/sandboxvr/8", "https://jobs.ashbyhq.com/sandboxaq/1", "https://testlio.com/jobs/1"])
def test_real(url):
    assert not BOARD.search(url)
