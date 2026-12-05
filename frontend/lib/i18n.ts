export type UILang = "fr" | "ar" | "en";

export interface CockpitCopy {
  brandTitle: string;
  scenarioLabel: string;
  simClockLabel: string;
  dataAgeLabel: string;
  exportPdf: string;
  layersTitle: string;
  layers: {
    detections: string;
    footprint: string;
    forecasts: string;
    zones: string;
    wind: string;
    depots: string;
    dronePath: string;
    coverage: string;
  };
  legendTitle: string;
  legendEstimated: string;
  legendIncidentFootprints: string;
  legendForecasts: string;
  legendZones: string;
  legendDronePath: string;
  legendHotspots: string;
  /** "{shown}" and "{total}" are replaced: M0 detections drawn / in the map's box. */
  legendHotspotsShown: string;
  legendHotspotsUnavailable: string;
  legendFrpUnknown: string;
  actions: {
    injectHotspot: string;
    changeWind: string;
    depotBattery: string;
    beforeAfter: string;
  };
  timeline: {
    observed: string;
    forecast: string;
  };
  rightPanel: {
    evidence: string;
    classification: string;
    vegetationFire: string;
    threats: string;
    zoneCol: string;
    statusCol: string;
    etiCol: string;
    alerts: string;
    droneMission: string;
    coverageLabel: string;
    returnBatteryLabel: string;
    flightTimeLabel: string;
    disclaimer: string;
    critical: string;
    monitored: string;
  };
  landing: {
    badge: string;
    headline: string;
    subhead: string;
    enterCockpit: string;
    openAnalytics: string;
    disclaimer: string;
  };
}

export const UI_COPY: Record<UILang, CockpitCopy> = {
  fr: {
    brandTitle: "Orbital Early Warning",
    scenarioLabel: "Scénario",
    simClockLabel: "Horloge simulée",
    dataAgeLabel: "Données",
    exportPdf: "Exporter PDF",
    layersTitle: "Couches",
    layers: {
      detections: "Détections",
      footprint: "Empreinte",
      forecasts: "Prévisions",
      zones: "Zones",
      wind: "Vent",
      depots: "Dépôts",
      dronePath: "Trajet drone",
      coverage: "Couverture",
    },
    legendTitle: "Légende",
    legendEstimated: "Périmètre KAB-0412 (constant, non observé)",
    legendIncidentFootprints: "Emprises estimées P1 (P3, non vérifiées)",
    legendForecasts: "Prévisions (+1h, +3h, +6h)",
    legendZones: "Zones protégées",
    legendDronePath: "Trajet drone",
    legendHotspots: "Points chauds",
    legendHotspotsShown: "{shown} plus récentes sur {total} (base M0)",
    legendHotspotsUnavailable: "indisponibles",
    legendFrpUnknown: "FRP inconnue",
    actions: {
      injectHotspot: "Injecter un point chaud",
      changeWind: "Changer le vent",
      depotBattery: "Dépôt / batterie",
      beforeAfter: "Avant / Après",
    },
    timeline: {
      observed: "Observé",
      forecast: "Prévision",
    },
    rightPanel: {
      evidence: "Preuves",
      classification: "Classification",
      vegetationFire: "Feu de végétation",
      threats: "Menaces",
      zoneCol: "Zone",
      statusCol: "Statut",
      etiCol: "ETI",
      alerts: "Alertes",
      droneMission: "Mission drone",
      coverageLabel: "Couverture",
      returnBatteryLabel: "Batterie retour",
      flightTimeLabel: "Temps de vol",
      disclaimer: "Simulation, pas une autorisation de vol",
      critical: "CRITIQUE",
      monitored: "SURVEILLÉE",
    },
    landing: {
      badge: "HACKATHON M7ARI9 • ALGÉRIE DU NORD • M0 → P2/P3 → M8–M11",
      headline: "Surveillance Orbitale des Feux de Forêt & Reconnaissance Drone",
      subhead:
        "Plateforme unifiée d'alerte précoce reliant détection satellite FIRMS/EONET, propagation anisotrope (+1h/+3h/+6h), évaluation des zones protégées et planification de mission UAV sous contrainte de vent et batterie.",
      enterCockpit: "Ouvrir le Cockpit M7ARI9",
      openAnalytics: "Vue Analytique & Rapports",
      disclaimer:
        "Simulation logicielle hors ligne uniquement. Aucune autorisation de vol ni commande réelle d'aéronef.",
    },
  },
  ar: {
    brandTitle: "الإنذار المداري المبكر",
    scenarioLabel: "السيناريو",
    simClockLabel: "الساعة المحاكاة",
    dataAgeLabel: "البيانات",
    exportPdf: "تصدير PDF",
    layersTitle: "الطبقات",
    layers: {
      detections: "الرصد الحراري",
      footprint: "نطاق الحريق",
      forecasts: "التوقعات",
      zones: "المناطق المحمية",
      wind: "الرياح",
      depots: "القواعد",
      dronePath: "مسار الدرون",
      coverage: "التغطية",
    },
    legendTitle: "المفتاح",
    legendEstimated: "محيط KAB-0412 (ثابت، غير مرصود)",
    legendIncidentFootprints: "نطاقات P1 المقدّرة (P3، غير مؤكدة)",
    legendForecasts: "التوقعات (+1س، +3س، +6س)",
    legendZones: "مناطق محمية",
    legendDronePath: "مسار الطائرة",
    legendHotspots: "بؤر حرارية",
    legendHotspotsShown: "أحدث {shown} من أصل {total} (قاعدة M0)",
    legendHotspotsUnavailable: "غير متاحة",
    legendFrpUnknown: "FRP غير معروفة",
    actions: {
      injectHotspot: "إضافة بؤرة حرارية",
      changeWind: "تعديل الرياح",
      depotBattery: "القاعدة / البطارية",
      beforeAfter: "قبل / بعد",
    },
    timeline: {
      observed: "مرصود",
      forecast: "توقع",
    },
    rightPanel: {
      evidence: "المصادر",
      classification: "التصنيف",
      vegetationFire: "حريق غابات",
      threats: "التهديدات",
      zoneCol: "المنطقة",
      statusCol: "الحالة",
      etiCol: "الوقت المتوقع",
      alerts: "التنبيهات",
      droneMission: "مهمة الدرون",
      coverageLabel: "التغطية",
      returnBatteryLabel: "بطارية العودة",
      flightTimeLabel: "مدة الطيران",
      disclaimer: "محاكاة برمجية فقط، ليست تصريح طيران",
      critical: "حرج",
      monitored: "مراقبة",
    },
    landing: {
      badge: "هاكاثون M7ARI9 • شمال الجزائر • M0 → P2/P3 → M8–M11",
      headline: "نظام الإنذار المداري المبكر لحرائق الغابات واستطلاع الدرون",
      subhead:
        "منصة موحدة تربط الرصد الفضائي، توقع انتشار الحرائق، تقييم تهديد القرى والمحميات، وتخطيط مهام الطائرات المسيرة حسب الرياح والبطارية.",
      enterCockpit: "فتح غرفة القيادة M7ARI9",
      openAnalytics: "التحليلات والتقارير",
      disclaimer:
        "محاكاة برمجية فقط وليست ترخيصاً للطيران أو أمراً فعلياً للطائرات.",
    },
  },
  en: {
    brandTitle: "Orbital Early Warning",
    scenarioLabel: "Scenario",
    simClockLabel: "Sim clock",
    dataAgeLabel: "Data age",
    exportPdf: "Export PDF",
    layersTitle: "Layers",
    layers: {
      detections: "Detections",
      footprint: "Footprint",
      forecasts: "Forecasts",
      zones: "Zones",
      wind: "Wind",
      depots: "Depots",
      dronePath: "Drone path",
      coverage: "Coverage",
    },
    legendTitle: "Legend",
    legendEstimated: "KAB-0412 perimeter (constant, not observed)",
    legendIncidentFootprints: "P1 estimated footprints (P3, unverified)",
    legendForecasts: "Forecasts (+1h, +3h, +6h)",
    legendZones: "Protected zones",
    legendDronePath: "Drone path",
    legendHotspots: "Hotspots",
    legendHotspotsShown: "{shown} newest of {total} (M0 baseline)",
    legendHotspotsUnavailable: "unavailable",
    legendFrpUnknown: "Unknown FRP",
    actions: {
      injectHotspot: "Inject hotspot",
      changeWind: "Change wind",
      depotBattery: "Depot / battery",
      beforeAfter: "Before / After",
    },
    timeline: {
      observed: "Observed",
      forecast: "Forecast",
    },
    rightPanel: {
      evidence: "Evidence",
      classification: "Classification",
      vegetationFire: "Vegetation fire",
      threats: "Threats",
      zoneCol: "Zone",
      statusCol: "Status",
      etiCol: "ETI",
      alerts: "Alerts",
      droneMission: "Drone mission",
      coverageLabel: "Coverage",
      returnBatteryLabel: "Return battery",
      flightTimeLabel: "Flight time",
      disclaimer: "Simulation only — not flight authorization",
      critical: "CRITICAL",
      monitored: "MONITORED",
    },
    landing: {
      badge: "M7ARI9 HACKATHON • NORTHERN ALGERIA • M0 → P2/P3 → M8–M11",
      headline: "Orbital Wildfire Early Warning & UAV Reconnaissance Command",
      subhead:
        "Unified intelligence platform combining satellite thermal detections, anisotropic fire spread modeling (+1h/+3h/+6h), protected-zone threat ETI, and battery/wind-constrained UAV mission simulation.",
      enterCockpit: "Launch M7ARI9 Cockpit",
      openAnalytics: "Full Analytics & Workspace",
      disclaimer:
        "Offline software simulation only. Not flight authorization or a command to any aircraft.",
    },
  },
};
