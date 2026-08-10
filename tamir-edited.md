# Skystream — хийсэн өөрчлөлтүүд

## Асуудал
- `skystream-webapp runserver` гэхэд GUI гарч ирдэггүй байсан — зөвхөн JSON API-тай backend байсан
- `data/` хавтас хоосон, салхины өгөгдөл байхгүй
- UI (`manager.py:33-45`) байсан ч `UI_DIR` тохируулаагүй, UI файлууд байхгүй

## Шинээр нэмсэн файлууд

### `skystream/weather.py` — Цаг агаар татах модуль
- **Open-Meteo API** (free, API key хэрэггүй) ашиглаж GFS моделын цаг агаарын дата татдаг
- 15 даралтын түвшинд (1000→10 hPa) салхины хурд/чиглэл, температур, геопотенциал өндөр
- CSV файл болгон хадгалах/унших
- 3 хоногийн цаг агаарын мэдээг цаг тутамд авдаг → ~1000+ мөр өгөгдөл
- `wind_at_altitude(rows, timestamp, altitude)` — өгөгдсөн өндөрт салхины u,v компонентийг интерполяциддаг

### `skystream/predictor.py` — Агаарын бөмбөлөг таамаглах модуль
- **`predict_trajectory()`** — нэг траекторийг тооцоолно (ascent + descent)
- **`run_ensemble()`** — 200 удаа Monte Carlo симуляци (ascent_rate, burst_altitude, descent_rate-ийг Gaussian-аар санамсаргүй өөрчилж тооцоолно)
- **`format_heatmap_data()`** — буух цэгүүдийг heatmap формат руу хөрвүүлнэ
- Салхины өгөгдлийг CSV-ийн өндөр/цаг хугацаанаас интерполяци хийдэг

### `ui/` — Web Frontend (GUI)
- **`index.html`** — Leaflet газрын зураг, sidebar (Weather/Prediction хуудас), right panel
- **`app.js`** — бүх логик: weather download, weather list/select/delete, prediction, heatmap, trajectory зурах
- **`style.css`** — Dark sidebar, responsive layout, toast notification, stat cards

## Өөрчлөгдсөн файлууд

### `skystream/api.py` — 6 шинэ API endpoint нэмсэн
| Endpoint | Method | Тайлбар |
|---|---|---|
| `/api/v1/weather/download` | POST | Open-Meteo-с цаг агаар татаж CSV хадгална |
| `/api/v1/weather/list` | GET | Хадгалсан CSV файлуудын жагсаалт |
| `/api/v1/weather/view` | GET | Тухайн CSV файлын бүх мөр |
| `/api/v1/weather/delete` | POST | CSV файл устгах |
| `/api/v1/predict` | POST | Цаг агаарын дата ашиглан бөмбөлөг таамаглах |

### `skystream/manager.py` — 1 мөр
- `app.config.setdefault('UI_DIR', ...)` — UI файлуудыг автоматаар serve хийх

### `ui/` — GUI-г англи хэл рүү хөрвүүлсэн
- Бүх label, button, placeholder, popup, toast, статистик англиар

## Техникийн шийдвэрүүд

**Open-Meteo API**: Анх `pressure_level` параметрээр дата татах гэсэн боловч API ажиллахгүй байсан. Оронд нь `hourly` параметрт `wind_speed_1000hPa`, `wind_speed_925hPa` гэх мэтээр тусдаа variable-уудаар дамжуулан авсан.

**Skystream-ийн анхны predict engine**: Анхны Skystream нь GRIB binary файл (NOAA-с татдаг, ~9.5GB) ашигладаг. Бидэнд том файл хэрэггүй тул Open-Meteo-с татсан CSV-тэй ажилладаг хялбарчилсан predict модуль хийсэн.

## Ажилуулах
```bash
skystream-webapp runserver
# http://localhost:5000/ нээх
```

## Cache issue
Cache-ийг устгахын тулд:
python -m skystream.manager
гэж ажлуулсны дараа апп-аа ажлуулна.
skystream-webapp runserver
