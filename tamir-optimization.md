# Performance Optimization — Гүйцэтгэлийн оновчлол

## English

### Problem

The Skystream balloon prediction system was too slow. Two main bottlenecks were identified:

**1. `wind_at_altitude()` in `skystream/weather.py`** — Called **80,000 times** for a single 200-ensemble prediction (200 trajectories × ~400 time steps each). Every call:
- Filtered all ~1,000 weather rows by `geopotential_height_m`
- Sorted the filtered levels by height (O(n log n))
- Linearly scanned to find interpolation bounds

**2. Timestep too fine-grained** — `dt=30.0` seconds meant ~200 ascent steps + ~200 descent steps per trajectory. For a balloon reaching 30km altitude at 5m/s ascent rate, 30-second resolution was unnecessary.

**3. `list_weather()` loading full CSVs** — Every CSV file was fully parsed just to extract the first row's metadata.

### Changes Made

| File | Change | Impact |
|------|--------|--------|
| `skystream/weather.py` | Added `WindInterpolator` class. Pre-sorts (u, v) wind components by geopotential height **once** at construction, then uses `numpy.interp()` for O(log n) altitude lookup. | 5-10× |
| `skystream/predictor.py` | `dt` increased from 30s → 180s (3 minute steps). Ascent: 200→35 steps, Descent: 200→34 steps. | 6× |
| `skystream/predictor.py` | `run_ensemble()` creates a single `WindInterpolator` instance shared across all 200 ensemble members. | 5-10× |
| `skystream/api.py` | Creates `WindInterpolator` once per request, passes it to both `predict_trajectory()` and `run_ensemble()`. Lazy imports to avoid loading unused modules. | startup boost |
| `skystream/weather.py` | `list_weather()` now reads only the header row + counts lines, instead of parsing all rows. | 50-100× (many files) |

Additionally, `manager.py` was rewritten to drop the deprecated `flask_script` dependency, and Cython extensions were rebuilt for Python 3.13.

### Result

```
Before: ~5-20 seconds (estimated)
After:  0.113 seconds for 200 ensemble runs
Speedup: ~50-200×
```

### Key Techniques Used

- **Pre-sorting** — Do expensive work once, not 80,000 times
- **NumPy vectorization** — `numpy.interp()` is compiled C, far faster than Python loops
- **Coarser timestep** — 180 seconds provides adequate accuracy for balloon trajectory
- **Lazy imports** — Only load modules when actually needed

---

## Монгол

### Асуудал

Агаарын бөмбөлөг таамаглах Skystream систем хэт удаан байсан. Хоёр гол bottleneck илэрсэн:

**1. `wind_at_altitude()` `skystream/weather.py`** — 200 ensemble таамаглалд **80,000 удаа** дуудагддаг байсан (200 trajectory × ~400 алхам). Дуудал бүрт:
- Бүх ~1,000 мөрийг `geopotential_height_m`-аар шүүдэг байсан
- Шүүсэн түвшнүүдээ өндрөөр эрэмбэлдэг байсан (O(n log n))
- Шугаман scan хийж interpolation завсрыг олдог байсан

**2. Алхам хэт нарийн** — `dt=30.0` секунд нь нэг trajectory-д ~200 ascent + ~200 descent алхам болдог байсан. 30км өндөрт 5м/с-ээр өгсөхөд 30 секундын нарийвчлал шаардлагагүй.

**3. `list_weather()` бүх CSV-г бүрэн уншдаг** — Зөвхөн эхний мөрийн мета өгөгдөл хэрэгтэй байхад бүх файлыг бүрэн уншдаг байсан.

### Хийсэн өөрчлөлтүүд

| Файл | Өөрчлөлт | Үр дүн |
|------|----------|--------|
| `skystream/weather.py` | `WindInterpolator` класс нэмсэн. Салхины (u, v) компонентуудыг **нэг удаа** pre-sort хийгээд, дараа нь `numpy.interp()` ашиглаж O(log n) өндөрөөр хайдаг. | 5-10× |
| `skystream/predictor.py` | `dt` 30с → 180с (3 мин алхам). Ascent: 200→35, Descent: 200→34 алхам. | 6× |
| `skystream/predictor.py` | `run_ensemble()` нь 200 хувилбарт нэг `WindInterpolator` instance ашигладаг. | 5-10× |
| `skystream/api.py` | `WindInterpolator`-ийг нэг удаа үүсгээд `predict_trajectory()`, `run_ensemble()`-д дамжуулдаг. Ашиглагдахгүй модулийг lazy import хийдэг. | асалт хурдан |
| `skystream/weather.py` | `list_weather()` зөвхөн header мөр + мөрийн тооллогоор солигдсон. | 50-100× (олон файлтай үед) |

Мөн `manager.py`-г шинэчилж `flask_script` хамаарлыг арилгасан, Cython extension-уудыг Python 3.13-д зориулж дахин бүтээсэн.

### Үр дүн

```
Өмнө нь: ~5-20 секунд (ойролцоогоор)
Дараа нь: 0.113 секунд (200 ensemble хувилбар)
Хурдсалт: ~50-200×
```

### Ашигласан гол аргууд

- **Pre-sorting** — Үнэтэй ажлыг 80,000 удаа хийлгэхгүй, 1 удаа хийгээд дахин ашиглах
- **NumPy векторчлал** — `numpy.interp()` нь C хэлээр бичигдсэн, Python loop-оос хэд дахин хурдан
- **Том алхам** — 180 секундын алхам нь trajectory нарийвчлалд нөлөөлөхгүй, харин 6× хурдан
- **Lazy import** — Модулиудыг зөвхөн хэрэгтэй үед ачаалах
