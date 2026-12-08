# Game assets: sources, credits, licenses

All assets are stored in the package (`src/same_planets/assets/`) and are not downloaded while the
game runs.

## Planet textures

**Source**: Solar System Scope, <https://www.solarsystemscope.com/textures/>

**License**: Creative Commons Attribution 4.0 International (CC BY 4.0),
<https://creativecommons.org/licenses/by/4.0/>. The source page as of 2026-12-05:
"Distributed under Attribution 4.0 International license: You may use, adapt, and share these
textures for any purpose, even commercially." `tools/prepare_textures.py` checks automatically
that this text is present before every download.

**Attribution**: Planet textures by Solar System Scope
(<https://www.solarsystemscope.com/textures/>), licensed under CC BY 4.0. Resized for this game;
subtle details added to the Saturn, Uranus and Neptune maps.

**Note from the source**: the textures are based on NASA data and imagery; areas not yet mapped
are filled with invented relief, and the colours are somewhat saturated. In other words, these are
real planet maps with artistic processing.

| File in the package | Original | Planet | Texture kind | Downloaded | Changes |
|---------------------|----------|--------|--------------|------------|---------|
| `textures/mercury.jpg` | `2k_mercury.jpg` | Mercury | real map | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512 |
| `textures/venus.jpg` | `2k_venus_atmosphere.jpg` | Venus (cloud cover) | real map | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512 |
| `textures/earth.jpg` | `2k_earth_daymap.jpg` | Earth | real map | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512 |
| `textures/mars.jpg` | `2k_mars.jpg` | Mars | real map | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512 |
| `textures/jupiter.jpg` | `2k_jupiter.jpg` | Jupiter | real map | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512 |
| `textures/saturn.jpg` | `2k_saturn.jpg` | Saturn | real map with added details | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512; procedural details of our own (spots, swirls) added for visible rotation, strength 0.12 |
| `textures/uranus.jpg` | `2k_uranus.jpg` | Uranus | real map with added details | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512; procedural details of our own (spots, swirls) added for visible rotation, strength 0.195 |
| `textures/neptune.jpg` | `2k_neptune.jpg` | Neptune | real map with added details | 2026-12-05 | resized from 2048 × 1024 to 1024 × 512; procedural details of our own (spots, swirls) added for visible rotation, strength 0.35 (the maximum allowed; a dark map) |
| `textures/saturn_ring.png` | `2k_saturn_ring_alpha.png` | Saturn's rings | real map | 2026-12-05 | resized from 2048 × 125 to 1024 × 62, transparency kept |

**Added details.** Rotation counts as visible if, over half a turn, the frame of a 64 px sphere
changes on average by at least 4 of 255 brightness levels. Maps that do not reach the target of
4.5 (with a margin) get barely visible wavy brightness variations and oval spots, periodic along
the longitude and deterministic (the seed is the planet's name). The detail strength starts at
0.12 and grows only as much as needed, but not above 0.35. Frame change over half a turn,
before → after: Saturn 1.3 → 5.3; Uranus 0.0 → 4.6; Neptune 1.5 → 4.2. For comparison, unchanged:
Earth 21.0, Mars 13.8, Venus 9.1, Mercury 8.5, Jupiter 5.8. These changes were made within this
project and are stated here, as CC BY 4.0 requires.

## Fonts

**Source**: DejaVu Fonts 2.37, archive
<https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.zip>,
downloaded 2026-12-05.

**License**: fonts © Bitstream (Bitstream Vera license), DejaVu changes are in the public domain,
glyphs from Arev © Tavmjong Bah. Reproduction and distribution are allowed, including as part of
larger software packages, provided the license text is kept. The full text is in
`src/same_planets/assets/fonts/LICENSE-DejaVu.txt` (the `LICENSE` file from the archive,
unchanged).

| File in the package | Original in the archive | Changes |
|---------------------|-------------------------|---------|
| `fonts/DejaVuSans.ttf` | `ttf/DejaVuSans.ttf` | unchanged |
| `fonts/DejaVuSans-Bold.ttf` | `ttf/DejaVuSans-Bold.ttf` | unchanged |
| `fonts/LICENSE-DejaVu.txt` | `LICENSE` | renamed only |

## Reproducing

```bash
uv run python tools/prepare_textures.py mercury venus earth mars jupiter saturn uranus neptune saturn_ring
# or offline, from originals already downloaded:
uv run python tools/prepare_textures.py --reuse mercury venus earth mars jupiter saturn uranus neptune saturn_ring
```

The originals are kept in `assets_src/` (not tracked by Git), the resized copies in
`src/same_planets/assets/textures/`.
