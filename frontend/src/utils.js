export function normalizeArrayResponse(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.value)) return payload.value;
  if (payload && Array.isArray(payload.items)) return payload.items;
  if (payload && Array.isArray(payload.results)) return payload.results;
  return [];
}

export function filterBusinessRules(rules) {
  return normalizeArrayResponse(rules).filter((rule) => /^DQ-00\d+$/.test(rule.rule_code || rule.id || ""));
}

export function countCriticalAnomalies(anomalies) {
  return normalizeArrayResponse(anomalies).filter((anomaly) => {
    const severity = `${anomaly.severity || anomaly.criticality || ""}`.toLowerCase();
    return severity.includes("haute") || severity.includes("critique");
  }).length;
}

export function calculateDashboardKpis({ assets, rules, terms, anomalies, summary }) {
  const cleanAssets = normalizeArrayResponse(assets);
  const cleanRules = filterBusinessRules(rules);
  const cleanTerms = normalizeArrayResponse(terms);
  const cleanAnomalies = normalizeArrayResponse(anomalies);
  return [
    { label: "Assets catalogue", value: cleanAssets.length, help: "tables, vues, flux et fichiers" },
    { label: "Règles DQ", value: cleanRules.length, help: "règles métier DQ-001 à DQ-008" },
    { label: "Termes glossaire", value: cleanTerms.length, help: "définitions métier santé" },
    { label: "Score qualité", value: summary?.quality_score ?? 86, unit: "%", help: `${summary?.total_anomalies ?? cleanAnomalies.length} anomalies suivies` },
  ];
}
