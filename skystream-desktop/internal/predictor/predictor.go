package predictor

import (
	"math"
	"math/rand"
	"sort"
	"time"

	"skystream-desktop/internal/weather"
)

const (
	R          = 6371009.0
	pi180      = math.Pi / 180.0
	deg180pi   = 180.0 / math.Pi
	kmPerDeg   = 111.195
	earthKm    = 6371.0
	ensembleDt = 180.0
)

// Point is a single trajectory sample.
type Point struct {
	Latitude  float64 `json:"latitude"`
	Longitude float64 `json:"longitude"`
	Altitude  float64 `json:"altitude"`
	Datetime  string  `json:"datetime"`
}

// Stage is the ideal trajectory: ascent, descent, landing and burst points.
type Stage struct {
	Ascent  []Point `json:"ascent"`
	Descent []Point `json:"descent"`
	Landing Point   `json:"landing"`
	Burst   Point   `json:"burst"`
}

// LandingPoint is a single ensemble landing location.
type LandingPoint struct {
	Latitude  float64 `json:"latitude"`
	Longitude float64 `json:"longitude"`
}

// LandingStats contains statistical summaries of the ensemble landings.
type LandingStats struct {
	MeanLatitude    float64 `json:"mean_latitude"`
	MeanLongitude   float64 `json:"mean_longitude"`
	StdLatitude     float64 `json:"std_latitude"`
	StdLongitude    float64 `json:"std_longitude"`
	RadiusKm95      float64 `json:"radius_km_95"`
	RadiusKm99      float64 `json:"radius_km_99"`
	Runs            int     `json:"runs"`
}

// Zone is one most-probable landing area.
type Zone struct {
	Latitude     float64 `json:"latitude"`
	Longitude    float64 `json:"longitude"`
	RadiusKm     float64 `json:"radius_km"`
	LandingCount int     `json:"landing_count"`
	Probability  float64 `json:"probability"`
}

// LandingProbabilities groups landing points into probability zones.
type LandingProbabilities struct {
	Zones    []Zone `json:"zones"`
	TotalRuns int   `json:"total_runs"`
}

// FormatLaunchTS converts an RFC3339 launch time into a Unix timestamp.
func FormatLaunchTS(s string) float64 {
	if s == "" {
		return float64(time.Now().UTC().Unix())
	}
	for _, layout := range []string{time.RFC3339Nano, time.RFC3339, "2006-01-02T15:04:05Z07:00"} {
		if t, err := time.Parse(layout, s); err == nil {
			return float64(t.Unix())
		}
	}
	return float64(time.Now().UTC().Unix())
}

// FormatTS renders a Unix timestamp as RFC3339 (UTC).
func FormatTS(ts float64) string {
	return time.Unix(int64(ts), 0).UTC().Format(time.RFC3339)
}

// PredictTrajectory integrates the balloon flight from launch to landing.
func PredictTrajectory(interp *weather.Interpolator, launchLat, launchLon, launchTS float64,
	ascentRate, burstAltitude, descentRate, windScale float64) *Stage {

	lat, lon, alt := launchLat, launchLon, 0.0
	t := launchTS
	ascent := []Point{{Latitude: lat, Longitude: lonNorm(lon), Altitude: alt, Datetime: FormatTS(t)}}

	timeSinceLaunch := 0.0
	for alt < burstAltitude {
		timeSinceLaunch += ensembleDt
		t = launchTS + timeSinceLaunch
		u, v := interp.GetWind(alt)
		if windScale != 1.0 {
			u *= windScale
			v *= windScale
		}
		dlat := deg180pi * v / R
		dlon := deg180pi * u / (R * math.Cos(lat*pi180))
		lat += dlat * ensembleDt
		lon += dlon * ensembleDt
		alt += ascentRate * ensembleDt
		ascent = append(ascent, Point{Latitude: lat, Longitude: lonNorm(lon), Altitude: alt, Datetime: FormatTS(t)})
	}

	descent := []Point{}
	for alt > 0 {
		timeSinceLaunch += ensembleDt
		t = launchTS + timeSinceLaunch
		u, v := interp.GetWind(alt)
		if windScale != 1.0 {
			u *= windScale
			v *= windScale
		}
		dlat := deg180pi * v / R
		dlon := deg180pi * u / (R * math.Cos(lat*pi180))
		lat += dlat * ensembleDt
		lon += dlon * ensembleDt
		alt -= descentRate * ensembleDt
		altBelow := math.Max(alt, 0)
		descent = append(descent, Point{Latitude: lat, Longitude: lonNorm(lon), Altitude: altBelow, Datetime: FormatTS(t)})
	}

	landing := Point{Latitude: lat, Longitude: lonNorm(lon), Altitude: 0, Datetime: FormatTS(t)}
	burst := Point{Latitude: ascent[len(ascent)-1].Latitude, Longitude: ascent[len(ascent)-1].Longitude,
		Altitude: burstAltitude, Datetime: ascent[len(ascent)-1].Datetime}
	if len(descent) > 0 {
		landing.Latitude = descent[len(descent)-1].Latitude
		landing.Longitude = descent[len(descent)-1].Longitude
		landing.Datetime = descent[len(descent)-1].Datetime
	}
	return &Stage{Ascent: ascent, Descent: descent, Landing: landing, Burst: burst}
}

// RunEnsemble runs a Monte-Carlo ensemble of n trajectories with tunable
// perturbation sigmas plus optional wind forecast uncertainty.
func RunEnsemble(interp *weather.Interpolator, launchLat, launchLon, launchTS float64,
	ascentRate, burstAltitude, descentRate float64, n int,
	ascentSigma, burstSigmaM, descentSigma, windSigma float64) []*Stage {

	if ascentSigma < 0 {
		ascentSigma = 0
	}
	if burstSigmaM < 0 {
		burstSigmaM = 0
	}
	if descentSigma < 0 {
		descentSigma = 0
	}
	if windSigma < 0 {
		windSigma = 0
	}
	results := make([]*Stage, 0, n)
	for i := 0; i < n; i++ {
		ar := ascentRate + rand.NormFloat64()*ascentRate*ascentSigma
		ba := burstAltitude + rand.NormFloat64()*burstSigmaM
		dr := descentRate + rand.NormFloat64()*descentRate*descentSigma
		ws := 1.0 + rand.NormFloat64()*windSigma
		ar = math.Max(ar, 0.5)
		ba = math.Max(ba, launchLat+100)
		dr = math.Max(dr, 0.5)
		st := PredictTrajectory(interp, launchLat, launchLon, launchTS, ar, ba, dr, ws)
		results = append(results, st)
	}
	return results
}

// FormatLandingPoints extracts the landing location of every ensemble run.
func FormatLandingPoints(results []*Stage) []LandingPoint {
	pts := make([]LandingPoint, 0, len(results))
	for _, r := range results {
		pts = append(pts, LandingPoint{Latitude: r.Landing.Latitude, Longitude: r.Landing.Longitude})
	}
	return pts
}

// ComputeLandingStats computes mean, std and 95%/99% containment radii of landings.
func ComputeLandingStats(results []*Stage) *LandingStats {
	pts := FormatLandingPoints(results)
	n := len(pts)
	if n == 0 {
		return nil
	}
	lats := make([]float64, n)
	lons := make([]float64, n)
	var sumLat, sumLon float64
	for i, p := range pts {
		lats[i] = p.Latitude
		lons[i] = LonNorm(p.Longitude)
		sumLat += lats[i]
		sumLon += lons[i]
	}
	meanLat := sumLat / float64(n)
	meanLon := sumLon / float64(n)
	var sqLat, sqLon float64
	dists := make([]float64, n)
	for i := 0; i < n; i++ {
		dl := lats[i] - meanLat
		dn := lons[i] - meanLon
		sqLat += dl * dl
		sqLon += dn * dn
		dists[i] = HaversineKm(meanLat, meanLon, lats[i], lons[i])
	}
	sort.Float64s(dists)
	return &LandingStats{
		MeanLatitude:  round(meanLat, 5),
		MeanLongitude: round(meanLon, 5),
		StdLatitude:   round(math.Sqrt(sqLat/float64(n)), 5),
		StdLongitude:  round(math.Sqrt(sqLon/float64(n)), 5),
		RadiusKm95:    round(dists[minIdx(n, int(0.95*float64(n)))], 2),
		RadiusKm99:    round(dists[minIdx(n, int(0.99*float64(n)))], 2),
		Runs:          n,
	}
}

// FormatHeatmapData converts landing points into KDE-weighted heatmap data:
// [[lat, lon, weight], ...] normalised so the densest area has weight 1.0.
func FormatHeatmapData(results []*Stage, sigmaKm float64) [][]float64 {
	pts := FormatLandingPoints(results)
	n := len(pts)
	if n == 0 {
		return nil
	}
	density, _, _, _, _ := localDensityKDE(pts, sigmaKm)
	peak := 1.0
	for _, d := range density {
		if d > peak {
			peak = d
		}
	}
	if peak <= 0 {
		peak = 1.0
	}
	out := make([][]float64, n)
	for i, p := range pts {
		out[i] = []float64{p.Latitude, LonNorm(p.Longitude), density[i] / peak}
	}
	return out
}

// ComputeLandingProbabilities clusters landing points into compact probability
// zones, seeded from the densest unassigned points first.
func ComputeLandingProbabilities(results []*Stage, maxZones int, zoneRadiusKm float64) *LandingProbabilities {
	pts := FormatLandingPoints(results)
	total := len(pts)
	out := &LandingProbabilities{Zones: []Zone{}, TotalRuns: total}
	if total == 0 {
		return out
	}
	if maxZones < 1 {
		maxZones = 1
	}
	if zoneRadiusKm < 1 {
		zoneRadiusKm = 1
	}

	density, _, _, x, y := localDensityKDE(pts, math.Max(zoneRadiusKm/2.0, 2.0))

	// pairwise km distance matrix
	dx := make([]float64, total*total)
	dy := make([]float64, total*total)
	for i := 0; i < total; i++ {
		for j := 0; j < total; j++ {
			dx[i*total+j] = x[i] - x[j]
			dy[i*total+j] = y[i] - y[j]
		}
	}
	dist := func(i, j int) float64 {
		return math.Hypot(dx[i*total+j], dy[i*total+j])
	}

	order := make([]int, total)
	for i := range order {
		order[i] = i
	}
	sort.Slice(order, func(a, b int) bool { return density[order[a]] > density[order[b]] })

	assigned := make([]bool, total)
	clusters := make([][]int, 0)
	for _, i := range order {
		if assigned[i] {
			continue
		}
		members := []int{}
		for j := 0; j < total; j++ {
			if !assigned[j] && dist(i, j) <= zoneRadiusKm {
				members = append(members, j)
				assigned[j] = true
			}
		}
		if len(members) > 0 {
			clusters = append(clusters, members)
		}
	}
	sort.Slice(clusters, func(a, b int) bool { return len(clusters[a]) > len(clusters[b]) })

	for _, members := range clusters {
		if len(out.Zones) >= maxZones {
			break
		}
		var sumLat, sumLon float64
		for _, j := range members {
			sumLat += pts[j].Latitude
			sumLon += LonNorm(pts[j].Longitude)
		}
		clat := sumLat / float64(len(members))
		clon := sumLon / float64(len(members))
		maxR := 0.0
		for _, j := range members {
			r := HaversineKm(clat, clon, pts[j].Latitude, LonNorm(pts[j].Longitude))
			if r > maxR {
				maxR = r
			}
		}
		out.Zones = append(out.Zones, Zone{
			Latitude:     round(clat, 5),
			Longitude:    round(clon, 5),
			RadiusKm:     round(maxR, 2),
			LandingCount: len(members),
			Probability:  round(float64(len(members))/float64(total)*100.0, 1),
		})
	}
	return out
}

// HaversineKm returns the great-circle distance in km.
func HaversineKm(lat1, lon1, lat2, lon2 float64) float64 {
	toRad := func(d float64) float64 { return d * pi180 }
	dLat := toRad(lat2 - lat1)
	dLon := toRad(lon2 - lon1)
	a := math.Sin(dLat/2)*math.Sin(dLat/2) +
		math.Cos(toRad(lat1))*math.Cos(toRad(lat2))*math.Sin(dLon/2)*math.Sin(dLon/2)
	return earthKm * 2 * math.Atan2(math.Sqrt(a), math.Sqrt(1-a))
}

// LonNorm normalises a 0..360 longitude into -180..180.
func LonNorm(lon float64) float64 {
	lon = math.Mod(lon, 360.0)
	if lon > 180.0 {
		lon -= 360.0
	}
	return lon
}

// localDensityKDE computes a Gaussian kernel density weight per point (km space).
func localDensityKDE(pts []LandingPoint, sigmaKm float64) (density []float64, lat0, lon0 float64, x, y []float64) {
	n := len(pts)
	if n == 0 {
		return []float64{}, 0, 0, []float64{}, []float64{}
	}
	lat0, lon0, x, y = toKmXY(pts)
	if sigmaKm < 0.5 {
		sigmaKm = 0.5
	}
	density = make([]float64, n)
	inv2s := 1.0 / (2.0 * sigmaKm * sigmaKm)
	for i := 0; i < n; i++ {
		sum := 0.0
		for j := 0; j < n; j++ {
			d2 := (x[i]-x[j])*(x[i]-x[j]) + (y[i]-y[j])*(y[i]-y[j])
			sum += math.Exp(-d2 * inv2s)
		}
		density[i] = sum
	}
	return density, lat0, lon0, x, y
}

// toKmXY projects points to local km coordinates around their centroid.
func toKmXY(pts []LandingPoint) (lat0, lon0 float64, x, y []float64) {
	n := len(pts)
	lats := make([]float64, n)
	lons := make([]float64, n)
	for i, p := range pts {
		lats[i] = p.Latitude
		lons[i] = LonNorm(p.Longitude)
	}
	var sumLat, sumLon float64
	for i := 0; i < n; i++ {
		sumLat += lats[i]
		sumLon += lons[i]
	}
	lat0 = sumLat / float64(n)
	lon0 = sumLon / float64(n)
	x = make([]float64, n)
	y = make([]float64, n)
	cos := math.Cos(lat0 * pi180)
	for i := 0; i < n; i++ {
		x[i] = (lons[i] - lon0) * kmPerDeg * cos
		y[i] = (lats[i] - lat0) * kmPerDeg
	}
	return lat0, lon0, x, y
}

func lonNorm(lon float64) float64 {
	return LonNorm(lon)
}

func round(v float64, prec int) float64 {
	p := math.Pow(10, float64(prec))
	return math.Round(v*p) / p
}

func minIdx(n, i int) int {
	if i >= n {
		return n - 1
	}
	if i < 0 {
		return 0
	}
	return i
}
