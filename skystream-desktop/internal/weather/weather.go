package weather

import (
	"encoding/csv"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"math"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"time"
)

const (
	openMeteoBase = "https://api.open-meteo.com/v1/gfs"
)

// PressureLevels mirrors the pressure levels used by the Python predictor.
var PressureLevels = []int{1000, 925, 850, 700, 500, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10}

// Row is a single weather record for one (time, pressure level) pair.
type Row struct {
	Timestamp           string   `json:"timestamp"`
	PressureHPa         int      `json:"pressure_hPa"`
	TemperatureC        *float64 `json:"temperature_c"`
	WindSpeedMS         *float64 `json:"wind_speed_ms"`
	WindDirectionDeg    *float64 `json:"wind_direction_deg"`
	GeopotentialHeightM *float64 `json:"geopotential_height_m"`
	LocationName        string   `json:"location_name"`
	Latitude            float64  `json:"latitude"`
	Longitude           float64  `json:"longitude"`
}

// FileInfo describes a stored weather CSV file.
type FileInfo struct {
	Filename     string   `json:"filename"`
	Size         int64    `json:"size"`
	Modified     string   `json:"modified"`
	RowCount     int      `json:"row_count"`
	LocationName string   `json:"location_name"`
	Latitude     *float64 `json:"latitude"`
	Longitude    *float64 `json:"longitude"`
}

// GetWeatherDir returns the weather data directory, creating it if needed.
func GetWeatherDir() (string, error) {
	home, err := os.UserHomeDir()
	if err != nil {
		return "", err
	}
	dir := filepath.Join(home, ".skystream", "weather_data")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	return dir, nil
}

// GetWeatherPath returns the absolute path for a stored weather filename.
func GetWeatherPath(filename string) string {
	dir, err := GetWeatherDir()
	if err != nil {
		return filename
	}
	return filepath.Join(dir, filepath.Base(filename))
}

func buildHourlyVars() []string {
	vars := make([]string, 0, len(PressureLevels)*4)
	for _, p := range PressureLevels {
		vars = append(vars,
			fmt.Sprintf("wind_speed_%dhPa", p),
			fmt.Sprintf("wind_direction_%dhPa", p),
			fmt.Sprintf("geopotential_height_%dhPa", p),
			fmt.Sprintf("temperature_%dhPa", p),
		)
	}
	return vars
}

// FetchWeather downloads a 3-day GFS forecast for the given coordinates.
func FetchWeather(lat, lon float64) (map[string]any, error) {
	params := url.Values{}
	params.Set("latitude", strconv.FormatFloat(lat, 'f', -1, 64))
	params.Set("longitude", strconv.FormatFloat(lon, 'f', -1, 64))
	params.Set("hourly", joinComma(buildHourlyVars()))
	params.Set("timezone", "auto")
	params.Set("forecast_days", "3")

	reqURL := openMeteoBase + "?" + params.Encode()
	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Get(reqURL)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("open-meteo returned status %d", resp.StatusCode)
	}
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, err
	}
	var raw map[string]any
	if err := json.Unmarshal(body, &raw); err != nil {
		return nil, err
	}
	return raw, nil
}

// WeatherToRows converts a raw open-meteo payload into weather rows.
func WeatherToRows(raw map[string]any, locationName string) ([]Row, error) {
	hourly, ok := raw["hourly"].(map[string]any)
	if !ok {
		return nil, fmt.Errorf("no weather data in response")
	}
	times, ok := hourly["time"].([]any)
	if !ok || len(times) == 0 {
		return nil, fmt.Errorf("no weather data in response")
	}
	lat, _ := toFloat(raw["latitude"])
	lon, _ := toFloat(raw["longitude"])

	rows := make([]Row, 0)
	for tIdx := 0; tIdx < len(times); tIdx++ {
		t := fmt.Sprintf("%v", times[tIdx])
		for _, p := range PressureLevels {
			ws := anySliceAt(hourly, fmt.Sprintf("wind_speed_%dhPa", p), tIdx)
			if ws == nil {
				continue
			}
			wd := anyFloatAt(hourly, fmt.Sprintf("wind_direction_%dhPa", p), tIdx)
			gh := anyFloatAt(hourly, fmt.Sprintf("geopotential_height_%dhPa", p), tIdx)
			temp := anyFloatAt(hourly, fmt.Sprintf("temperature_%dhPa", p), tIdx)

			rows = append(rows, Row{
				Timestamp:           t,
				PressureHPa:         p,
				TemperatureC:        temp,
				WindSpeedMS:         roundPtr(*ws/3.6, 2),
				WindDirectionDeg:    wd,
				GeopotentialHeightM: gh,
				LocationName:        locationName,
				Latitude:            lat,
				Longitude:           lon,
			})
		}
	}
	return rows, nil
}

// WeatherToRowsFromFetch fetches weather and converts it to rows in one step.
func WeatherToRowsFromFetch(lat, lon float64, locationName string) ([]Row, error) {
	raw, err := FetchWeather(lat, lon)
	if err != nil {
		return nil, err
	}
	return WeatherToRows(raw, locationName)
}

// SaveCSV writes rows to a timestamped CSV file and returns its filename.
func SaveCSV(rows []Row) (string, error) {
	dir, err := GetWeatherDir()
	if err != nil {
		return "", err
	}
	loc := "unknown"
	lat, lon := 0.0, 0.0
	if len(rows) > 0 {
		loc = sanitizeName(rows[0].LocationName)
		lat, lon = rows[0].Latitude, rows[0].Longitude
	}
	ts := time.Now().UTC().Format("20060102_150405")
	filename := fmt.Sprintf("weather_%s_%s_%s_%s.csv", loc, formatNum(lat), formatNum(lon), ts)
	if err := SaveCSVAs(rows, filepath.Join(dir, filename)); err != nil {
		return "", err
	}
	return filename, nil
}

// SaveCSVAs writes rows to the given CSV file path.
func SaveCSVAs(rows []Row, path string) error {
	f, err := os.Create(path)
	if err != nil {
		return err
	}
	defer f.Close()
	w := csv.NewWriter(f)
	defer w.Flush()
	header := []string{"timestamp", "pressure_hPa", "temperature_c", "wind_speed_ms",
		"wind_direction_deg", "geopotential_height_m", "location_name", "latitude", "longitude"}
	if err := w.Write(header); err != nil {
		return err
	}
	for _, r := range rows {
		if err := w.Write([]string{
			r.Timestamp,
			strconv.Itoa(r.PressureHPa),
			optFloat(r.TemperatureC),
			optFloat(r.WindSpeedMS),
			optFloat(r.WindDirectionDeg),
			optFloat(r.GeopotentialHeightM),
			r.LocationName,
			strconv.FormatFloat(r.Latitude, 'f', 4, 64),
			strconv.FormatFloat(r.Longitude, 'f', 4, 64),
		}); err != nil {
			return err
		}
	}
	return nil
}

// LoadCSV reads weather rows from a CSV file.
func LoadCSV(path string) ([]Row, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	r := csv.NewReader(f)
	r.FieldsPerRecord = -1
	header, err := r.Read()
	if err != nil {
		return nil, err
	}
	col := make(map[string]int, len(header))
	for i, h := range header {
		col[h] = i
	}
	rows := make([]Row, 0)
	for {
		rec, err := r.Read()
		if err == io.EOF {
			break
		}
		if err != nil {
			return nil, err
		}
		var row Row
		row.Timestamp = rec[col["timestamp"]]
		row.PressureHPa, _ = strconv.Atoi(rec[col["pressure_hPa"]])
		row.TemperatureC = parsePtr(rec[col["temperature_c"]])
		row.WindSpeedMS = parsePtr(rec[col["wind_speed_ms"]])
		row.WindDirectionDeg = parsePtr(rec[col["wind_direction_deg"]])
		row.GeopotentialHeightM = parsePtr(rec[col["geopotential_height_m"]])
		if locIdx, ok := col["location_name"]; ok {
			row.LocationName = rec[locIdx]
		}
		row.Latitude, _ = strconv.ParseFloat(rec[col["latitude"]], 64)
		row.Longitude, _ = strconv.ParseFloat(rec[col["longitude"]], 64)
		rows = append(rows, row)
	}
	return rows, nil
}

// ListWeather returns metadata for all stored weather files, newest first.
func ListWeather() ([]FileInfo, error) {
	dir, err := GetWeatherDir()
	if err != nil {
		return nil, err
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	files := make([]FileInfo, 0)
	for _, e := range entries {
		if e.IsDir() || filepath.Ext(e.Name()) != ".csv" {
			continue
		}
		info, err := e.Info()
		if err != nil {
			continue
		}
		rows, err := LoadCSV(filepath.Join(dir, e.Name()))
		if err != nil || len(rows) == 0 {
			continue
		}
		var lat, lon *float64
		lat = &rows[0].Latitude
		lon = &rows[0].Longitude
		files = append(files, FileInfo{
			Filename:     e.Name(),
			Size:         info.Size(),
			Modified:     info.ModTime().UTC().Format(time.RFC3339),
			RowCount:     len(rows),
			LocationName: rows[0].LocationName,
			Latitude:     lat,
			Longitude:    lon,
		})
	}
	sort.Slice(files, func(i, j int) bool { return files[i].Filename > files[j].Filename })
	return files, nil
}

// DeleteWeather removes a stored weather file, returning true on success.
func DeleteWeather(filename string) bool {
	path := GetWeatherPath(filename)
	err := os.Remove(path)
	if err != nil {
		log.Printf("weather delete failed: %v", err)
		return false
	}
	return true
}

// Interpolator performs height-based linear interpolation of wind (u, v).
type Interpolator struct {
	heights []float64
	u       []float64
	v       []float64
}

// NewInterpolator builds a WindInterpolator from weather rows.
func NewInterpolator(rows []Row) *Interpolator {
	heights := make([]float64, 0, len(rows))
	uVals := make([]float64, 0, len(rows))
	vVals := make([]float64, 0, len(rows))
	for _, r := range rows {
		if r.GeopotentialHeightM == nil || r.WindSpeedMS == nil || r.WindDirectionDeg == nil {
			continue
		}
		h := *r.GeopotentialHeightM
		ws := *r.WindSpeedMS
		wd := math.Pi / 180.0 * *r.WindDirectionDeg
		heights = append(heights, h)
		uVals = append(uVals, -ws*math.Sin(wd))
		vVals = append(vVals, -ws*math.Cos(wd))
	}
	idx := make([]int, len(heights))
	for i := range idx {
		idx[i] = i
	}
	sort.Slice(idx, func(a, b int) bool { return heights[idx[a]] < heights[idx[b]] })
	ih, iu, iv := make([]float64, len(heights)), make([]float64, len(heights)), make([]float64, len(heights))
	for i, j := range idx {
		ih[i], iu[i], iv[i] = heights[j], uVals[j], vVals[j]
	}
	return &Interpolator{heights: ih, u: iu, v: iv}
}

// GetWind returns the interpolated (u, v) wind components at the given altitude.
func (w *Interpolator) GetWind(alt float64) (float64, float64) {
	n := len(w.heights)
	if n == 0 {
		return 0, 0
	}
	if alt <= w.heights[0] {
		return w.u[0], w.v[0]
	}
	if alt >= w.heights[n-1] {
		return w.u[n-1], w.v[n-1]
	}
	hi := sort.Search(n, func(i int) bool { return w.heights[i] >= alt })
	lo := hi - 1
	if lo < 0 {
		lo = 0
	}
	if hi >= n {
		hi = n - 1
	}
	hLo, hHi := w.heights[lo], w.heights[hi]
	f := 0.0
	if hHi != hLo {
		f = (alt - hLo) / (hHi - hLo)
	}
	u := w.u[lo] + (w.u[hi]-w.u[lo])*f
	v := w.v[lo] + (w.v[hi]-w.v[lo])*f
	return u, v
}

// ---- helpers ----

func joinComma(items []string) string {
	out := ""
	for i, s := range items {
		if i > 0 {
			out += ","
		}
		out += s
	}
	return out
}

func toFloat(v any) (float64, bool) {
	switch t := v.(type) {
	case float64:
		return t, true
	case int:
		return float64(t), true
	case json.Number:
		f, err := t.Float64()
		return f, err == nil
	default:
		return 0, false
	}
}

func anySliceAt(hourly map[string]any, key string, idx int) *float64 {
	arr, ok := hourly[key].([]any)
	if !ok || idx < 0 || idx >= len(arr) {
		return nil
	}
	f, ok := toFloat(arr[idx])
	if !ok {
		return nil
	}
	return &f
}

func anyFloatAt(hourly map[string]any, key string, idx int) *float64 {
	return anySliceAt(hourly, key, idx)
}

func roundPtr(v float64, prec int) *float64 {
	f := math.Round(v*math.Pow(10, float64(prec))) / math.Pow(10, float64(prec))
	return &f
}

func optFloat(v *float64) string {
	if v == nil {
		return "None"
	}
	return strconv.FormatFloat(*v, 'f', -1, 64)
}

func parsePtr(s string) *float64 {
	if s == "" || s == "None" {
		return nil
	}
	f, err := strconv.ParseFloat(s, 64)
	if err != nil {
		return nil
	}
	return &f
}

func sanitizeName(s string) string {
	out := ""
	for _, r := range s {
		switch {
		case r >= 'a' && r <= 'z', r >= 'A' && r <= 'Z', r >= '0' && r <= '9', r == '_', r == '-':
			out += string(r)
		default:
			out += "_"
		}
	}
	if out == "" {
		return "unknown"
	}
	return out
}

func formatNum(v float64) string {
	return strconv.FormatFloat(v, 'f', 4, 64)
}
