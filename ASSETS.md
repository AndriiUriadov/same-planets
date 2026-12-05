# Ресурси гри: джерела, авторство, ліцензії

Усі ресурси зберігаються в пакеті (`src/same_planets/assets/`) і не завантажуються під час гри.

## Текстури планет

**Джерело**: Solar System Scope, <https://www.solarsystemscope.com/textures/>

**Ліцензія**: Creative Commons Attribution 4.0 International (CC BY 4.0),
<https://creativecommons.org/licenses/by/4.0/>. Сторінка джерела станом на 2026-12-05:
«Distributed under Attribution 4.0 International license: You may use, adapt, and share these
textures for any purpose, even commercially.» Наявність цього тексту автоматично перевіряє
`tools/prepare_textures.py` перед кожним завантаженням.

**Зазначення авторства**: Planet textures by Solar System Scope
(<https://www.solarsystemscope.com/textures/>), licensed under CC BY 4.0. Resized for this game; subtle details added to the Saturn, Uranus
and Neptune maps.

**Примітка джерела**: текстури створено на основі даних і знімків NASA; ділянки, які ще не
нанесено на карти, заповнено вигаданим рельєфом, а кольори дещо насичено. Тобто це справжні
карти планет із художньою обробкою.

| Файл у пакеті | Оригінал | Планета | Вид текстури | Завантажено | Зміни |
|---------------|----------|---------|--------------|-------------|-------|
| `textures/mercury.jpg` | `2k_mercury.jpg` | Меркурій | справжня карта | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512 |
| `textures/venus.jpg` | `2k_venus_atmosphere.jpg` | Венера (хмарний покрив) | справжня карта | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512 |
| `textures/earth.jpg` | `2k_earth_daymap.jpg` | Земля | справжня карта | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512 |
| `textures/mars.jpg` | `2k_mars.jpg` | Марс | справжня карта | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512 |
| `textures/jupiter.jpg` | `2k_jupiter.jpg` | Юпітер | справжня карта | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512 |
| `textures/saturn.jpg` | `2k_saturn.jpg` | Сатурн | справжня карта з доданими деталями | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512; додано власні процедурні деталі (плями, вихори) для помітного обертання, сила 0,12 |
| `textures/uranus.jpg` | `2k_uranus.jpg` | Уран | справжня карта з доданими деталями | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512; додано власні процедурні деталі (плями, вихори) для помітного обертання, сила 0,195 |
| `textures/neptune.jpg` | `2k_neptune.jpg` | Нептун | справжня карта з доданими деталями | 2026-12-05 | зменшено з 2048 × 1024 до 1024 × 512; додано власні процедурні деталі (плями, вихори) для помітного обертання, сила 0,35 (найбільша допустима; темна карта) |
| `textures/saturn_ring.png` | `2k_saturn_ring_alpha.png` | кільця Сатурна | справжня карта | 2026-12-05 | зменшено з 2048 × 125 до 1024 × 62, прозорість збережено |

**Додані деталі**. Обертання вважається
помітним, якщо кадр сфери діаметром 64 px за пів оберту змінюється в середньому щонайменше на 4
з 255 рівнів яскравості. Карти, що не досягають цілі 4,5 (з запасом), отримують ледь помітні
хвилясті збурення яскравості й овальні плями, періодичні вздовж довготи й детерміновані (seed —
назва планети). Сила деталей починається з 0,12 і зростає лише наскільки потрібно, але не
більше 0,35. Зміна кадру за пів оберту до → після: Сатурн 1,3 → 5,3; Уран 0,0 → 4,6;
Нептун 1,5 → 4,2. Для порівняння, без змін: Земля 21,0, Марс 13,8, Венера 9,1, Меркурій 8,5,
Юпітер 5,8. Ці зміни зроблено в межах цього проєкту й позначено тут, як вимагає CC BY 4.0.

## Шрифти

**Джерело**: DejaVu Fonts 2.37, архів
<https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.zip>,
завантажено 2026-12-05.

**Ліцензія**: шрифти © Bitstream (ліцензія Bitstream Vera), зміни DejaVu — суспільне надбання,
гліфи з Arev © Tavmjong Bah. Дозволено відтворювати й поширювати, зокрема у складі більших
програмних пакетів, за умови збереження тексту ліцензії. Повний текст — у
`src/same_planets/assets/fonts/LICENSE-DejaVu.txt` (файл `LICENSE` з архіву без змін).

| Файл у пакеті | Оригінал в архіві | Зміни |
|---------------|-------------------|-------|
| `fonts/DejaVuSans.ttf` | `ttf/DejaVuSans.ttf` | без змін |
| `fonts/DejaVuSans-Bold.ttf` | `ttf/DejaVuSans-Bold.ttf` | без змін |
| `fonts/LICENSE-DejaVu.txt` | `LICENSE` | лише перейменовано |

## Відтворення

```bash
uv run python tools/prepare_textures.py mercury venus earth mars jupiter saturn uranus neptune saturn_ring
# або без мережі, з уже завантажених оригіналів:
uv run python tools/prepare_textures.py --reuse mercury venus earth mars jupiter saturn uranus neptune saturn_ring
```

Оригінали зберігаються в `assets_src/` (не відстежується Git), зменшені копії — у
`src/same_planets/assets/textures/`.
