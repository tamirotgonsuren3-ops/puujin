package main

import (
	"context"
	"fmt"
	"math"
	"os"
	"sort"
	"time"

	"skystream-desktop/internal/predictor"
	"skystream-desktop/internal/weather"
)

// App is the Wails application struct; its exported methods are exposed to JS.
type App struct {
	ctx context.Context
}

// NewApp creates the application struct.
func NewApp() *App {
	return &App{}
}

// startup is called when the application starts.
func (a *App) startup(ctx context.Context) {
	a.ctx = ctx
}

// --- shared response types (mirror the Python API) ---

// Metadata carries request timing info.
type Metadata struct {
	StartDatetime    string `json:"start_datetime"`
	CompleteDatetime string `json:"complete_datetime"`
}

// Tuning echoes the probability-tuning parameters used for a request.
type Tuning struct {
	N                   int     `json:"n"`
	AscentSigmaPercent  float64 `json:"ascent_sigma_percent"`
	BurstSigmaM         float64 `json:"burst_sigma_m"`
	DescentSigmaPercent float64 `json:"descent_sigma_percent"`
	WindSigmaPercent    float64 `json:"wind_sigma_percent"`
	HeatmapSigmaKm      float64 `json:"heatmap_sigma_km"`
	ZoneRadiusKm        float64 `json:"zone_radius_km"`
	MaxZones            int     `json:"max_zones"`
}

// WeatherDownloadResult is returned by DownloadWeather.
type WeatherDownloadResult struct {
	Status       string  `json:"status"`
	Filename     string  `json:"filename"`
	RowCount     int     `json:"row_count"`
	LocationName string  `json:"location_name"`
	Latitude     float64 `json:"latitude"`
	Longitude    float64 `json:"longitude"`
	Message      string  `json:"message,omitempty"`
}

// WeatherListResult is returned by ListWeather.
type WeatherListResult struct {
	Files []weather.FileInfo `json:"files"`
}

// ViewWeatherResult is returned by ViewWeather.
type ViewWeatherResult struct {
	Rows     []weather.Row `json:"rows"`
	Filename string        `json:"filename"`
	Error    string        `json:"error,omitempty"`
}

// PredictionParams are the inputs for RunPrediction.
type PredictionParams struct {
	WeatherFile       string  `json:"weather_file"`
	LaunchLatitude    float64 `json:"launch_latitude"`
	LaunchLongitude   float64 `json:"launch_longitude"`
	LaunchDatetime    string  `json:"launch_datetime"`
	AscentRate        float64 `json:"ascent_rate"`
	BurstAltitude     float64 `json:"burst_altitude"`
	DescentRate       float64 `json:"descent_rate"`
	EnsembleSize      int     `json:"ensemble_size"`
	AscentSigmaPct    float64 `json:"ascent_sigma_percent"`
	BurstSigmaM       float64 `json:"burst_sigma_m"`
	DescentSigmaPct   float64 `json:"descent_sigma_percent"`
	WindSigmaPct      float64 `json:"wind_sigma_percent"`
	HeatmapSigmaKm    float64 `json:"heatmap_sigma_km"`
	ZoneRadiusKm      float64 `json:"zone_radius_km"`
	MaxZones          int     `json:"max_zones"`
}

// PredictionResult is returned by RunPrediction.
type PredictionResult struct {
	Status               string                             `json:"status"`
	Message              string                             `json:"message,omitempty"`
	Ideal                *predictor.Stage                   `json:"ideal"`
	EnsembleCount        int                                `json:"ensemble_count"`
	Heatmap              [][]float64                        `json:"heatmap"`
	LandingPoints        []predictor.LandingPoint           `json:"landing_points"`
	LandingStats         *predictor.LandingStats            `json:"landing_stats"`
	LandingProbabilities *predictor.LandingProbabilities    `json:"landing_probabilities"`
	Tuning               *Tuning                            `json:"tuning"`
	Metadata             *Metadata                          `json:"metadata"`
}

// BestSitesParams are the inputs for FindBestSites.
type BestSitesParams struct {
	Latitude        float64 `json:"latitude"`
	Longitude       float64 `json:"longitude"`
	RadiusKm        float64 `json:"radius_km"`
	AscentRate      float64 `json:"ascent_rate"`
	BurstAltitude   float64 `json:"burst_altitude"`
	DescentRate     float64 `json:"descent_rate"`
	EnsembleSize    int     `json:"ensemble_size"`
	WindSigmaPct    float64 `json:"wind_sigma_percent"`
	HeatmapSigmaKm  float64 `json:"heatmap_sigma_km"`
	ZoneRadiusKm    float64 `json:"zone_radius_km"`
}

// SitePrediction is the per-site prediction payload.
type SitePrediction struct {
	Ideal                *predictor.Stage                   `json:"ideal"`
	EnsembleCount        int                                `json:"ensemble_count"`
	Heatmap              [][]float64                        `json:"heatmap"`
	LandingPoints        []predictor.LandingPoint           `json:"landing_points"`
	LandingStats         *predictor.LandingStats            `json:"landing_stats"`
	LandingProbabilities *predictor.LandingProbabilities    `json:"landing_probabilities"`
}

// Site is one ranked launch site.
type Site struct {
	Latitude        float64         `json:"latitude"`
	Longitude       float64         `json:"longitude"`
	Score           float64         `json:"score"`
	DistanceKm      float64         `json:"distance_km"`
	Reasons         string          `json:"reasons"`
	Prediction      *SitePrediction `json:"prediction"`
	PredictionError string          `json:"prediction_error,omitempty"`
}

// BestSitesResult is returned by FindBestSites.
type BestSitesResult struct {
	Status              string  `json:"status"`
	Message             string  `json:"message,omitempty"`
	CenterLatitude      float64 `json:"center_latitude"`
	CenterLongitude     float64 `json:"center_longitude"`
	RadiusKm            float64 `json:"radius_km"`
	CandidatesEvaluated int     `json:"candidates_evaluated"`
	Tuning              *Tuning `json:"tuning"`
	BestSites           []Site  `json:"best_sites"`
}

// --- weather bindings ---

// DownloadWeather fetches and stores weather for the given coordinates.
func (a *App) DownloadWeather(latitude, longitude float64, locationName string) WeatherDownloadResult {
	if locationName == "" {
		locationName = fmt.Sprintf("%.4f_%.4f", latitude, longitude)
	}
	raw, err := weather.FetchWeather(latitude, longitude)
	if err != nil {
		return WeatherDownloadResult{Status: "error", Message: err.Error()}
	}
	rows, err := weather.WeatherToRows(raw, locationName)
	if err != nil {
		return WeatherDownloadResult{Status: "error", Message: err.Error()}
	}
	filename, err := weather.SaveCSV(rows)
	if err != nil {
		return WeatherDownloadResult{Status: "error", Message: err.Error()}
	}
	return WeatherDownloadResult{
		Status: "success", Filename: filename, RowCount: len(rows),
		LocationName: locationName, Latitude: latitude, Longitude: longitude,
	}
}

// ListWeather returns stored weather files.
func (a *App) ListWeather() WeatherListResult {
	files, err := weather.ListWeather()
	if err != nil {
		return WeatherListResult{Files: []weather.FileInfo{}}
	}
	return WeatherListResult{Files: files}
}

// ViewWeather returns the rows of a stored weather file.
func (a *App) ViewWeather(filename string) ViewWeatherResult {
	path := weather.GetWeatherPath(filename)
	if _, err := os.Stat(path); err != nil {
		return ViewWeatherResult{Error: fmt.Sprintf("weather file not found: %s", filename)}
	}
	rows, err := weather.LoadCSV(path)
	if err != nil {
		return ViewWeatherResult{Error: err.Error()}
	}
	return ViewWeatherResult{Rows: rows, Filename: filename}
}

// DeleteWeather removes a stored weather file.
func (a *App) DeleteWeather(filename string) bool {
	return weather.DeleteWeather(filename)
}

// --- prediction bindings ---

// RunPrediction runs an ideal trajectory plus an ensemble with landing
// probability analysis.
func (a *App) RunPrediction(p PredictionParams) PredictionResult {
	start := time.Now()
	meta := &Metadata{StartDatetime: start.UTC().Format(time.RFC3339)}
	result := PredictionResult{Status: "success", Metadata: meta, Tuning: nil}

	if p.WeatherFile == "" {
		result.Status = "error"
		result.Message = "weather_file required"
		result.Metadata.CompleteDatetime = time.Now().UTC().Format(time.RFC3339)
		return result
	}
	path := weather.GetWeatherPath(p.WeatherFile)
	if _, err := os.Stat(path); err != nil {
		result.Status = "error"
		result.Message = fmt.Sprintf("weather file not found: %s", p.WeatherFile)
		result.Metadata.CompleteDatetime = time.Now().UTC().Format(time.RFC3339)
		return result
	}
	rows, err := weather.LoadCSV(path)
	if err != nil {
		result.Status = "error"
		result.Message = err.Error()
		result.Metadata.CompleteDatetime = time.Now().UTC().Format(time.RFC3339)
		return result
	}

	launchLat := p.LaunchLatitude
	launchLon := p.LaunchLongitude
	if launchLat == 0 && launchLon == 0 && len(rows) > 0 {
		launchLat, launchLon = rows[0].Latitude, rows[0].Longitude
	}
	ascentRate := orDefault(p.AscentRate, 5.0)
	burstAltitude := orDefault(p.BurstAltitude, 30000.0)
	descentRate := orDefault(p.DescentRate, 5.0)
	launchTS := predictor.FormatLaunchTS(p.LaunchDatetime)

	tp := buildTuning(p.EnsembleSize, 200, p.AscentSigmaPct, p.BurstSigmaM, p.DescentSigmaPct,
		p.WindSigmaPct, p.HeatmapSigmaKm, p.ZoneRadiusKm, p.MaxZones)
	result.Tuning = &tp

	interp := weather.NewInterpolator(rows)
	ideal := predictor.PredictTrajectory(interp, launchLat, launchLon, launchTS,
		ascentRate, burstAltitude, descentRate, 1.0)

	ensemble := predictor.RunEnsemble(interp, launchLat, launchLon, launchTS,
		ascentRate, burstAltitude, descentRate, tp.N,
		tp.AscentSigmaPercent/100.0, tp.BurstSigmaM, tp.DescentSigmaPercent/100.0,
		tp.WindSigmaPercent/100.0)

	result.Ideal = ideal
	result.EnsembleCount = len(ensemble)
	result.Heatmap = predictor.FormatHeatmapData(ensemble, tp.HeatmapSigmaKm)
	result.LandingPoints = predictor.FormatLandingPoints(ensemble)
	result.LandingStats = predictor.ComputeLandingStats(ensemble)
	result.LandingProbabilities = predictor.ComputeLandingProbabilities(ensemble, tp.MaxZones, tp.ZoneRadiusKm)
	result.Metadata.CompleteDatetime = time.Now().UTC().Format(time.RFC3339)
	return result
}

// --- best launch sites binding ---

// FindBestSites evaluates candidate launch sites around a center point and
// returns the top 3 with their landing predictions.
func (a *App) FindBestSites(p BestSitesParams) BestSitesResult {
	tp := buildTuning(p.EnsembleSize, 50, 10.0, 500.0, 10.0,
		p.WindSigmaPct, p.HeatmapSigmaKm, p.ZoneRadiusKm, 3)
	res := BestSitesResult{
		Status: "success", CenterLatitude: p.Latitude, CenterLongitude: p.Longitude,
		RadiusKm: p.RadiusKm, Tuning: &tp, BestSites: []Site{},
	}
	if p.RadiusKm < 1 || p.RadiusKm > 200 {
		res.Status = "error"
		res.Message = "radius_km must be between 1 and 200"
		return res
	}
	ascentRate := orDefault(p.AscentRate, 5.0)
	burstAltitude := orDefault(p.BurstAltitude, 30000.0)
	descentRate := orDefault(p.DescentRate, 5.0)
	launchTS := predictor.FormatLaunchTS("")

	candidates := generateCandidatePoints(p.Latitude, p.Longitude, p.RadiusKm, 12)
	evals := make([]evalSite, 0, len(candidates))
	for i, c := range candidates {
		rows, err := weather.WeatherToRowsFromFetch(c.Lat, c.Lon, fmt.Sprintf("candidate_%d", i))
		dist := haversineKm(p.Latitude, p.Longitude, c.Lat, c.Lon)
		site := Site{Latitude: c.Lat, Longitude: c.Lon, DistanceKm: dist}
		if err != nil {
			site.Reasons = fmt.Sprintf("Weather fetch failed: %v", err)
			site.Score = 0
		} else {
			score, reasons := scoreLaunchSite(rows)
			site.Score = score
			site.Reasons = reasons
		}
		evals = append(evals, evalSite{site: site, rows: rows, fetchFailed: err != nil})
	}

	// sort by score desc
	sort.Slice(evals, func(i, j int) bool { return evals[i].site.Score > evals[j].site.Score })
	if len(evals) > 3 {
		evals = evals[:3]
	}

	bestSites := make([]Site, 0, len(evals))
	for _, e := range evals {
		s := e.site
		if e.fetchFailed || len(e.rows) == 0 {
			s.Prediction = nil
			s.PredictionError = "no weather rows"
			bestSites = append(bestSites, s)
			continue
		}
		interp := weather.NewInterpolator(e.rows)
		ideal := predictor.PredictTrajectory(interp, s.Latitude, s.Longitude, launchTS,
			ascentRate, burstAltitude, descentRate, 1.0)
		ensemble := predictor.RunEnsemble(interp, s.Latitude, s.Longitude, launchTS,
			ascentRate, burstAltitude, descentRate, tp.N,
			tp.AscentSigmaPercent/100.0, tp.BurstSigmaM, tp.DescentSigmaPercent/100.0,
			tp.WindSigmaPercent/100.0)
		sp := &SitePrediction{
			Ideal:                ideal,
			EnsembleCount:        len(ensemble),
			Heatmap:              predictor.FormatHeatmapData(ensemble, tp.HeatmapSigmaKm),
			LandingPoints:        predictor.FormatLandingPoints(ensemble),
			LandingStats:         predictor.ComputeLandingStats(ensemble),
			LandingProbabilities: predictor.ComputeLandingProbabilities(ensemble, tp.MaxZones, tp.ZoneRadiusKm),
		}
		s.Prediction = sp
		bestSites = append(bestSites, s)
	}

	res.CandidatesEvaluated = len(candidates)
	res.BestSites = bestSites
	return res
}

// evalSite is an internal candidate site holding its fetched weather rows.
type evalSite struct {
	site        Site
	rows        []weather.Row
	fetchFailed bool
}

// --- tuning helpers ---

func buildTuning(ensembleSize int, ensembleDefault int, ascentPct, burstM, descentPct,
	windPct, heatKm, zoneKm float64, maxZones int) Tuning {
	return Tuning{
		N:                   clampInt(ensembleSize, 20, 2000, ensembleDefault),
		AscentSigmaPercent:  clampF(ascentPct, 0, 50, 10.0),
		BurstSigmaM:         clampF(burstM, 0, 5000, 500.0),
		DescentSigmaPercent: clampF(descentPct, 0, 50, 10.0),
		WindSigmaPercent:    clampF(windPct, 0, 50, 0.0),
		HeatmapSigmaKm:      clampF(heatKm, 0.5, 20, 3.0),
		ZoneRadiusKm:        clampF(zoneKm, 1, 100, 12.0),
		MaxZones:            clampInt(maxZones, 1, 5, 3),
	}
}

func clampF(v, lo, hi, def float64) float64 {
	if v == 0 {
		return def
	}
	if math.IsNaN(v) {
		return def
	}
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

func clampInt(v, lo, hi, def int) int {
	if v == 0 {
		return def
	}
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

func orDefault(v, def float64) float64 {
	if v == 0 {
		return def
	}
	return v
}

// --- candidate generation & scoring (ported from the Python API) ---

type geoPoint struct {
	Lat float64
	Lon float64
}

func haversineKm(lat1, lon1, lat2, lon2 float64) float64 {
	return predictor.HaversineKm(lat1, lon1, lat2, lon2)
}

func generateCandidatePoints(lat, lon, radiusKm float64, nPoints int) []geoPoint {
	pts := make([]geoPoint, 0, nPoints)
	if nPoints <= 1 {
		return append(pts, geoPoint{Lat: lat, Lon: lon})
	}
	inner := nPoints / 3
	if inner < 1 {
		inner = 1
	}
	outer := nPoints - inner
	for i := 0; i < inner; i++ {
		angle := 2 * math.Pi * float64(i) / float64(inner)
		dist := radiusKm * 0.35
		dlat := dist / 111.0
		dlon := dist / (111.0 * math.Cos(lat*math.Pi/180.0))
		pts = append(pts, geoPoint{Lat: lat + dlat*math.Cos(angle), Lon: lon + dlon*math.Sin(angle)})
	}
	for i := 0; i < outer; i++ {
		angle := 2*math.Pi*float64(i)/float64(outer) + math.Pi/float64(outer)
		dist := radiusKm * 0.75
		dlat := dist / 111.0
		dlon := dist / (111.0 * math.Cos(lat*math.Pi/180.0))
		pts = append(pts, geoPoint{Lat: lat + dlat*math.Cos(angle), Lon: lon + dlon*math.Sin(angle)})
	}
	return pts
}

func scoreLaunchSite(rows []weather.Row) (float64, string) {
	if len(rows) == 0 {
		return 0, "No weather data"
	}
	var lowCount, midCount int
	var surfaceSpeed, midSpeed float64
	for _, r := range rows {
		if r.GeopotentialHeightM == nil {
			continue
		}
		h := *r.GeopotentialHeightM
		ws := 0.0
		if r.WindSpeedMS != nil {
			ws = *r.WindSpeedMS
		}
		if h <= 500 {
			surfaceSpeed += ws
			lowCount++
		} else if h <= 2000 {
			midSpeed += ws
			midCount++
		}
	}
	surfaceSpeed = surfaceSpeed / float64(max(lowCount, 1))
	midSpeed = midSpeed / float64(max(midCount, 1))
	surfaceScore := math.Max(0, 1-surfaceSpeed/15)
	midScore := math.Max(0, 1-midSpeed/20)

	// wind shear: spread of wind speeds across sorted heights
	var heights []float64
	var speeds []float64
	for _, r := range rows {
		if r.GeopotentialHeightM == nil {
			continue
		}
		h := *r.GeopotentialHeightM
		ws := 0.0
		if r.WindSpeedMS != nil {
			ws = *r.WindSpeedMS
		}
		heights = append(heights, h)
		speeds = append(speeds, ws)
	}
	// keep pairs sorted by height, dedupe heights like Python (first match)
	shearScore := 0.5
	if len(heights) > 1 {
		seen := map[float64]float64{}
		for i, h := range heights {
			if _, ok := seen[h]; !ok {
				seen[h] = speeds[i]
			}
		}
		if len(seen) > 1 {
			var minS, maxS float64
			first := true
			for _, s := range seen {
				if first {
					minS, maxS = s, s
					first = false
					continue
				}
				if s < minS {
					minS = s
				}
				if s > maxS {
					maxS = s
				}
			}
			diff := maxS - minS
			shearScore = 1 - math.Min(1, diff/30)
		}
	}
	score := 0.5*surfaceScore + 0.3*midScore + 0.2*shearScore

	reasons := ""
	if surfaceSpeed < 3 {
		reasons = "Very light surface wind (ideal)"
	} else if surfaceSpeed < 6 {
		reasons = "Light surface wind (good)"
	} else if surfaceSpeed < 10 {
		reasons = "Moderate surface wind"
	} else {
		reasons = "Strong surface wind (less ideal)"
	}
	if shearScore > 0.7 {
		reasons += "; Low wind shear (stable profile)"
	} else if shearScore > 0.4 {
		reasons += "; Moderate wind shear"
	} else {
		reasons += "; High wind shear (unstable)"
	}
	return round(score, 4), reasons
}

func max(a, b int) int {
	if a > b {
		return a
	}
	return b
}

func round(v float64, prec int) float64 {
	p := math.Pow(10, float64(prec))
	return math.Round(v*p) / p
}
