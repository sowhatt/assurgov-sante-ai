import { describe, expect, it } from "vitest";
import { calculateDashboardKpis, countCriticalAnomalies, filterBusinessRules, normalizeArrayResponse } from "./utils";

describe("Sprint 6 frontend utilities", () => {
  it("normalise les réponses tableau et PowerShell value", () => {
    expect(normalizeArrayResponse([{ id: 1 }])).toHaveLength(1);
    expect(normalizeArrayResponse({ value: [{ id: 1 }, { id: 2 }] })).toHaveLength(2);
    expect(normalizeArrayResponse(null)).toEqual([]);
  });

  it("filtre les vraies règles métier DQ", () => {
    const rules = [
      { rule_code: "DQ-001" },
      { rule_code: "DQ-008" },
      { rule_code: "DQ-TST-123" },
    ];
    expect(filterBusinessRules(rules)).toHaveLength(2);
  });

  it("compte les anomalies critiques", () => {
    const anomalies = [{ severity: "Haute" }, { severity: "Moyenne" }, { criticality: "Critique" }];
    expect(countCriticalAnomalies(anomalies)).toBe(2);
  });

  it("calcule les KPI du dashboard", () => {
    const kpis = calculateDashboardKpis({ assets: [{}, {}], rules: [{ rule_code: "DQ-001" }], terms: [{}], anomalies: [], summary: { quality_score: 91 } });
    expect(kpis).toHaveLength(4);
    expect(kpis[3].value).toBe(91);
  });
});
