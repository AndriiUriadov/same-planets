"""Boards for an explicit (seed, planet count) never change (feature 004: FR-014, SC-010).

The default planet count changed from 6 to 5 in version 0.4.0; only the default moved, the
generator did not. These digests were taken from version 0.3.0 before that change.
"""

import hashlib

import pytest

from same_planets.core.generator import generate_board

# Fixed from version 0.3.0 (seeds 0 ... 999 per planet count); never change.
DIGESTS = {
    3: "76d90b47ef227f9e471a035914dc42eadc9a154bc7da8b67a93dc9a261727c59",
    4: "c2561328757583ef784d98bc3b9e62b281ebca64189075f3094a9ff5e631fdff",
    5: "1d89e1e39b6dc61c6b5f332bc792388e818c7733fe6ec3a057e53671bdfd1c20",
    6: "a4206fde469716baa770520a119722a4396f7b0eba1239e6d0a5dd90037269a3",
    7: "03e42cc3b1da76e9e55343ea791b449388c4204ea4c42c77ffce42b600a19cde",
    8: "dfcd8f2e6377d3d64871b7d3898592200af7c78a3a0b241f1741a656edeabadb",
}


@pytest.mark.parametrize("count", sorted(DIGESTS))
def test_boards_are_the_same_as_in_version_0_3_0(count):
    digest = hashlib.sha256()
    for seed in range(1000):
        board = generate_board(seed, planet_count=count)
        digest.update(repr(tuple(tuple(int(p) for p in col) for col in board.columns)).encode())
    assert digest.hexdigest() == DIGESTS[count]
