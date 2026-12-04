(globalThis.TURBOPACK||(globalThis.TURBOPACK=[])).push(["object"==typeof document?document.currentScript:void 0,"[project]/components/cockpit/CockpitMapCanvas.tsx [app-client] (ecmascript)",((__turbopack_context__) => {
"use strict";

__turbopack_context__.s([
    "default",
    ()=>CockpitMapCanvas
]);
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/next/dist/compiled/react/jsx-dev-runtime.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/next/dist/compiled/react/index.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$leaflet$2f$dist$2f$leaflet$2d$src$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/leaflet/dist/leaflet-src.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$crosshair$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Crosshair$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/crosshair.mjs [app-client] (ecmascript) <export default as Crosshair>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$flame$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Flame$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/flame.mjs [app-client] (ecmascript) <export default as Flame>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$fuel$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Fuel$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/fuel.mjs [app-client] (ecmascript) <export default as Fuel>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$hexagon$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Hexagon$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/hexagon.mjs [app-client] (ecmascript) <export default as Hexagon>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$layers$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Layers$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/layers.mjs [app-client] (ecmascript) <export default as Layers>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$radio$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Radio$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/radio.mjs [app-client] (ecmascript) <export default as Radio>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$shield$2d$exclamation$2d$point$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__ShieldAlert$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/shield-exclamation-point.mjs [app-client] (ecmascript) <export default as ShieldAlert>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$square$2d$dashed$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__SquareDashed$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/square-dashed.mjs [app-client] (ecmascript) <export default as SquareDashed>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$wind$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Wind$3e$__ = __turbopack_context__.i("[project]/node_modules/lucide-react/dist/esm/icons/wind.mjs [app-client] (ecmascript) <export default as Wind>");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$CircleMarker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/CircleMarker.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$MapContainer$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/MapContainer.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/Marker.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polygon$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/Polygon.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polyline$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/Polyline.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$ScaleControl$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/ScaleControl.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$TileLayer$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/TileLayer.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Tooltip$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/Tooltip.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$hooks$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/node_modules/react-leaflet/lib/hooks.js [app-client] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$lib$2f$utils$2e$ts__$5b$app$2d$client$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/lib/utils.ts [app-client] (ecmascript)");
;
var _s = __turbopack_context__.k.signature(), _s1 = __turbopack_context__.k.signature();
"use client";
;
;
;
;
;
function RecenterMap({ center }) {
    _s();
    const map = (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$hooks$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useMap"])();
    (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useEffect"])({
        "RecenterMap.useEffect": ()=>{
            map.setView(center, 11, {
                animate: true
            });
        }
    }["RecenterMap.useEffect"], [
        map,
        center
    ]);
    (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useEffect"])({
        "RecenterMap.useEffect": ()=>{
            const container = map.getContainer();
            if (!container || typeof ResizeObserver === "undefined") return;
            const ro = new ResizeObserver({
                "RecenterMap.useEffect": ()=>{
                    map.invalidateSize({
                        animate: false
                    });
                }
            }["RecenterMap.useEffect"]);
            ro.observe(container);
            return ({
                "RecenterMap.useEffect": ()=>ro.disconnect()
            })["RecenterMap.useEffect"];
        }
    }["RecenterMap.useEffect"], [
        map
    ]);
    return null;
}
_s(RecenterMap, "tm7v5wxt+lXe+JHmDCjcGD98tIQ=", false, function() {
    return [
        __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$hooks$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useMap"]
    ];
});
_c = RecenterMap;
function makePillLabel(html, size = [
    120,
    24
]) {
    return __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$leaflet$2f$dist$2f$leaflet$2d$src$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["default"].divIcon({
        className: "oew-pill-label",
        iconSize: size,
        iconAnchor: [
            size[0] / 2,
            size[1] / 2
        ],
        html
    });
}
function makeDroneIcon(headingDeg = 115) {
    return __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$leaflet$2f$dist$2f$leaflet$2d$src$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["default"].divIcon({
        className: "oew-drone-marker",
        iconSize: [
            34,
            34
        ],
        iconAnchor: [
            17,
            17
        ],
        html: `
      <div style="position:relative;width:34px;height:34px;display:flex;align-items:center;justify-content:center;">
        <span class="incident-pulse-ring" style="position:absolute;inset:1px;border-radius:9999px;border:1.5px solid #22C55E;background:rgba(34,197,94,0.12);"></span>
        <div style="width:26px;height:26px;border-radius:9999px;background:#090F17;border:2px solid #22C55E;display:flex;align-items:center;justify-content:center;box-shadow:0 0 14px rgba(34,197,94,0.55);transform:rotate(${headingDeg}deg);">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#22C55E" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2L12 22M2 12L22 12M5 5L8 8M19 5L16 8M5 19L8 16M19 19L16 16"/>
          </svg>
        </div>
      </div>
    `
    });
}
function makeDepotIcon(depotId, selected) {
    return __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$leaflet$2f$dist$2f$leaflet$2d$src$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["default"].divIcon({
        className: "oew-depot-marker",
        iconSize: [
            116,
            26
        ],
        iconAnchor: [
            58,
            13
        ],
        html: `
      <div style="display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:5px;background:rgba(13,21,32,0.92);border:1px solid ${selected ? "#F59E0B" : "#475569"};color:#F1F5F9;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:600;box-shadow:0 4px 12px rgba(0,0,0,0.45);white-space:nowrap;">
        <span style="display:inline-flex;width:14px;height:14px;border-radius:3px;background:#F59E0B;color:#090F17;align-items:center;justify-content:center;font-weight:800;font-size:9px;">⛽</span>
        <span>${depotId}</span>
      </div>
    `
    });
}
const WIND_FIELD_ANCHORS = [
    {
        id: "w1",
        pos: [
            36.77,
            4.088
        ],
        delayMs: 0
    },
    {
        id: "w2",
        pos: [
            36.774,
            4.21
        ],
        delayMs: 250
    },
    {
        id: "w3",
        pos: [
            36.768,
            4.332
        ],
        delayMs: 500
    },
    {
        id: "w4",
        pos: [
            36.738,
            4.095
        ],
        delayMs: 350
    },
    {
        id: "w5",
        pos: [
            36.742,
            4.262
        ],
        delayMs: 150
    },
    {
        id: "w6",
        pos: [
            36.678,
            4.088
        ],
        delayMs: 600
    },
    {
        id: "w7",
        pos: [
            36.664,
            4.198
        ],
        delayMs: 200
    },
    {
        id: "w8",
        pos: [
            36.662,
            4.312
        ],
        delayMs: 440
    }
];
function windStrokeColor(speedKmh) {
    if (speedKmh > 42) return "#F87171";
    if (speedKmh > 35) return "#FB923C";
    if (speedKmh >= 20) return "#FACC15";
    return "#38BDF8";
}
function makeWindArrowIcon(windToDeg, windSpeedKmh, delayMs) {
    const stroke = windStrokeColor(windSpeedKmh);
    const durS = Math.max(0.75, 2.7 - windSpeedKmh * 0.025).toFixed(2);
    const scale = windSpeedKmh > 42 ? 1.1 : windSpeedKmh > 32 ? 1.04 : 0.98;
    return __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$leaflet$2f$dist$2f$leaflet$2d$src$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["default"].divIcon({
        className: "oew-wind-vector",
        iconSize: [
            58,
            52
        ],
        iconAnchor: [
            29,
            24
        ],
        html: `
      <div style="width:58px;height:52px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;pointer-events:none;">
        <div style="width:34px;height:34px;display:flex;align-items:center;justify-content:center;transform:rotate(${windToDeg}deg) scale(${scale});">
          <div class="wind-vector-glide" style="--wind-dur:${durS}s;animation-delay:${delayMs}ms;filter:drop-shadow(0 1px 2px rgba(4,6,14,0.95)) drop-shadow(0 0 7px ${stroke}AA);">
            <svg width="32" height="32" viewBox="0 0 36 36" fill="none">
              <path d="M13 31 C6 23, 25 16, 18 7" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round" />
              <path d="M13 11.5 L18 5.5 L23 11.5" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
              <path d="M23 29 C19 23, 28 18, 24.5 12" stroke="${stroke}" stroke-width="1.5" stroke-dasharray="2.5 2.5" stroke-opacity="0.7" stroke-linecap="round" />
            </svg>
          </div>
        </div>
        <span style="padding:1px 5px;border-radius:999px;background:rgba(4,6,14,0.88);border:1px solid ${stroke}88;color:${stroke};font-family:var(--font-gotham),system-ui,sans-serif;font-size:9px;font-weight:700;line-height:1.15;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,0.65);">
          ${Math.round(windSpeedKmh)} km/h
        </span>
      </div>
    `
    });
}
function geoJsonToLatLonRings(geom) {
    if (!geom || !geom.coordinates) return [];
    if (geom.type === "Polygon") {
        const rings = geom.coordinates;
        return rings.map((ring)=>ring.map(([lon, lat])=>[
                    lat,
                    lon
                ]));
    }
    if (geom.type === "MultiPolygon") {
        const polys = geom.coordinates;
        return polys.flatMap((poly)=>poly.map((ring)=>ring.map(([lon, lat])=>[
                        lat,
                        lon
                    ])));
    }
    return [];
}
function CockpitMapCanvas({ copy, layers, onToggleLayer, onEnableAllLayers, droneBackendOnline, center, observedPerimeter, forecast1h, forecast3h, forecast6h, timelineHoursOffset, hotspots, zones, zoneThreats, hoveredZoneId, onHoverZone, depots, selectedDepotId, routeSegments, coveredGeometry, dronePosition, windSpeedKmh, windFromDeg, slopeDeg, uphillDeg, temperatureC, humidityPct, fuelType, onEnvChange, spreadAreasHa, downwindRosMMin, windEditorOpen, onToggleWindEditor, onWindPreview, onWindCommit, baseMap, onChangeBaseMap, onSelectDepot }) {
    _s1();
    const windToDeg = (windFromDeg + 180) % 360;
    const coveredRings = geoJsonToLatLonRings(coveredGeometry);
    const dialRef = (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useRef"])(null);
    const [draggingDial, setDraggingDial] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useState"])(false);
    const [envTab, setEnvTab] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useState"])("wind");
    const [layersMenuOpen, setLayersMenuOpen] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useState"])(false);
    const layersMenuRef = (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useRef"])(null);
    (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["useEffect"])({
        "CockpitMapCanvas.useEffect": ()=>{
            if (!layersMenuOpen) return;
            const handleOutside = {
                "CockpitMapCanvas.useEffect.handleOutside": (e)=>{
                    if (layersMenuRef.current && !layersMenuRef.current.contains(e.target)) {
                        setLayersMenuOpen(false);
                    }
                }
            }["CockpitMapCanvas.useEffect.handleOutside"];
            window.addEventListener("mousedown", handleOutside);
            return ({
                "CockpitMapCanvas.useEffect": ()=>window.removeEventListener("mousedown", handleOutside)
            })["CockpitMapCanvas.useEffect"];
        }
    }["CockpitMapCanvas.useEffect"], [
        layersMenuOpen
    ]);
    const layerItems = [
        {
            key: "detections",
            label: copy.layers.detections,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$flame$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Flame$3e$__["Flame"],
            color: "text-[#EF4444]"
        },
        {
            key: "footprint",
            label: copy.layers.footprint,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$hexagon$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Hexagon$3e$__["Hexagon"],
            color: "text-[#F97316]"
        },
        {
            key: "forecasts",
            label: copy.layers.forecasts,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$square$2d$dashed$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__SquareDashed$3e$__["SquareDashed"],
            color: "text-[#22D3EE]"
        },
        {
            key: "zones",
            label: copy.layers.zones,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$shield$2d$exclamation$2d$point$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__ShieldAlert$3e$__["ShieldAlert"],
            color: "text-[#38BDF8]"
        },
        {
            key: "wind",
            label: copy.layers.wind,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$wind$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Wind$3e$__["Wind"],
            color: "text-[#38BDF8]"
        },
        {
            key: "depots",
            label: copy.layers.depots,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$fuel$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Fuel$3e$__["Fuel"],
            color: "text-[#F59E0B]"
        },
        {
            key: "dronePath",
            label: copy.layers.dronePath,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$crosshair$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Crosshair$3e$__["Crosshair"],
            color: "text-[#22C55E]"
        },
        {
            key: "coverage",
            label: copy.layers.coverage,
            icon: __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$radio$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Radio$3e$__["Radio"],
            color: "text-[#A855F7]"
        }
    ];
    const computeFromDegFromPointer = (clientX, clientY)=>{
        const el = dialRef.current;
        if (!el) return windFromDeg;
        const rect = el.getBoundingClientRect();
        const cx = rect.left + rect.width / 2;
        const cy = rect.top + rect.height / 2;
        const dx = clientX - cx;
        const dy = clientY - cy;
        // Pointer points in the direction wind flows TOWARD (windToDeg)
        const rad = Math.atan2(dx, -dy);
        const toDeg = (Math.round(rad * 180 / Math.PI) + 360) % 360;
        return (toDeg + 180) % 360;
    };
    const tileUrl = baseMap === "satellite" ? "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}" : baseMap === "osm" ? "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" : "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}";
    const tileAttr = baseMap === "osm" ? "&copy; OpenStreetMap contributors" : "Tiles &copy; Esri";
    // Split UAV route segments into outbound/return (dashed) vs survey (bright green solid)
    const surveyLines = routeSegments.filter((s)=>s.kind === "SURVEY" || s.kind === "TURN" || s.kind === "TRANSIT").map((s)=>[
            [
                s.start.lat,
                s.start.lon
            ],
            [
                s.end.lat,
                s.end.lon
            ]
        ]);
    const transitLines = routeSegments.filter((s)=>s.kind === "OUTBOUND" || s.kind === "RETURN").map((s)=>[
            [
                s.start.lat,
                s.start.lon
            ],
            [
                s.end.lat,
                s.end.lon
            ]
        ]);
    const downwindRayIdx = Math.round(windToDeg % 360 / 360 * Math.max(1, forecast1h.length - 1)) % Math.max(1, forecast1h.length - 1);
    const horizon1LabelPos = forecast1h[downwindRayIdx] ?? forecast1h[2] ?? [
        36.705,
        4.445
    ];
    const horizon3LabelPos = forecast3h[downwindRayIdx] ?? forecast3h[2] ?? [
        36.685,
        4.475
    ];
    const horizon6LabelPos = forecast6h[downwindRayIdx] ?? forecast6h[2] ?? [
        36.655,
        4.51
    ];
    const obsLabelPos = observedPerimeter[1] ?? [
        center[0] + 0.015,
        center[1] - 0.05
    ];
    return /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
        className: "astro-map-frame relative h-full min-h-[430px] w-full overflow-hidden rounded-xl",
        children: [
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                "aria-hidden": "true",
                className: "pointer-events-none absolute left-2 top-2 z-[500] h-3 w-3 rounded-tl border-l border-t border-[#F6D583]/45"
            }, void 0, false, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 375,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                "aria-hidden": "true",
                className: "pointer-events-none absolute right-2 top-2 z-[500] h-3 w-3 rounded-tr border-r border-t border-[#F6D583]/45"
            }, void 0, false, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 379,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                "aria-hidden": "true",
                className: "pointer-events-none absolute bottom-2 left-2 z-[500] h-3 w-3 rounded-bl border-b border-l border-[#F6D583]/45"
            }, void 0, false, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 383,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                "aria-hidden": "true",
                className: "pointer-events-none absolute bottom-2 right-2 z-[500] h-3 w-3 rounded-br border-b border-r border-[#F6D583]/45"
            }, void 0, false, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 387,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                className: "pointer-events-none absolute left-3.5 top-3.5 z-[500] flex flex-col items-start gap-2",
                children: [
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        className: "flex items-center gap-2.5",
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                "aria-label": "North",
                                className: "flex flex-col items-center justify-center select-none",
                                style: {
                                    filter: "drop-shadow(0 2px 6px rgba(4, 6, 14, 0.92))"
                                },
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "font-mono text-[10px] font-bold leading-none tracking-wider text-[#F6D583]",
                                        children: "N"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 403,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("svg", {
                                        width: "20",
                                        height: "22",
                                        viewBox: "0 0 24 28",
                                        fill: "none",
                                        className: "mt-0.5",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                d: "M12 2L4 24L12 19V2Z",
                                                fill: "#F6D583",
                                                stroke: "#F6D583",
                                                strokeWidth: "1.2",
                                                strokeLinejoin: "round"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 413,
                                                columnNumber: 15
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                d: "M12 2L20 24L12 19V2Z",
                                                fill: "rgba(7, 11, 24, 0.72)",
                                                stroke: "#F6D583",
                                                strokeWidth: "1.2",
                                                strokeLinejoin: "round"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 420,
                                                columnNumber: 15
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 406,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 396,
                                columnNumber: 11
                            }, this),
                            layers.wind && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                type: "button",
                                onClick: onToggleWindEditor,
                                title: "Cliquer pour orienter la flèche ou modifier le vent",
                                className: `astro-glass-elevated astro-hover pointer-events-auto flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-[11px] font-medium text-[#E2E8F0] ${windEditorOpen ? "border-[#F6D583]/60 ring-1 ring-[#E5B84B]/35" : ""}`,
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("svg", {
                                        width: "16",
                                        height: "16",
                                        viewBox: "0 0 24 24",
                                        fill: "none",
                                        stroke: windStrokeColor(windSpeedKmh),
                                        strokeWidth: "2.3",
                                        style: {
                                            transform: `rotate(${windToDeg}deg)`
                                        },
                                        className: "transition-transform duration-100",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                d: "M9 20 C5 15, 16 11, 12 4.5",
                                                strokeLinecap: "round"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 448,
                                                columnNumber: 17
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                d: "M8.5 7.5 L12 3.5 L15.5 7.5",
                                                strokeLinecap: "round",
                                                strokeLinejoin: "round"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 452,
                                                columnNumber: 17
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 438,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "font-mono tabular-nums",
                                        children: [
                                            copy.layers.wind,
                                            " ",
                                            Math.round(windSpeedKmh),
                                            " km/h",
                                            " ",
                                            (0, __TURBOPACK__imported__module__$5b$project$5d2f$lib$2f$utils$2e$ts__$5b$app$2d$client$5d$__$28$ecmascript$29$__["compassDirection"])(windFromDeg)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 458,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "ml-0.5 font-mono text-[9px] text-[#F6D583]",
                                        children: windEditorOpen ? "▲" : "✎"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 462,
                                        columnNumber: 15
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 430,
                                columnNumber: 13
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 394,
                        columnNumber: 9
                    }, this),
                    layers.wind && windEditorOpen && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        onMouseDown: (e)=>e.stopPropagation(),
                        onPointerDown: (e)=>e.stopPropagation(),
                        className: "astro-glass-elevated pointer-events-auto w-[308px] rounded-xl p-3 text-[11px] text-[#E2E8F0]",
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "mb-2 flex items-center justify-between border-b border-[#E5B84B]/20 pb-1.5",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "flex items-center gap-1 rounded-lg bg-[#050814]/60 p-0.5 font-mono text-[9px]",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                                type: "button",
                                                onClick: ()=>setEnvTab("wind"),
                                                className: `rounded-md px-2 py-0.5 uppercase tracking-wider transition-colors ${envTab === "wind" ? "bg-[#E5B84B]/22 font-semibold text-[#F6D583]" : "text-[#94A3B8] hover:text-[#E2E8F0]"}`,
                                                children: "Vent"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 478,
                                                columnNumber: 17
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                                type: "button",
                                                onClick: ()=>setEnvTab("topo"),
                                                className: `rounded-md px-2 py-0.5 uppercase tracking-wider transition-colors ${envTab === "topo" ? "bg-[#E5B84B]/22 font-semibold text-[#F6D583]" : "text-[#94A3B8] hover:text-[#E2E8F0]"}`,
                                                children: "Topo & Conditions"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 489,
                                                columnNumber: 17
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 477,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                        type: "button",
                                        onClick: onToggleWindEditor,
                                        className: "rounded px-1.5 py-0.5 font-mono text-[10px] text-[#94A3B8] hover:bg-[#E5B84B]/15 hover:text-[#F6D583]",
                                        children: "✕"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 501,
                                        columnNumber: 15
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 476,
                                columnNumber: 13
                            }, this),
                            envTab === "wind" ? /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-3",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        ref: dialRef,
                                        role: "slider",
                                        "aria-label": "Tourner la flèche du vent",
                                        "aria-valuemin": 0,
                                        "aria-valuemax": 359,
                                        "aria-valuenow": windFromDeg,
                                        tabIndex: 0,
                                        onPointerDown: (e)=>{
                                            e.stopPropagation();
                                            e.currentTarget.setPointerCapture(e.pointerId);
                                            setDraggingDial(true);
                                            const nextFrom = computeFromDegFromPointer(e.clientX, e.clientY);
                                            onWindPreview(windSpeedKmh, nextFrom);
                                        },
                                        onPointerMove: (e)=>{
                                            if (!draggingDial) return;
                                            const nextFrom = computeFromDegFromPointer(e.clientX, e.clientY);
                                            onWindPreview(windSpeedKmh, nextFrom);
                                        },
                                        onPointerUp: (e)=>{
                                            if (!draggingDial) return;
                                            setDraggingDial(false);
                                            if (e.currentTarget.hasPointerCapture(e.pointerId)) {
                                                e.currentTarget.releasePointerCapture(e.pointerId);
                                            }
                                            const nextFrom = computeFromDegFromPointer(e.clientX, e.clientY);
                                            onWindCommit(windSpeedKmh, nextFrom);
                                        },
                                        onPointerCancel: ()=>setDraggingDial(false),
                                        className: "relative flex h-[104px] w-[104px] shrink-0 touch-none select-none items-center justify-center rounded-full border border-[#E5B84B]/35 bg-[#050814]/70 shadow-[inset_0_0_20px_rgba(229,184,75,0.12)] cursor-grab active:cursor-grabbing",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                className: "pointer-events-none absolute top-1 font-mono text-[8px] font-semibold text-[#F6D583]",
                                                children: "N"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 554,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                className: "pointer-events-none absolute right-1.5 font-mono text-[8px] text-[#94A3B8]",
                                                children: "E"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 557,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                className: "pointer-events-none absolute bottom-1 font-mono text-[8px] text-[#94A3B8]",
                                                children: "S"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 560,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                className: "pointer-events-none absolute left-1.5 font-mono text-[8px] text-[#94A3B8]",
                                                children: "O"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 563,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                className: "pointer-events-none absolute inset-3 rounded-full border border-dashed border-[#E5B84B]/20"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 568,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "pointer-events-none flex h-full w-full items-center justify-center",
                                                style: {
                                                    transform: `rotate(${windToDeg}deg)`
                                                },
                                                children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("svg", {
                                                    width: "68",
                                                    height: "68",
                                                    viewBox: "0 0 64 64",
                                                    fill: "none",
                                                    children: [
                                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                            d: "M25 53 C13 40, 44 26, 32 11",
                                                            stroke: windStrokeColor(windSpeedKmh),
                                                            strokeWidth: "3",
                                                            strokeLinecap: "round"
                                                        }, void 0, false, {
                                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                            lineNumber: 576,
                                                            columnNumber: 23
                                                        }, this),
                                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                            d: "M24 18.5 L32 9.5 L40 18.5",
                                                            stroke: windStrokeColor(windSpeedKmh),
                                                            strokeWidth: "3",
                                                            strokeLinecap: "round",
                                                            strokeLinejoin: "round"
                                                        }, void 0, false, {
                                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                            lineNumber: 582,
                                                            columnNumber: 23
                                                        }, this),
                                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                            d: "M39 49 C33 40, 47 32, 41 21",
                                                            stroke: windStrokeColor(windSpeedKmh),
                                                            strokeWidth: "1.8",
                                                            strokeDasharray: "3 3",
                                                            strokeOpacity: "0.6",
                                                            strokeLinecap: "round"
                                                        }, void 0, false, {
                                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                            lineNumber: 589,
                                                            columnNumber: 23
                                                        }, this),
                                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("circle", {
                                                            cx: "32",
                                                            cy: "32",
                                                            r: "3.2",
                                                            fill: "#050814",
                                                            stroke: "#F6D583",
                                                            strokeWidth: "1.8"
                                                        }, void 0, false, {
                                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                            lineNumber: 597,
                                                            columnNumber: 23
                                                        }, this)
                                                    ]
                                                }, void 0, true, {
                                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                    lineNumber: 575,
                                                    columnNumber: 21
                                                }, this)
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 571,
                                                columnNumber: 19
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 513,
                                        columnNumber: 17
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "min-w-0 flex-1 space-y-2",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "flex items-center justify-between text-[10px]",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "font-mono uppercase text-[#94A3B8]",
                                                                children: "Vitesse"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 613,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: `font-mono font-semibold tabular-nums ${windSpeedKmh > 42 ? "text-[#FCA5A5]" : "text-[#F6D583]"}`,
                                                                children: [
                                                                    Math.round(windSpeedKmh),
                                                                    " km/h"
                                                                ]
                                                            }, void 0, true, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 616,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 612,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("input", {
                                                        type: "range",
                                                        "aria-label": "Vitesse du vent en km/h",
                                                        min: 0,
                                                        max: 80,
                                                        value: windSpeedKmh,
                                                        onChange: (e)=>onWindPreview(Number(e.target.value), windFromDeg),
                                                        onPointerUp: (e)=>onWindCommit(Number(e.target.value), windFromDeg),
                                                        className: "mt-1 w-full accent-[#E5B84B]"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 624,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "mt-1 flex items-center gap-1.5",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("input", {
                                                                type: "number",
                                                                "aria-label": "Valeur vitesse km/h",
                                                                min: 0,
                                                                max: 95,
                                                                value: Math.round(windSpeedKmh),
                                                                onChange: (e)=>{
                                                                    const val = Math.min(95, Math.max(0, Number(e.target.value) || 0));
                                                                    onWindPreview(val, windFromDeg);
                                                                },
                                                                onBlur: (e)=>{
                                                                    const val = Math.min(95, Math.max(0, Number(e.target.value) || 0));
                                                                    onWindCommit(val, windFromDeg);
                                                                },
                                                                className: "astro-well w-16 rounded px-1.5 py-0.5 font-mono text-[11px] text-[#E2E8F0] focus:border-[#E5B84B] focus:outline-none tabular-nums"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 642,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "font-mono text-[9px] text-[#94A3B8]",
                                                                children: windSpeedKmh > 42 ? "Max 42 dépassé" : "Max UAV 42"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 664,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 641,
                                                        columnNumber: 21
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 611,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "flex items-center justify-between text-[10px]",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "font-mono uppercase text-[#94A3B8]",
                                                                children: "Origine (°)"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 672,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "font-mono text-[#38BDF8] tabular-nums",
                                                                children: [
                                                                    (0, __TURBOPACK__imported__module__$5b$project$5d2f$lib$2f$utils$2e$ts__$5b$app$2d$client$5d$__$28$ecmascript$29$__["compassDirection"])(windFromDeg),
                                                                    " →",
                                                                    " ",
                                                                    (0, __TURBOPACK__imported__module__$5b$project$5d2f$lib$2f$utils$2e$ts__$5b$app$2d$client$5d$__$28$ecmascript$29$__["compassDirection"])(windToDeg)
                                                                ]
                                                            }, void 0, true, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 675,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 671,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "mt-1 flex items-center gap-1.5",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("input", {
                                                                type: "number",
                                                                "aria-label": "Direction vent degrés",
                                                                min: 0,
                                                                max: 359,
                                                                value: windFromDeg,
                                                                onChange: (e)=>{
                                                                    const deg = (Math.round(Number(e.target.value) || 0) % 360 + 360) % 360;
                                                                    onWindPreview(windSpeedKmh, deg);
                                                                },
                                                                onBlur: (e)=>{
                                                                    const deg = (Math.round(Number(e.target.value) || 0) % 360 + 360) % 360;
                                                                    onWindCommit(windSpeedKmh, deg);
                                                                },
                                                                className: "astro-well w-16 rounded px-1.5 py-0.5 font-mono text-[11px] text-[#E2E8F0] focus:border-[#E5B84B] focus:outline-none tabular-nums"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 681,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                                                type: "button",
                                                                onClick: ()=>onWindCommit(28, 315),
                                                                className: "astro-well rounded px-2 py-0.5 font-mono text-[9px] text-[#F6D583] hover:border-[#F6D583]/45",
                                                                children: "Reset"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 703,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 680,
                                                        columnNumber: 21
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 670,
                                                columnNumber: 19
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 610,
                                        columnNumber: 17
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 511,
                                columnNumber: 15
                            }, this) : /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "space-y-2.5 text-[10px]",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "grid grid-cols-2 gap-2.5",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "flex justify-between font-mono text-[#94A3B8]",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                children: "Pente topo"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 719,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "text-[#F6D583]",
                                                                children: [
                                                                    slopeDeg,
                                                                    "°"
                                                                ]
                                                            }, void 0, true, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 720,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 718,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("input", {
                                                        type: "range",
                                                        "aria-label": "Pente topographique",
                                                        min: 0,
                                                        max: 40,
                                                        value: slopeDeg,
                                                        onChange: (e)=>onEnvChange({
                                                                slopeDeg: Number(e.target.value)
                                                            }),
                                                        className: "mt-1 w-full accent-[#E5B84B]"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 722,
                                                        columnNumber: 21
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 717,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "flex justify-between font-mono text-[#94A3B8]",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                children: "Montée crête"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 736,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "text-[#38BDF8]",
                                                                children: [
                                                                    uphillDeg,
                                                                    "° (",
                                                                    (0, __TURBOPACK__imported__module__$5b$project$5d2f$lib$2f$utils$2e$ts__$5b$app$2d$client$5d$__$28$ecmascript$29$__["compassDirection"])(uphillDeg),
                                                                    ")"
                                                                ]
                                                            }, void 0, true, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 737,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 735,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("input", {
                                                        type: "range",
                                                        "aria-label": "Azimut montée topographique",
                                                        min: 0,
                                                        max: 355,
                                                        step: 5,
                                                        value: uphillDeg,
                                                        onChange: (e)=>onEnvChange({
                                                                uphillDeg: Number(e.target.value)
                                                            }),
                                                        className: "mt-1 w-full accent-[#38BDF8]"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 741,
                                                        columnNumber: 21
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 734,
                                                columnNumber: 19
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 716,
                                        columnNumber: 17
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "grid grid-cols-2 gap-2.5",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "flex justify-between font-mono text-[#94A3B8]",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                children: "Température"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 759,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "text-[#FB923C]",
                                                                children: [
                                                                    temperatureC,
                                                                    "°C"
                                                                ]
                                                            }, void 0, true, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 760,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 758,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("input", {
                                                        type: "range",
                                                        "aria-label": "Température ambiante",
                                                        min: 12,
                                                        max: 48,
                                                        value: temperatureC,
                                                        onChange: (e)=>onEnvChange({
                                                                temperatureC: Number(e.target.value)
                                                            }),
                                                        className: "mt-1 w-full accent-[#FB923C]"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 762,
                                                        columnNumber: 21
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 757,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                        className: "flex justify-between font-mono text-[#94A3B8]",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                children: "Humidité air"
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 776,
                                                                columnNumber: 23
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "text-[#38BDF8]",
                                                                children: [
                                                                    humidityPct,
                                                                    "%"
                                                                ]
                                                            }, void 0, true, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 777,
                                                                columnNumber: 23
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 775,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("input", {
                                                        type: "range",
                                                        "aria-label": "Humidité relative",
                                                        min: 8,
                                                        max: 85,
                                                        value: humidityPct,
                                                        onChange: (e)=>onEnvChange({
                                                                humidityPct: Number(e.target.value)
                                                            }),
                                                        className: "mt-1 w-full accent-[#38BDF8]"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 779,
                                                        columnNumber: 21
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 774,
                                                columnNumber: 19
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 756,
                                        columnNumber: 17
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "mb-1 flex items-center justify-between font-mono text-[#94A3B8]",
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                        children: "Combustible dominant"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 795,
                                                        columnNumber: 21
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                                        type: "button",
                                                        onClick: ()=>onEnvChange({
                                                                slopeDeg: 18,
                                                                uphillDeg: 105,
                                                                temperatureC: 32,
                                                                humidityPct: 26,
                                                                fuelType: "SHRUBLAND"
                                                            }),
                                                        className: "text-[9px] text-[#F6D583] hover:underline",
                                                        children: "Défaut Kabylie"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 796,
                                                        columnNumber: 21
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 794,
                                                columnNumber: 19
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "astro-well grid grid-cols-3 gap-1 rounded-lg p-0.5 font-mono text-[9px]",
                                                children: [
                                                    [
                                                        "FOREST",
                                                        "Forêt"
                                                    ],
                                                    [
                                                        "SHRUBLAND",
                                                        "Maquis"
                                                    ],
                                                    [
                                                        "GRASSLAND",
                                                        "Herbes"
                                                    ]
                                                ].map(([fc, label])=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                                        type: "button",
                                                        onClick: ()=>onEnvChange({
                                                                fuelType: fc
                                                            }),
                                                        className: `rounded py-1 transition-colors ${fuelType === fc ? "border border-[#E5B84B]/35 bg-[#E5B84B]/20 text-[#F6D583]" : "text-[#94A3B8] hover:text-[#E2E8F0]"}`,
                                                        children: label
                                                    }, fc, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 820,
                                                        columnNumber: 23
                                                    }, this))
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 812,
                                                columnNumber: 19
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 793,
                                        columnNumber: 17
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 715,
                                columnNumber: 15
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "mt-2.5 grid grid-cols-4 gap-1 rounded-lg border border-[#E5B84B]/18 bg-[#050814]/70 px-2 py-1.5 text-center font-mono text-[9px] tabular-nums",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "text-[#64748B]",
                                                children: "ROS max"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 841,
                                                columnNumber: 17
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "font-semibold text-[#F6D583]",
                                                children: [
                                                    downwindRosMMin.toFixed(1),
                                                    " m/m"
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 842,
                                                columnNumber: 17
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 840,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "text-[#64748B]",
                                                children: "+1h"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 847,
                                                columnNumber: 17
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "font-semibold text-[#38BDF8]",
                                                children: [
                                                    Math.round(spreadAreasHa.h1),
                                                    " ha"
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 848,
                                                columnNumber: 17
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 846,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "text-[#64748B]",
                                                children: "+3h"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 853,
                                                columnNumber: 17
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "font-semibold text-[#22D3EE]",
                                                children: [
                                                    Math.round(spreadAreasHa.h3),
                                                    " ha"
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 854,
                                                columnNumber: 17
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 852,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "text-[#64748B]",
                                                children: "+6h"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 859,
                                                columnNumber: 17
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "font-semibold text-[#A5F3FC]",
                                                children: [
                                                    Math.round(spreadAreasHa.h6),
                                                    " ha"
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 860,
                                                columnNumber: 17
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 858,
                                        columnNumber: 15
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 839,
                                columnNumber: 13
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 471,
                        columnNumber: 11
                    }, this)
                ]
            }, void 0, true, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 393,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                onMouseDown: (e)=>e.stopPropagation(),
                onPointerDown: (e)=>e.stopPropagation(),
                className: "pointer-events-auto absolute right-3.5 top-3.5 z-[500] flex items-center gap-2",
                children: [
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        className: "astro-glass-elevated flex items-center gap-1 rounded-xl p-1 font-mono text-[10px]",
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                className: "hidden sm:inline px-1.5 uppercase tracking-wider text-[#94A3B8]",
                                children: "Fond"
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 876,
                                columnNumber: 11
                            }, this),
                            [
                                [
                                    "satellite",
                                    "Sat"
                                ],
                                [
                                    "dark",
                                    "Dark"
                                ],
                                [
                                    "osm",
                                    "OSM"
                                ]
                            ].map(([mode, lbl])=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                    type: "button",
                                    onClick: ()=>onChangeBaseMap(mode),
                                    className: `rounded-lg px-2.5 py-1 font-medium transition-colors ${baseMap === mode ? "border border-[#E5B84B]/40 bg-[#E5B84B]/22 text-[#F6D583] shadow-[0_0_10px_rgba(229,184,75,0.18)]" : "text-[#94A3B8] hover:text-[#E2E8F0]"}`,
                                    children: lbl
                                }, mode, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 886,
                                    columnNumber: 13
                                }, this))
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 875,
                        columnNumber: 9
                    }, this),
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        ref: layersMenuRef,
                        className: "relative",
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                type: "button",
                                onClick: ()=>setLayersMenuOpen((v)=>!v),
                                "aria-expanded": layersMenuOpen,
                                className: `astro-glass-elevated astro-hover inline-flex items-center gap-2 rounded-xl px-3 py-1.5 text-[11px] font-medium text-[#E2E8F0] ${layersMenuOpen ? "border-[#F6D583]/60 text-[#F6D583] ring-1 ring-[#E5B84B]/30" : ""}`,
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$layers$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Layers$3e$__["Layers"], {
                                        className: "h-3.5 w-3.5 text-[#E5B84B]"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 913,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        children: copy.layersTitle
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 914,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "rounded bg-[#E5B84B]/18 px-1.5 py-0.5 font-mono text-[9px] text-[#F6D583] tabular-nums",
                                        children: [
                                            Object.values(layers).filter(Boolean).length,
                                            "/",
                                            layerItems.length
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 915,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        title: droneBackendOnline ? "Backend UAV M8-M11 connecté" : "Mode simulation local",
                                        className: `h-2 w-2 rounded-full ${droneBackendOnline ? "bg-[#22C55E] shadow-[0_0_8px_rgba(34,197,94,0.7)]" : "bg-[#E5B84B] shadow-[0_0_8px_rgba(229,184,75,0.65)]"}`
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 918,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 903,
                                columnNumber: 11
                            }, this),
                            layersMenuOpen && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "astro-glass-elevated absolute right-0 top-full z-[600] mt-2 w-[252px] rounded-xl p-3.5 shadow-2xl",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "mb-2.5 flex items-center justify-between border-b border-[#E5B84B]/18 pb-2",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                                className: "flex items-center gap-2",
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$lucide$2d$react$2f$dist$2f$esm$2f$icons$2f$layers$2e$mjs__$5b$app$2d$client$5d$__$28$ecmascript$29$__$3c$export__default__as__Layers$3e$__["Layers"], {
                                                        className: "h-3.5 w-3.5 text-[#E5B84B]"
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 936,
                                                        columnNumber: 19
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                        className: "font-display text-[12px] font-medium text-[#F8FAFC]",
                                                        children: copy.layersTitle
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 937,
                                                        columnNumber: 19
                                                    }, this)
                                                ]
                                            }, void 0, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 935,
                                                columnNumber: 17
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                                type: "button",
                                                onClick: onEnableAllLayers,
                                                className: "font-mono text-[9px] text-[#F6D583] hover:underline",
                                                children: "Tout activer"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 941,
                                                columnNumber: 17
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 934,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "space-y-1",
                                        children: layerItems.map((item)=>{
                                            const Icon = item.icon;
                                            const active = layers[item.key];
                                            return /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                                type: "button",
                                                onClick: ()=>onToggleLayer(item.key),
                                                className: "flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-[12px] transition-colors hover:bg-[#E5B84B]/10",
                                                children: [
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                        className: "flex items-center gap-2",
                                                        children: [
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(Icon, {
                                                                className: `h-3.5 w-3.5 ${item.color}`
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 962,
                                                                columnNumber: 25
                                                            }, this),
                                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                                className: "text-[#E2E8F0]",
                                                                children: item.label
                                                            }, void 0, false, {
                                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                                lineNumber: 963,
                                                                columnNumber: 25
                                                            }, this)
                                                        ]
                                                    }, void 0, true, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 961,
                                                        columnNumber: 23
                                                    }, this),
                                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                        className: `relative inline-flex h-4 w-8 shrink-0 items-center rounded-full transition-colors ${active ? "bg-[#E5B84B] shadow-[0_0_8px_rgba(229,184,75,0.35)]" : "bg-[#1E293B]/80"}`,
                                                        children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                            className: `inline-block h-3 w-3 transform rounded-full transition-transform ${active ? "translate-x-4 bg-[#070B18]" : "translate-x-0.5 bg-[#CBD5E1]"}`
                                                        }, void 0, false, {
                                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                            lineNumber: 972,
                                                            columnNumber: 25
                                                        }, this)
                                                    }, void 0, false, {
                                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                        lineNumber: 965,
                                                        columnNumber: 23
                                                    }, this)
                                                ]
                                            }, item.key, true, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 955,
                                                columnNumber: 21
                                            }, this);
                                        })
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 950,
                                        columnNumber: 15
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 933,
                                columnNumber: 13
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 902,
                        columnNumber: 9
                    }, this)
                ]
            }, void 0, true, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 870,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                className: "astro-glass-elevated pointer-events-none absolute bottom-16 left-1/3 z-[500] hidden sm:flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-mono text-[10px] font-medium text-[#F6D583]",
                children: [
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                        className: "inline-block h-2 w-2 rotate-45 bg-[#E5B84B] shadow-[0_0_8px_rgba(229,184,75,0.65)]"
                    }, void 0, false, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 991,
                        columnNumber: 9
                    }, this),
                    "SYNTHÉTIQUE"
                ]
            }, void 0, true, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 990,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$MapContainer$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["MapContainer"], {
                center: center,
                zoom: 11,
                zoomControl: false,
                className: "h-full w-full",
                children: [
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$TileLayer$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["TileLayer"], {
                        url: tileUrl,
                        attribution: tileAttr
                    }, baseMap, false, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1001,
                        columnNumber: 9
                    }, this),
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$ScaleControl$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["ScaleControl"], {
                        position: "bottomright",
                        imperial: false,
                        metric: true
                    }, void 0, false, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1002,
                        columnNumber: 9
                    }, this),
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(RecenterMap, {
                        center: center
                    }, void 0, false, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1003,
                        columnNumber: 9
                    }, this),
                    layers.zones && zones.map((z)=>{
                        const threat = zoneThreats[z.id];
                        const isHovered = hoveredZoneId === z.id;
                        const tooltipBody = /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                            className: "min-w-[215px] space-y-1 font-mono text-[10px]",
                            children: [
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "flex items-center justify-between gap-2 border-b border-[#E5B84B]/20 pb-1",
                                    children: [
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                            className: "font-semibold text-[#F6D583]",
                                            children: [
                                                z.id,
                                                " • ",
                                                z.name
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1013,
                                            columnNumber: 19
                                        }, this),
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                            className: `rounded px-1.5 py-0.5 text-[9px] font-semibold ${threat?.criticality === "CRITIQUE" ? "bg-[#EF4444]/25 text-[#FCA5A5]" : threat?.criticality === "MENACÉE" ? "bg-[#F59E0B]/25 text-[#FCD34D]" : "bg-[#38BDF8]/20 text-[#7DD3FC]"}`,
                                            children: threat?.criticality ?? (z.critical ? "CRITIQUE" : "SURVEILLÉE")
                                        }, void 0, false, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1016,
                                            columnNumber: 19
                                        }, this)
                                    ]
                                }, void 0, true, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1012,
                                    columnNumber: 17
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "text-[#CBD5E1]",
                                    children: z.category
                                }, void 0, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1028,
                                    columnNumber: 17
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "text-[9px] text-[#94A3B8]",
                                    children: z.exposureNote
                                }, void 0, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1029,
                                    columnNumber: 17
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "grid grid-cols-2 gap-1 border-t border-[#94A3B8]/15 pt-1 text-[9px] tabular-nums",
                                    children: [
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                            children: [
                                                "ETI:",
                                                " ",
                                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("strong", {
                                                    className: "text-[#F6D583]",
                                                    children: threat?.label ?? "—"
                                                }, void 0, false, {
                                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                    lineNumber: 1033,
                                                    columnNumber: 21
                                                }, this)
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1031,
                                            columnNumber: 19
                                        }, this),
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                            className: "text-right",
                                            children: [
                                                "Dist:",
                                                " ",
                                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("strong", {
                                                    className: "text-[#38BDF8]",
                                                    children: threat ? `${threat.distanceKm} km` : "—"
                                                }, void 0, false, {
                                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                    lineNumber: 1039,
                                                    columnNumber: 21
                                                }, this)
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1037,
                                            columnNumber: 19
                                        }, this),
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                            children: [
                                                "ROS:",
                                                " ",
                                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("strong", {
                                                    className: "text-[#E2E8F0]",
                                                    children: threat ? `${threat.rosMMin.toFixed(1)} m/m` : "—"
                                                }, void 0, false, {
                                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                    lineNumber: 1045,
                                                    columnNumber: 21
                                                }, this)
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1043,
                                            columnNumber: 19
                                        }, this),
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                            className: "text-right text-[#94A3B8]",
                                            children: [
                                                z.labelPos[0].toFixed(3),
                                                "°, ",
                                                z.labelPos[1].toFixed(3),
                                                "°"
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1049,
                                            columnNumber: 19
                                        }, this)
                                    ]
                                }, void 0, true, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1030,
                                    columnNumber: 17
                                }, this)
                            ]
                        }, void 0, true, {
                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                            lineNumber: 1011,
                            columnNumber: 15
                        }, this);
                        return /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$index$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["default"].Fragment, {
                            children: [
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polygon$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polygon"], {
                                    positions: z.polygon,
                                    pathOptions: {
                                        color: isHovered ? "#F6D583" : z.critical ? "#EF4444" : "#38BDF8",
                                        weight: isHovered ? 3 : 1.8,
                                        fillColor: z.critical ? "#EF4444" : "#38BDF8",
                                        fillOpacity: isHovered ? 0.36 : z.critical ? 0.24 : 0.2
                                    },
                                    eventHandlers: {
                                        mouseover: ()=>onHoverZone(z.id),
                                        mouseout: ()=>onHoverZone(null)
                                    },
                                    children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Tooltip$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Tooltip"], {
                                        sticky: true,
                                        className: "forestguard-tooltip",
                                        children: tooltipBody
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1078,
                                        columnNumber: 19
                                    }, this)
                                }, void 0, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1057,
                                    columnNumber: 17
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                                    position: z.labelPos,
                                    interactive: true,
                                    eventHandlers: {
                                        mouseover: ()=>onHoverZone(z.id),
                                        mouseout: ()=>onHoverZone(null)
                                    },
                                    icon: makePillLabel(z.critical ? `<div style="display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:5px;background:rgba(127,29,29,0.92);border:1px solid ${isHovered ? "#F6D583" : "#EF4444"};color:#FEE2E2;font-size:10px;font-weight:600;white-space:nowrap;box-shadow:${isHovered ? "0 0 12px rgba(246,213,131,0.55)" : "none"};"><span style="background:#EF4444;color:white;border-radius:9999px;width:13px;height:13px;display:inline-flex;align-items:center;justify-content:center;font-weight:800;">+</span>${z.id}<br/>${z.name}</div>` : `<div style="display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:5px;background:rgba(12,45,72,0.9);border:1px solid ${isHovered ? "#F6D583" : "#38BDF8"};color:#E0F2FE;font-size:10px;font-weight:600;white-space:nowrap;box-shadow:${isHovered ? "0 0 12px rgba(246,213,131,0.55)" : "none"};"><span style="width:7px;height:7px;border-radius:9999px;background:#38BDF8;"></span>${z.id} ${z.name}</div>`, [
                                        148,
                                        30
                                    ]),
                                    children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Tooltip$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Tooltip"], {
                                        direction: "top",
                                        className: "forestguard-tooltip",
                                        children: tooltipBody
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1096,
                                        columnNumber: 19
                                    }, this)
                                }, void 0, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1082,
                                    columnNumber: 17
                                }, this)
                            ]
                        }, z.id, true, {
                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                            lineNumber: 1056,
                            columnNumber: 15
                        }, this);
                    }),
                    layers.forecasts && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Fragment"], {
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polygon$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polygon"], {
                                positions: forecast6h,
                                pathOptions: {
                                    color: "#22D3EE",
                                    weight: timelineHoursOffset >= 5 ? 2.2 : 1.5,
                                    dashArray: "5 5",
                                    fillColor: "#22D3EE",
                                    fillOpacity: timelineHoursOffset >= 5 ? 0.14 : 0.05
                                }
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1107,
                                columnNumber: 13
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polygon$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polygon"], {
                                positions: forecast3h,
                                pathOptions: {
                                    color: "#22D3EE",
                                    weight: timelineHoursOffset >= 2.5 ? 2.2 : 1.6,
                                    dashArray: "5 4",
                                    fillColor: "#22D3EE",
                                    fillOpacity: timelineHoursOffset >= 2.5 ? 0.16 : 0.07
                                }
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1117,
                                columnNumber: 13
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polygon$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polygon"], {
                                positions: forecast1h,
                                pathOptions: {
                                    color: "#38BDF8",
                                    weight: 2,
                                    dashArray: "4 3",
                                    fillColor: "#38BDF8",
                                    fillOpacity: 0.14
                                }
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1127,
                                columnNumber: 13
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                                position: horizon1LabelPos,
                                interactive: false,
                                icon: makePillLabel(`<span style="padding:1px 6px;border-radius:4px;background:rgba(9,15,23,0.92);border:1px solid #22D3EE;color:#E0F2FE;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:700;white-space:nowrap;">+1h • ${Math.round(spreadAreasHa.h1)} ha</span>`, [
                                    92,
                                    20
                                ])
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1138,
                                columnNumber: 13
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                                position: horizon3LabelPos,
                                interactive: false,
                                icon: makePillLabel(`<span style="padding:1px 6px;border-radius:4px;background:rgba(9,15,23,0.92);border:1px solid #22D3EE;color:#E0F2FE;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:700;white-space:nowrap;">+3h • ${Math.round(spreadAreasHa.h3)} ha</span>`, [
                                    96,
                                    20
                                ])
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1146,
                                columnNumber: 13
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                                position: horizon6LabelPos,
                                interactive: false,
                                icon: makePillLabel(`<span style="padding:1px 6px;border-radius:4px;background:rgba(9,15,23,0.92);border:1px solid #22D3EE;color:#E0F2FE;font-family:var(--font-gotham),system-ui,sans-serif;font-size:10px;font-weight:700;white-space:nowrap;">+6h • ${Math.round(spreadAreasHa.h6)} ha</span>`, [
                                    100,
                                    20
                                ])
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1154,
                                columnNumber: 13
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1106,
                        columnNumber: 11
                    }, this),
                    layers.footprint && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Fragment"], {
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polygon$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polygon"], {
                                positions: observedPerimeter,
                                pathOptions: {
                                    color: "#EF4444",
                                    weight: 2.5,
                                    fillColor: "#EA580C",
                                    fillOpacity: 0.28
                                }
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1168,
                                columnNumber: 13
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                                position: obsLabelPos,
                                interactive: false,
                                icon: makePillLabel(`<span style="padding:2px 8px;border-radius:4px;background:rgba(127,29,29,0.92);border:1px solid #EF4444;color:#FEE2E2;font-size:10px;font-weight:700;white-space:nowrap;">${copy.legendEstimated}</span>`, [
                                    128,
                                    22
                                ])
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1177,
                                columnNumber: 13
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1167,
                        columnNumber: 11
                    }, this),
                    layers.coverage && coveredRings.map((ring, idx)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polygon$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polygon"], {
                            positions: ring,
                            pathOptions: {
                                color: "#A855F7",
                                weight: 1.5,
                                fillColor: "#A855F7",
                                fillOpacity: 0.2
                            }
                        }, `cov-${idx}`, false, {
                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                            lineNumber: 1191,
                            columnNumber: 13
                        }, this)),
                    layers.detections && hotspots.map((hs)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$CircleMarker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["CircleMarker"], {
                            center: [
                                hs.lat,
                                hs.lon
                            ],
                            radius: hs.frpMw >= 80 ? 5.5 : 4,
                            pathOptions: {
                                color: "#FEF08A",
                                weight: 1,
                                fillColor: hs.frpMw >= 80 ? "#F97316" : "#FACC15",
                                fillOpacity: 0.92
                            },
                            children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Tooltip$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Tooltip"], {
                                direction: "top",
                                className: "forestguard-tooltip",
                                children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "font-mono text-[10px]",
                                    children: [
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                            className: "font-semibold text-[#F59E0B]",
                                            children: hs.id
                                        }, void 0, false, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1219,
                                            columnNumber: 19
                                        }, this),
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                            children: [
                                                "FRP: ",
                                                hs.frpMw.toFixed(1),
                                                " MW • ",
                                                hs.time
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1220,
                                            columnNumber: 19
                                        }, this)
                                    ]
                                }, void 0, true, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1218,
                                    columnNumber: 17
                                }, this)
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1217,
                                columnNumber: 15
                            }, this)
                        }, hs.id, false, {
                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                            lineNumber: 1206,
                            columnNumber: 13
                        }, this)),
                    layers.depots && depots.map((d)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                            position: [
                                d.lat,
                                d.lon
                            ],
                            icon: makeDepotIcon(d.depot_id, d.depot_id === selectedDepotId),
                            eventHandlers: {
                                click: ()=>onSelectDepot(d.depot_id)
                            },
                            children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Tooltip$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Tooltip"], {
                                direction: "top",
                                className: "forestguard-tooltip",
                                children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "space-y-0.5 text-[11px]",
                                    children: [
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                            className: "font-semibold text-[#F59E0B]",
                                            children: [
                                                d.name,
                                                " (",
                                                d.depot_id,
                                                ")"
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1241,
                                            columnNumber: 19
                                        }, this),
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                            className: "font-mono text-[10px] text-[#CBD5E1]",
                                            children: [
                                                "UAV: ",
                                                d.profile.model,
                                                " • Max Battery:",
                                                " ",
                                                Math.round(d.profile.max_battery_s / 60),
                                                " min"
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1244,
                                            columnNumber: 19
                                        }, this),
                                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                            className: "font-mono text-[10px] text-[#94A3B8]",
                                            children: [
                                                "Max Safe Wind:",
                                                " ",
                                                (d.profile.max_sustained_wind_ms * 3.6).toFixed(0),
                                                " km/h • RTB Reserve:",
                                                " ",
                                                Math.round(d.profile.return_reserve_fraction * 100),
                                                "%"
                                            ]
                                        }, void 0, true, {
                                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                            lineNumber: 1248,
                                            columnNumber: 19
                                        }, this)
                                    ]
                                }, void 0, true, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1240,
                                    columnNumber: 17
                                }, this)
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1239,
                                columnNumber: 15
                            }, this)
                        }, d.depot_id, false, {
                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                            lineNumber: 1231,
                            columnNumber: 13
                        }, this)),
                    layers.dronePath && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Fragment"], {
                        children: [
                            transitLines.map((seg, i)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polyline$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polyline"], {
                                    positions: seg,
                                    pathOptions: {
                                        color: "#22C55E",
                                        weight: 1.8,
                                        dashArray: "5 5",
                                        opacity: 0.75
                                    }
                                }, `tr-${i}`, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1263,
                                    columnNumber: 15
                                }, this)),
                            surveyLines.map((seg, i)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Polyline$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Polyline"], {
                                    positions: seg,
                                    pathOptions: {
                                        color: "#22C55E",
                                        weight: 2.6,
                                        opacity: 0.95
                                    }
                                }, `sv-${i}`, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1275,
                                    columnNumber: 15
                                }, this)),
                            dronePosition && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                                position: dronePosition,
                                icon: makeDroneIcon(110),
                                children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Tooltip$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Tooltip"], {
                                    direction: "top",
                                    className: "forestguard-tooltip",
                                    children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "font-mono text-[10px] text-[#22C55E]",
                                        children: "Atlas-Recon-X1 (Simulated Telemetry)"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1288,
                                        columnNumber: 19
                                    }, this)
                                }, void 0, false, {
                                    fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                    lineNumber: 1287,
                                    columnNumber: 17
                                }, this)
                            }, void 0, false, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1286,
                                columnNumber: 15
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1261,
                        columnNumber: 11
                    }, this),
                    layers.wind && WIND_FIELD_ANCHORS.map((anchor)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])(__TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$react$2d$leaflet$2f$lib$2f$Marker$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["Marker"], {
                            position: anchor.pos,
                            interactive: false,
                            icon: makeWindArrowIcon(windToDeg, windSpeedKmh, anchor.delayMs)
                        }, anchor.id, false, {
                            fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                            lineNumber: 1299,
                            columnNumber: 13
                        }, this))
                ]
            }, void 0, true, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 995,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                className: "astro-glass-elevated pointer-events-auto absolute bottom-3.5 left-3.5 z-[500] rounded-xl px-3.5 py-2.5 text-[11px] text-[#E2E8F0]",
                children: [
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        className: "mb-1.5 font-display text-[11px] font-medium uppercase tracking-wider text-[#F6D583]",
                        children: copy.legendTitle
                    }, void 0, false, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1310,
                        columnNumber: 9
                    }, this),
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        className: "space-y-1",
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-2",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "h-0.5 w-4 bg-[#EF4444]"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1315,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        children: copy.legendEstimated
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1316,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1314,
                                columnNumber: 11
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-2",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "h-0.5 w-4 border-t-2 border-dashed border-[#22D3EE]"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1319,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        children: copy.legendForecasts
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1320,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1318,
                                columnNumber: 11
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-2",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "h-2.5 w-4 rounded-[2px] border border-[#38BDF8] bg-[#38BDF8]/25"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1323,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        children: copy.legendZones
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1324,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1322,
                                columnNumber: 11
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-2",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "h-0.5 w-4 bg-[#22C55E]"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1327,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        children: copy.legendDronePath
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1328,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1326,
                                columnNumber: 11
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-2",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "ml-1 h-2 w-2 rounded-full bg-[#F59E0B] shadow-[0_0_6px_#F59E0B]"
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1331,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "ml-1",
                                        children: copy.legendHotspots
                                    }, void 0, false, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1332,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1330,
                                columnNumber: 11
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-2",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("svg", {
                                        width: "14",
                                        height: "14",
                                        viewBox: "0 0 24 24",
                                        fill: "none",
                                        stroke: windStrokeColor(windSpeedKmh),
                                        strokeWidth: "2.3",
                                        className: "ml-0.5 shrink-0",
                                        style: {
                                            transform: `rotate(${windToDeg}deg)`
                                        },
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                d: "M9 20 C5 15, 16 11, 12 4.5",
                                                strokeLinecap: "round"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 1345,
                                                columnNumber: 15
                                            }, this),
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("path", {
                                                d: "M8.5 7.5 L12 3.5 L15.5 7.5",
                                                strokeLinecap: "round",
                                                strokeLinejoin: "round"
                                            }, void 0, false, {
                                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                                lineNumber: 1346,
                                                columnNumber: 15
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1335,
                                        columnNumber: 13
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$node_modules$2f$next$2f$dist$2f$compiled$2f$react$2f$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$client$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        className: "ml-0.5",
                                        children: [
                                            copy.layers.wind,
                                            " (",
                                            Math.round(windSpeedKmh),
                                            " km/h)"
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                        lineNumber: 1352,
                                        columnNumber: 13
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                                lineNumber: 1334,
                                columnNumber: 11
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                        lineNumber: 1313,
                        columnNumber: 9
                    }, this)
                ]
            }, void 0, true, {
                fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
                lineNumber: 1309,
                columnNumber: 7
            }, this)
        ]
    }, void 0, true, {
        fileName: "[project]/components/cockpit/CockpitMapCanvas.tsx",
        lineNumber: 373,
        columnNumber: 5
    }, this);
}
_s1(CockpitMapCanvas, "aRHCoDM8f4LRxEPyZsTwu0CxAbA=");
_c1 = CockpitMapCanvas;
var _c, _c1;
__turbopack_context__.k.register(_c, "RecenterMap");
__turbopack_context__.k.register(_c1, "CockpitMapCanvas");
if (typeof globalThis.$RefreshHelpers$ === 'object' && globalThis.$RefreshHelpers !== null) {
    __turbopack_context__.k.registerExports(__turbopack_context__.m, globalThis.$RefreshHelpers$);
}
}),"[project]/components/cockpit/CockpitMapCanvas.tsx [app-client] (ecmascript, next/dynamic entry)",(function(__turbopack_context__){

__turbopack_context__.n(__turbopack_context__.i("[project]/components/cockpit/CockpitMapCanvas.tsx [app-client] (ecmascript)"));
})]);

//# sourceMappingURL=components_cockpit_CockpitMapCanvas_tsx_1ei0x_-yh3noz._.js.map