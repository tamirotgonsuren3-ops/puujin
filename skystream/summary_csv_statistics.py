import csv
import json
import logging
import numpy as np
from dateutil.parser import parse
from typing import List, Dict, Optional


def rfc3339_to_timestamp(rfc3339_str: str) -> float:
    """Convert RFC3339 datetime string to timestamp."""
    return parse(rfc3339_str).timestamp()


def fix_data_longitudes(data):
    """Fix all the longitudes in the prediction trajectory to -180 to 180."""
    for stage in data["prediction"]:
        for point in stage["trajectory"]:
            if point['longitude'] > 180.0:
                point['longitude'] = point['longitude'] - 360.0
    return data


def compute_summary_statistics(results: list) -> dict:
    """Computes mean, std dev, and a 95% confidence ellipse for landing points."""
    landing_lats = []
    landing_lons = []
    flight_times_seconds = []
    
    for res in results:
        try:
            launch_time = rfc3339_to_timestamp(res['request']['launch_datetime'])
            landing_point = res['prediction'][-1]['trajectory'][-1]
            landing_time = rfc3339_to_timestamp(landing_point['datetime'])
            
            landing_lats.append(landing_point['latitude'])
            landing_lons.append(landing_point['longitude'])
            flight_times_seconds.append(landing_time - launch_time)
        except (IndexError, KeyError):
            continue
    
    if not landing_lats:
        return {}
    
    # --- Basic Statistics ---
    stats = {
        "landing_latitude": {
            "mean": np.mean(landing_lats),
            "std_dev": np.std(landing_lats)
        },
        "landing_longitude": {
            "mean": np.mean(landing_lons),
            "std_dev": np.std(landing_lons)
        },
        "flight_duration_seconds": {
            "mean": np.mean(flight_times_seconds),
            "std_dev": np.std(flight_times_seconds)
        }
    }
    
    # --- 95% Confidence Ellipse Calculation ---
    cov_matrix = np.cov(landing_lons, landing_lats)
    eigenvalues, eigenvectors = np.linalg.eig(cov_matrix)
    
    # The chi-squared value for 95% confidence with 2 degrees of freedom
    chi2_val = 5.991
    
    # Get the largest eigenvalue for the major axis
    major_axis_idx = np.argmax(eigenvalues)
    minor_axis_idx = np.argmin(eigenvalues)
    
    # Calculate ellipse angle from the major axis eigenvector
    vx, vy = eigenvectors[:, major_axis_idx]
    angle_rad = np.arctan2(vy, vx)
    
    # Calculate axis lengths in degrees
    major_axis_len = np.sqrt(chi2_val * eigenvalues[major_axis_idx])
    minor_axis_len = np.sqrt(chi2_val * eigenvalues[minor_axis_idx])
    
    # Convert axis lengths to kilometers for practical use
    mean_lat_rad = np.deg2rad(stats["landing_latitude"]["mean"])
    m_per_deg_lat = 111132.954
    m_per_deg_lon = 111320 * np.cos(mean_lat_rad)
    
    ellipse = {
        "center_lat": stats["landing_latitude"]["mean"],
        "center_lon": stats["landing_longitude"]["mean"],
        "major_axis_km": major_axis_len * m_per_deg_lon / 1000,
        "minor_axis_km": minor_axis_len * m_per_deg_lat / 1000,
        "angle_deg": np.rad2deg(angle_rad)
    }
    
    stats["confidence_ellipse_95"] = ellipse
    return stats


def generate_enhanced_csv(results: list, output_path: str, include_stats: bool = True):
    """
    Enhanced CSV generation that includes summary statistics.
    """
    logging.info(f"Generating enhanced CSV at {output_path}")
    
    # Compute summary statistics
    stats = compute_summary_statistics(results) if include_stats else {}
    
    headers = [
        "run_id", "landing_latitude", "landing_longitude", "burst_altitude_m", 
        "ascent_rate_mps", "descent_rate_mps", "dataset_time", "flight_duration_seconds"
    ]
    
    with open(output_path, 'w', newline='') as f:
        writer = csv.writer(f)
        
        # Write summary statistics as header comments
        if stats:
            writer.writerow(["# ENSEMBLE SUMMARY STATISTICS"])
            writer.writerow([f"# Mean Landing: {stats['landing_latitude']['mean']:.6f}, {stats['landing_longitude']['mean']:.6f}"])
            writer.writerow([f"# Std Dev: ±{stats['landing_latitude']['std_dev']:.6f}°, ±{stats['landing_longitude']['std_dev']:.6f}°"])
            writer.writerow([f"# Mean Flight Time: {stats['flight_duration_seconds']['mean']:.1f} seconds"])
            writer.writerow([f"# 95% Confidence Ellipse: {stats['confidence_ellipse_95']['major_axis_km']:.2f}km x {stats['confidence_ellipse_95']['minor_axis_km']:.2f}km"])
            writer.writerow([f"# Ellipse Angle: {stats['confidence_ellipse_95']['angle_deg']:.1f} degrees"])
            writer.writerow(["#"])
        
        # Write headers
        writer.writerow(headers)
        
        # Write data
        for i, res in enumerate(results):
            try:
                res = fix_data_longitudes(res)
                landing_point = res['prediction'][-1]['trajectory'][-1]
                req = res['request']
                
                # Calculate flight duration
                launch_time = rfc3339_to_timestamp(req['launch_datetime'])
                landing_time = rfc3339_to_timestamp(landing_point['datetime'])
                flight_duration = landing_time - launch_time
                
                writer.writerow([
                    i + 1,
                    f"{landing_point['latitude']:.6f}",
                    f"{landing_point['longitude']:.6f}",
                    req['burst_altitude'],
                    req['ascent_rate'],
                    req['descent_rate'],
                    req['dataset'],
                    f"{flight_duration:.1f}"
                ])
            except (IndexError, KeyError):
                logging.warning(f"Could not extract data for run {i+1}. Skipping.")


def generate_ellipse_points(center_lat: float, center_lon: float, 
                          major_axis_deg: float, minor_axis_deg: float, 
                          angle_deg: float, num_points: int = 50) -> List[tuple]:
    """Generate points for drawing an ellipse on a map."""
    points = []
    angle_rad = np.deg2rad(angle_deg)
    
    for i in range(num_points + 1):  # +1 to close the ellipse
        t = 2 * np.pi * i / num_points
        
        # Ellipse in local coordinates
        x = major_axis_deg * np.cos(t)
        y = minor_axis_deg * np.sin(t)
        
        # Rotate by ellipse angle
        x_rot = x * np.cos(angle_rad) - y * np.sin(angle_rad)
        y_rot = x * np.sin(angle_rad) + y * np.cos(angle_rad)
        
        # Translate to center
        lon = center_lon + x_rot
        lat = center_lat + y_rot
        
        points.append((lon, lat, 0))  # 0 altitude for ground level
    
    return points


def generate_enhanced_kml(results: list, output_path: str, include_ellipse: bool = True):
    """
    Enhanced KML generation with confidence ellipse and statistics.
    """
    try:
        import simplekml
    except ImportError:
        raise ImportError("simplekml library required for KML generation")
    
    logging.info(f"Generating enhanced KML at {output_path}")
    
    # Compute summary statistics
    stats = compute_summary_statistics(results)
    
    kml = simplekml.Kml(name="Skystream Ensemble Prediction Analysis")
    
    # Add description with statistics
    if stats:
        description = f"""
Ensemble Prediction Analysis
Total Simulations: {len(results)}

Landing Statistics:
• Mean Position: {stats['landing_latitude']['mean']:.6f}°, {stats['landing_longitude']['mean']:.6f}°
• Standard Deviation: ±{stats['landing_latitude']['std_dev']:.6f}°, ±{stats['landing_longitude']['std_dev']:.6f}°
• Mean Flight Time: {stats['flight_duration_seconds']['mean']/60:.1f} minutes

95% Confidence Ellipse:
• Size: {stats['confidence_ellipse_95']['major_axis_km']:.2f}km × {stats['confidence_ellipse_95']['minor_axis_km']:.2f}km
• Orientation: {stats['confidence_ellipse_95']['angle_deg']:.1f}° from east
        """
        kml.document.description = description
    
    # Create folders for organization
    landing_folder = kml.newfolder(name="Landing Points")
    stats_folder = kml.newfolder(name="Statistical Analysis")
    
    # Add individual landing points
    for i, res in enumerate(results):
        try:
            res = fix_data_longitudes(res)
            landing_point = res['prediction'][-1]['trajectory'][-1]
            
            p = landing_folder.newpoint(name=f"Landing {i+1}")
            p.coords = [(
                landing_point['longitude'], 
                landing_point['latitude'], 
                landing_point['altitude']
            )]
            
            # Enhanced description with flight parameters
            req = res['request']
            launch_time = rfc3339_to_timestamp(req['launch_datetime'])
            landing_time = rfc3339_to_timestamp(landing_point['datetime'])
            flight_duration = (landing_time - launch_time) / 60  # minutes
            
            p.description = f"""
Run {i+1} Parameters:
• Ascent Rate: {req['ascent_rate']:.1f} m/s
• Descent Rate: {req['descent_rate']:.1f} m/s  
• Burst Altitude: {req['burst_altitude']:.0f} m
• Flight Duration: {flight_duration:.1f} minutes
• Dataset: {req['dataset']}
            """
            
        except (IndexError, KeyError):
            logging.warning(f"Could not extract landing point for run {i+1}. Skipping.")
    
    # Add statistical elements if available
    if stats and include_ellipse:
        # Mean landing point
        mean_point = stats_folder.newpoint(name="Mean Landing Point")
        mean_point.coords = [(
            stats['landing_longitude']['mean'],
            stats['landing_latitude']['mean'],
            0
        )]
        mean_point.description = f"""
Statistical Center of {len(results)} simulations
Coordinates: {stats['landing_latitude']['mean']:.6f}°, {stats['landing_longitude']['mean']:.6f}°
        """
        mean_point.style.iconstyle.icon.href = 'http://maps.google.com/mapfiles/kml/pushpin/red-pushpin.png'
        mean_point.style.iconstyle.scale = 1.5
        
        # 95% Confidence Ellipse
        ellipse_data = stats['confidence_ellipse_95']
        
        # Convert km back to degrees for drawing
        mean_lat_rad = np.deg2rad(ellipse_data['center_lat'])
        m_per_deg_lat = 111132.954
        m_per_deg_lon = 111320 * np.cos(mean_lat_rad)
        
        major_axis_deg = (ellipse_data['major_axis_km'] * 1000) / m_per_deg_lon
        minor_axis_deg = (ellipse_data['minor_axis_km'] * 1000) / m_per_deg_lat
        
        ellipse_points = generate_ellipse_points(
            ellipse_data['center_lat'],
            ellipse_data['center_lon'],
            major_axis_deg,
            minor_axis_deg,
            ellipse_data['angle_deg']
        )
        
        ellipse = stats_folder.newpolygon(name="95% Confidence Ellipse")
        ellipse.outerboundaryis = ellipse_points
        ellipse.style.polystyle.color = simplekml.Color.changealphaint(100, simplekml.Color.blue)
        ellipse.style.polystyle.outline = 1
        ellipse.style.linestyle.color = simplekml.Color.blue
        ellipse.style.linestyle.width = 2
        
        ellipse.description = f"""
95% Confidence Ellipse
• Covers 95% of predicted landing points
• Size: {ellipse_data['major_axis_km']:.2f}km × {ellipse_data['minor_axis_km']:.2f}km  
• Orientation: {ellipse_data['angle_deg']:.1f}° from east
• Area: ~{np.pi * ellipse_data['major_axis_km'] * ellipse_data['minor_axis_km']:.1f} km²
        """
    
    kml.save(output_path)


def export_ensemble_analysis(results: list, base_path: str):
    """
    Export complete ensemble analysis with statistics integration.
    """
    # Generate enhanced exports
    generate_enhanced_csv(results, f"{base_path}_analysis.csv")
    generate_enhanced_kml(results, f"{base_path}_analysis.kml")
    
    # Also generate basic versions for compatibility
    generate_enhanced_csv(results, f"{base_path}_basic.csv", include_stats=False)
    generate_enhanced_kml(results, f"{base_path}_basic.kml", include_ellipse=False)
    
    # Save statistics as JSON for programmatic use
    stats = compute_summary_statistics(results)
    if stats:
        with open(f"{base_path}_statistics.json", 'w') as f:
            json.dump(stats, f, indent=2)
        
        logging.info(f"Exported ensemble analysis:")
        logging.info(f"  - {base_path}_analysis.csv (with statistics)")
        logging.info(f"  - {base_path}_analysis.kml (with confidence ellipse)")
        logging.info(f"  - {base_path}_statistics.json")



def complete_ensemble_workflow(results: list, output_dir: str):
    """
    Complete workflow: compute statistics + export in multiple formats.
    """
    import os
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    base_path = os.path.join(output_dir, "ensemble_prediction")
    
 
    logging.info("Computing summary statistics...")
    stats = compute_summary_statistics(results)
    
    # Enhanced exports with integrated statistics
    logging.info("Exporting analysis files...")
    export_ensemble_analysis(results, base_path)
    
    # Print summary
    if stats:
        print(f"\n=== Ensemble Analysis Summary ===")
        print(f"Simulations: {len(results)}")
        print(f"Mean Landing: {stats['landing_latitude']['mean']:.6f}°, {stats['landing_longitude']['mean']:.6f}°")
        print(f"Landing Spread: ±{stats['landing_latitude']['std_dev']:.6f}° lat, ±{stats['landing_longitude']['std_dev']:.6f}° lon")
        print(f"Mean Flight Time: {stats['flight_duration_seconds']['mean']/60:.1f} minutes")
        print(f"95% Confidence Area: {stats['confidence_ellipse_95']['major_axis_km']:.2f} × {stats['confidence_ellipse_95']['minor_axis_km']:.2f} km")
        print(f"Files exported to: {output_dir}")
    
    return stats