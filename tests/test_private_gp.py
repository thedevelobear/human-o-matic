"""Round trips of the real `.gp` files in `private/gp/`, which are never committed (ADR 0007).
Skips when the folder is missing or empty. A failure names a file by its place in the folder."""

from pathlib import Path

import pytest

from gp_files import what_it_says
from human_o_matic.guitarpro.gpif import read_gp, write_gp

PRIVATE_GP = Path(__file__).resolve().parents[1] / "private" / "gp"


@pytest.mark.private
def test_real_files_say_the_same_once_read_and_written() -> None:
    """Both by the app's own model and by a reading of the XML that shares nothing with it."""
    files = sorted(PRIVATE_GP.glob("*.gp"))
    if not files:
        pytest.skip("no .gp files in private/gp/")
    for place, path in enumerate(files):
        data = path.read_bytes()
        song, unread = read_gp(data)
        assert unread == (), f"file {place}"
        written = write_gp(song)
        assert read_gp(written) == (song, ()), f"file {place}"
        before, after = list(what_it_says(data)), list(what_it_says(written))
        assert len(before) == len(after) > 0, f"file {place}"
        for said, again in zip(before, after, strict=True):
            assert said == again, f"file {place}"
