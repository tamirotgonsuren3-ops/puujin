export namespace main {
	
	export class BestSitesParams {
	    latitude: number;
	    longitude: number;
	    radius_km: number;
	    ascent_rate: number;
	    burst_altitude: number;
	    descent_rate: number;
	    ensemble_size: number;
	    wind_sigma_percent: number;
	    heatmap_sigma_km: number;
	    zone_radius_km: number;
	
	    static createFrom(source: any = {}) {
	        return new BestSitesParams(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	        this.radius_km = source["radius_km"];
	        this.ascent_rate = source["ascent_rate"];
	        this.burst_altitude = source["burst_altitude"];
	        this.descent_rate = source["descent_rate"];
	        this.ensemble_size = source["ensemble_size"];
	        this.wind_sigma_percent = source["wind_sigma_percent"];
	        this.heatmap_sigma_km = source["heatmap_sigma_km"];
	        this.zone_radius_km = source["zone_radius_km"];
	    }
	}
	export class SitePrediction {
	    ideal?: predictor.Stage;
	    ensemble_count: number;
	    heatmap: number[][];
	    landing_points: predictor.LandingPoint[];
	    landing_stats?: predictor.LandingStats;
	    landing_probabilities?: predictor.LandingProbabilities;
	
	    static createFrom(source: any = {}) {
	        return new SitePrediction(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.ideal = this.convertValues(source["ideal"], predictor.Stage);
	        this.ensemble_count = source["ensemble_count"];
	        this.heatmap = source["heatmap"];
	        this.landing_points = this.convertValues(source["landing_points"], predictor.LandingPoint);
	        this.landing_stats = this.convertValues(source["landing_stats"], predictor.LandingStats);
	        this.landing_probabilities = this.convertValues(source["landing_probabilities"], predictor.LandingProbabilities);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class Site {
	    latitude: number;
	    longitude: number;
	    score: number;
	    distance_km: number;
	    reasons: string;
	    prediction?: SitePrediction;
	    prediction_error?: string;
	
	    static createFrom(source: any = {}) {
	        return new Site(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	        this.score = source["score"];
	        this.distance_km = source["distance_km"];
	        this.reasons = source["reasons"];
	        this.prediction = this.convertValues(source["prediction"], SitePrediction);
	        this.prediction_error = source["prediction_error"];
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class Tuning {
	    n: number;
	    ascent_sigma_percent: number;
	    burst_sigma_m: number;
	    descent_sigma_percent: number;
	    wind_sigma_percent: number;
	    heatmap_sigma_km: number;
	    zone_radius_km: number;
	    max_zones: number;
	
	    static createFrom(source: any = {}) {
	        return new Tuning(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.n = source["n"];
	        this.ascent_sigma_percent = source["ascent_sigma_percent"];
	        this.burst_sigma_m = source["burst_sigma_m"];
	        this.descent_sigma_percent = source["descent_sigma_percent"];
	        this.wind_sigma_percent = source["wind_sigma_percent"];
	        this.heatmap_sigma_km = source["heatmap_sigma_km"];
	        this.zone_radius_km = source["zone_radius_km"];
	        this.max_zones = source["max_zones"];
	    }
	}
	export class BestSitesResult {
	    status: string;
	    message?: string;
	    center_latitude: number;
	    center_longitude: number;
	    radius_km: number;
	    candidates_evaluated: number;
	    tuning?: Tuning;
	    best_sites: Site[];
	
	    static createFrom(source: any = {}) {
	        return new BestSitesResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.status = source["status"];
	        this.message = source["message"];
	        this.center_latitude = source["center_latitude"];
	        this.center_longitude = source["center_longitude"];
	        this.radius_km = source["radius_km"];
	        this.candidates_evaluated = source["candidates_evaluated"];
	        this.tuning = this.convertValues(source["tuning"], Tuning);
	        this.best_sites = this.convertValues(source["best_sites"], Site);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class Metadata {
	    start_datetime: string;
	    complete_datetime: string;
	
	    static createFrom(source: any = {}) {
	        return new Metadata(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.start_datetime = source["start_datetime"];
	        this.complete_datetime = source["complete_datetime"];
	    }
	}
	export class PredictionParams {
	    weather_file: string;
	    launch_latitude: number;
	    launch_longitude: number;
	    launch_datetime: string;
	    ascent_rate: number;
	    burst_altitude: number;
	    descent_rate: number;
	    ensemble_size: number;
	    ascent_sigma_percent: number;
	    burst_sigma_m: number;
	    descent_sigma_percent: number;
	    wind_sigma_percent: number;
	    heatmap_sigma_km: number;
	    zone_radius_km: number;
	    max_zones: number;
	
	    static createFrom(source: any = {}) {
	        return new PredictionParams(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.weather_file = source["weather_file"];
	        this.launch_latitude = source["launch_latitude"];
	        this.launch_longitude = source["launch_longitude"];
	        this.launch_datetime = source["launch_datetime"];
	        this.ascent_rate = source["ascent_rate"];
	        this.burst_altitude = source["burst_altitude"];
	        this.descent_rate = source["descent_rate"];
	        this.ensemble_size = source["ensemble_size"];
	        this.ascent_sigma_percent = source["ascent_sigma_percent"];
	        this.burst_sigma_m = source["burst_sigma_m"];
	        this.descent_sigma_percent = source["descent_sigma_percent"];
	        this.wind_sigma_percent = source["wind_sigma_percent"];
	        this.heatmap_sigma_km = source["heatmap_sigma_km"];
	        this.zone_radius_km = source["zone_radius_km"];
	        this.max_zones = source["max_zones"];
	    }
	}
	export class PredictionResult {
	    status: string;
	    message?: string;
	    ideal?: predictor.Stage;
	    ensemble_count: number;
	    heatmap: number[][];
	    landing_points: predictor.LandingPoint[];
	    landing_stats?: predictor.LandingStats;
	    landing_probabilities?: predictor.LandingProbabilities;
	    tuning?: Tuning;
	    metadata?: Metadata;
	
	    static createFrom(source: any = {}) {
	        return new PredictionResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.status = source["status"];
	        this.message = source["message"];
	        this.ideal = this.convertValues(source["ideal"], predictor.Stage);
	        this.ensemble_count = source["ensemble_count"];
	        this.heatmap = source["heatmap"];
	        this.landing_points = this.convertValues(source["landing_points"], predictor.LandingPoint);
	        this.landing_stats = this.convertValues(source["landing_stats"], predictor.LandingStats);
	        this.landing_probabilities = this.convertValues(source["landing_probabilities"], predictor.LandingProbabilities);
	        this.tuning = this.convertValues(source["tuning"], Tuning);
	        this.metadata = this.convertValues(source["metadata"], Metadata);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	
	
	
	export class ViewWeatherResult {
	    rows: weather.Row[];
	    filename: string;
	    error?: string;
	
	    static createFrom(source: any = {}) {
	        return new ViewWeatherResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.rows = this.convertValues(source["rows"], weather.Row);
	        this.filename = source["filename"];
	        this.error = source["error"];
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class WeatherDownloadResult {
	    status: string;
	    filename: string;
	    row_count: number;
	    location_name: string;
	    latitude: number;
	    longitude: number;
	    message?: string;
	
	    static createFrom(source: any = {}) {
	        return new WeatherDownloadResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.status = source["status"];
	        this.filename = source["filename"];
	        this.row_count = source["row_count"];
	        this.location_name = source["location_name"];
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	        this.message = source["message"];
	    }
	}
	export class WeatherListResult {
	    files: weather.FileInfo[];
	
	    static createFrom(source: any = {}) {
	        return new WeatherListResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.files = this.convertValues(source["files"], weather.FileInfo);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}

}

export namespace predictor {
	
	export class LandingPoint {
	    latitude: number;
	    longitude: number;
	
	    static createFrom(source: any = {}) {
	        return new LandingPoint(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	    }
	}
	export class Zone {
	    latitude: number;
	    longitude: number;
	    radius_km: number;
	    landing_count: number;
	    probability: number;
	
	    static createFrom(source: any = {}) {
	        return new Zone(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	        this.radius_km = source["radius_km"];
	        this.landing_count = source["landing_count"];
	        this.probability = source["probability"];
	    }
	}
	export class LandingProbabilities {
	    zones: Zone[];
	    total_runs: number;
	
	    static createFrom(source: any = {}) {
	        return new LandingProbabilities(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.zones = this.convertValues(source["zones"], Zone);
	        this.total_runs = source["total_runs"];
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class LandingStats {
	    mean_latitude: number;
	    mean_longitude: number;
	    std_latitude: number;
	    std_longitude: number;
	    radius_km_95: number;
	    radius_km_99: number;
	    runs: number;
	
	    static createFrom(source: any = {}) {
	        return new LandingStats(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.mean_latitude = source["mean_latitude"];
	        this.mean_longitude = source["mean_longitude"];
	        this.std_latitude = source["std_latitude"];
	        this.std_longitude = source["std_longitude"];
	        this.radius_km_95 = source["radius_km_95"];
	        this.radius_km_99 = source["radius_km_99"];
	        this.runs = source["runs"];
	    }
	}
	export class Point {
	    latitude: number;
	    longitude: number;
	    altitude: number;
	    datetime: string;
	
	    static createFrom(source: any = {}) {
	        return new Point(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	        this.altitude = source["altitude"];
	        this.datetime = source["datetime"];
	    }
	}
	export class Stage {
	    ascent: Point[];
	    descent: Point[];
	    landing: Point;
	    burst: Point;
	
	    static createFrom(source: any = {}) {
	        return new Stage(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.ascent = this.convertValues(source["ascent"], Point);
	        this.descent = this.convertValues(source["descent"], Point);
	        this.landing = this.convertValues(source["landing"], Point);
	        this.burst = this.convertValues(source["burst"], Point);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}

}

export namespace weather {
	
	export class FileInfo {
	    filename: string;
	    size: number;
	    modified: string;
	    row_count: number;
	    location_name: string;
	    latitude?: number;
	    longitude?: number;
	
	    static createFrom(source: any = {}) {
	        return new FileInfo(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.filename = source["filename"];
	        this.size = source["size"];
	        this.modified = source["modified"];
	        this.row_count = source["row_count"];
	        this.location_name = source["location_name"];
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	    }
	}
	export class Row {
	    timestamp: string;
	    pressure_hPa: number;
	    temperature_c?: number;
	    wind_speed_ms?: number;
	    wind_direction_deg?: number;
	    geopotential_height_m?: number;
	    location_name: string;
	    latitude: number;
	    longitude: number;
	
	    static createFrom(source: any = {}) {
	        return new Row(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.timestamp = source["timestamp"];
	        this.pressure_hPa = source["pressure_hPa"];
	        this.temperature_c = source["temperature_c"];
	        this.wind_speed_ms = source["wind_speed_ms"];
	        this.wind_direction_deg = source["wind_direction_deg"];
	        this.geopotential_height_m = source["geopotential_height_m"];
	        this.location_name = source["location_name"];
	        this.latitude = source["latitude"];
	        this.longitude = source["longitude"];
	    }
	}

}

