# Executed as the final cell of the recovered notebook.
import folium

demo_points.to_parquet(DEMO_OUTPUT / "demo_classified_clustered.parquet", index=False)
demo_summary.to_csv(DEMO_OUTPUT / "demo_clusters.csv", index=False)
demo_geometry_summary.to_csv(DEMO_OUTPUT / "demo_footprint_summary.csv", index=False)

features = []
for cluster_id, result in demo_geometries.items():
    features.append({
        "type": "Feature", "id": str(cluster_id), "geometry": mapping(result["geometry"]),
        "properties": {"reference_incident": DEMO_INCIDENT, "scenario_id": "baseline", "revision": 0,
                       "as_of": demo_snapshot.isoformat(), "domain_shift_warning": True,
                       "requires_review": True, "geometry_type": "estimated_thermal_footprint",
                       "independent_confirmation": False, **result["metrics"]}
    })
demo_geojson = {"type": "FeatureCollection", "features": features}
demo_path = DEMO_OUTPUT / "demo_fire_footprints.geojson"
demo_path.write_text(json.dumps(demo_geojson, indent=2, allow_nan=False), encoding="utf-8")
for feature in json.loads(demo_path.read_bytes())["features"]:
    geometry = shape(feature["geometry"])
    assert geometry.geom_type in {"Polygon", "MultiPolygon"} and geometry.is_valid and not geometry.is_empty

fig, axes = plt.subplots(2, 2, figsize=(14, 11), layout="constrained")
for ax, title in zip(axes.flat, ("1  Thermal detections", "2  Classification",
                               "3  Spatiotemporal clustering", "4  Estimated thermal footprints")):
    ax.set_title(title, loc="left")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_aspect(1 / np.cos(np.radians(demo_lat)))
    ax.grid(alpha=.2)
axes[0, 0].scatter(demo_points["lon"], demo_points["lat"], s=10, color="#475569")
for decision, rows in demo_points.groupby("decision"):
    axes[0, 1].scatter(rows["lon"], rows["lat"], s=10, color=DECISION_COLORS[decision], label=decision)
axes[0, 1].legend(fontsize=8)
axes[1, 0].scatter(demo_points["lon"], demo_points["lat"], s=10,
                   c=demo_points["demo_cluster"], cmap="tab10")
axes[1, 1].scatter(demo_points["lon"], demo_points["lat"], s=6, color="#475569", alpha=.45)
for result in demo_geometries.values():
    draw_boundary(axes[1, 1], result["geometry"], "#b91c1c", fill_alpha=.13)
fig.suptitle(f"ThermoSense · {DEMO_INCIDENT} · {demo_snapshot:%Y-%m-%d %H:%M} UTC")
fig.savefig(DEMO_OUTPUT / "demo_pipeline.png", dpi=180, bbox_inches="tight")
plt.show()

interactive = folium.Map(location=[demo_lat, demo_lon], zoom_start=11, tiles="OpenStreetMap")
for decision, rows in demo_points.groupby("decision"):
    layer = folium.FeatureGroup(name=str(decision))
    for row in rows.itertuples():
        folium.CircleMarker([row.lat, row.lon], radius=4, color=DECISION_COLORS[decision],
                            fill=True, fill_opacity=.55, weight=1,
                            tooltip=f"{decision} | score {row.fire_score:.3f}").add_to(layer)
    layer.add_to(interactive)
if features:
    folium.GeoJson(demo_geojson, name="Estimated thermal footprints",
                   style_function=lambda _: {"color": "#b91c1c", "weight": 2, "fillOpacity": .16},
                   tooltip=folium.GeoJsonTooltip(fields=["reference_incident", "area_km2"])).add_to(interactive)
interactive.fit_bounds([[demo_points.lat.min(), demo_points.lon.min()],
                        [demo_points.lat.max(), demo_points.lon.max()]])
folium.LayerControl().add_to(interactive)
interactive.save(DEMO_OUTPUT / "demo_map.html")

benchmark = pd.DataFrame([
    ("fresh model inference", len(demo_points), inference_duration),
    ("ST-DBSCAN clustering and cluster summary", len(demo_points), clustering_duration),
    ("alpha footprint and topology validation", len(demo_clustered), geometry_duration)
], columns=["stage", "observations", "elapsed_seconds"])
benchmark["observations_per_second"] = benchmark["observations"] / benchmark["elapsed_seconds"]
benchmark.to_csv(DEMO_OUTPUT / "demo_benchmark.csv", index=False)
print(benchmark.to_string(index=False))

def counts(series):
    return {str(key): int(value) for key, value in series.value_counts().items()}


def compare(actual, baseline, tolerance=0):
    if actual is None:
        return {"actual": None, "reference": baseline, "within_tolerance": False}
    if isinstance(actual, np.generic):
        actual = actual.item()
    return {"actual": actual, "reference": baseline, "tolerance": tolerance,
            "within_tolerance": abs(actual - baseline) <= tolerance}


checks = {
    "deployment_policy": {"actual": SELECTED_POLICY, "reference": "Priority Optimized",
                          "within_tolerance": SELECTED_POLICY == "Priority Optimized"},
    "low_threshold": compare(LOW_THRESHOLD, .13006348866851256, .01),
    "high_threshold": compare(HIGH_THRESHOLD, .708510998924986, .01),
    "domain_discriminator_auc": compare(roc_auc_score(y_domain, domain_scores), .9903732782204117, .005),
    "optuna_trials": compare(len(study.trials), 10),
    "optuna_mean_average_precision": compare(study.best_value, .7873470183959365, .005),
    "test_rows": compare(len(test_frame), 40163),
    "roc_auc": compare(roc_auc_score(y_test, p_test), .719874467570517, .005),
    "average_precision": compare(average_precision_score(y_test, p_test), .43810569297854246, .005),
    "log_loss": compare(log_loss(y_test, p_test), .3957295727883759, .005),
    "sensitive_recall": compare(recall_score(y_test, p_test >= LOW_THRESHOLD), .7296, .01),
    "high_score_precision": compare(precision_score(y_test, p_test >= HIGH_THRESHOLD, zero_division=0)
                                    if HIGH_THRESHOLD is not None else None, .7447, .01),
    "organizer_rows": compare(len(classified_detections), 15000),
    "clusters": compare(clustered["cluster_id"].nunique(), 8),
    "clustered": compare(len(clustered), 11997),
    "isolated": compare(len(noise), 3003),
    "eonet_events": compare(len(events), 5000),
    "eonet_wildfires": compare(len(wildfire_events), 1288),
    "eonet_geometries": compare(len(eonet_geometries), 1273),
    "eonet_possible": compare(int(eonet_matches["match_status"].eq("POSSIBLE_MATCH").sum()), 29),
    "eonet_close": compare(int(eonet_matches["match_status"].eq("CLOSE_MATCH").sum()), 0),
    "demo_observations": compare(len(demo_points), 261),
    "demo_clusters": compare(demo_clustered["demo_cluster"].nunique(), 1),
    "demo_clustered": compare(len(demo_clustered), 261),
    "demo_candidate_fraction": compare(float(demo_points["decision"].eq("FIRE_CANDIDATE").mean()), .5556, .01),
    "demo_mean_score": compare(float(demo_points["fire_score"].mean()), .6956, .01),
}
for name, series, reference in [
    ("organizer_decisions", classified_detections["decision"],
     {"FIRE_CANDIDATE": 8277, "UNCERTAIN": 5446, "LOW_FIRE_SCORE": 1277}),
    ("organizer_experts", classified_detections["selected_expert"],
     {"short_history": 12417, "geographical": 1561, "thermal": 1022}),
    ("demo_decisions", demo_points["decision"],
     {"FIRE_CANDIDATE": 145, "UNCERTAIN": 104, "LOW_FIRE_SCORE": 12}),
]:
    for key, baseline in reference.items():
        checks[f"{name}/{key}"] = compare(counts(series).get(key, 0), baseline)
reference_areas = {"CLUSTER-0001": (186.1834, 46.3125), "CLUSTER-0007": (83.6501, 34.0169),
                   "CLUSTER-0008": (59.8353, 27.6333)}
for name, limits in reference_areas.items():
    for kind, baseline in zip(("historical", "operational"), limits):
        area = footprints.get(name, {}).get(kind, {}).get("metrics", {}).get("area_km2")
        checks[f"area/{name}/{kind}"] = compare(area, baseline, .01 * baseline)
incident_sizes = dict(zip(incident_intelligence["cluster_id"], incident_intelligence["detections"], strict=True))
incident_types = dict(zip(incident_intelligence["cluster_id"], incident_intelligence["incident_decision"], strict=True))
for name, baseline in {"CLUSTER-0001":4197, "CLUSTER-0007":2800, "CLUSTER-0008":1800}.items():
    checks[f"incident_size/{name}"] = compare(incident_sizes.get(name), baseline)
for name in map(lambda i: f"CLUSTER-{i:04d}", range(1,9)):
    expected = "VEGETATION_FIRE_CANDIDATE" if name in reference_areas else "STATIONARY_SOURCE_CANDIDATE"
    actual = incident_types.get(name)
    checks[f"incident_type/{name}"] = {"actual": actual, "reference": expected,
                                      "within_tolerance": actual == expected}
for feature in ("demo_geometries", "historical_features", "operational_features"):
    checks[f"count/{feature}"] = compare(len(globals()[feature]), 1 if feature == "demo_geometries" else 3)
failures = [key for key, check in checks.items() if not check["within_tolerance"]]
regression = {"checks": checks, "deviations": failures, "uncertainty": [
    "FIRMS uses weak labels. Independent organizer classification accuracy is unknown.",
    "Mapped boundaries estimate thermal footprints. EONET matches provide contextual evidence.",
    "The domain discriminator measures distribution shift between archive and organizer records.",
]}
(OUTPUT / "recovery_regression.json").write_text(
    json.dumps(regression, indent=2, allow_nan=False), encoding="utf-8")
print("Regression deviations:", failures)
