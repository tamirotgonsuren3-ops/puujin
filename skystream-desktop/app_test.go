package main

import (
	"testing"
)

func findUBWeatherFile(t *testing.T) string {
	files := (&App{}).ListWeather().Files
	for _, f := range files {
		if f.LocationName == "Ulaanbaatar" {
			return f.Filename
		}
	}
	t.Fatal("no Ulaanbaatar weather file present")
	return ""
}

func TestRunPrediction(t *testing.T) {
	a := &App{}
	filename := findUBWeatherFile(t)

	res := a.RunPrediction(PredictionParams{
		WeatherFile:       filename,
		LaunchLatitude:    47.9727,
		LaunchLongitude:   106.875,
		AscentRate:        5.0,
		BurstAltitude:     30000,
		DescentRate:       5.0,
		EnsembleSize:      200,
		AscentSigmaPct:    10,
		BurstSigmaM:       500,
		DescentSigmaPct:   10,
		WindSigmaPct:      0,
		HeatmapSigmaKm:    3,
		ZoneRadiusKm:      12,
		MaxZones:          3,
	})
	if res.Status != "success" {
		t.Fatalf("prediction failed: %s %s", res.Status, res.Message)
	}
	if res.Ideal == nil {
		t.Fatal("ideal trajectory missing")
	}
	if res.EnsembleCount != 200 {
		t.Fatalf("expected 200 ensemble runs, got %d", res.EnsembleCount)
	}
	if len(res.Heatmap) != 200 {
		t.Fatalf("expected 200 heatmap points, got %d", len(res.Heatmap))
	}
	if res.LandingStats == nil || res.LandingStats.Runs != 200 {
		t.Fatalf("landing stats missing or wrong runs")
	}
	if res.LandingProbabilities == nil || len(res.LandingProbabilities.Zones) == 0 {
		t.Fatalf("expected landing probability zones, got none")
	}
	if res.Tuning == nil || res.Tuning.N != 200 {
		t.Fatalf("tuning missing or wrong ensemble size")
	}
	t.Logf("landing: %.4f,%.4f 95%%r=%.1fkm zones=%d",
		res.Ideal.Landing.Latitude, res.Ideal.Landing.Longitude,
		res.LandingStats.RadiusKm95, len(res.LandingProbabilities.Zones))
}

func TestViewAndDeleteWeather(t *testing.T) {
	a := &App{}
	filename := findUBWeatherFile(t)

	view := a.ViewWeather(filename)
	if view.Error != "" {
		t.Fatalf("view error: %s", view.Error)
	}
	if len(view.Rows) == 0 {
		t.Fatal("no rows returned")
	}
	t.Logf("viewed %s: %d rows", filename, len(view.Rows))

	// delete should succeed, then viewing should error
	if !a.DeleteWeather(filename) {
		t.Fatal("delete failed")
	}
	if v2 := a.ViewWeather(filename); v2.Error == "" {
		t.Fatal("expected error after delete")
	}
}

func TestDownloadWeather(t *testing.T) {
	a := &App{}
	res := a.DownloadWeather(35.1789, 128.0937, "Jinju_test")
	if res.Status != "success" {
		t.Skipf("network fetch failed (skipping): %s", res.Message)
	}
	if res.RowCount == 0 {
		t.Fatal("downloaded zero rows")
	}
	// cleanup
	if !a.DeleteWeather(res.Filename) {
		t.Fatal("cleanup delete failed")
	}
	t.Logf("downloaded %d rows -> %s", res.RowCount, res.Filename)
}
