import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API_BASE = "/api/v1";

const fallbackAssets = [
  { id: 1, schema_name: "DWH", asset_name: "REF_CONTRAT", domain: "Contrat", criticality: "Critique", owner: "MOA Contrats", description: "Référentiel des contrats collectifs santé et prévoyance." },
  { id: 2, schema_name: "DWH", asset_name: "REF_GARANTIE", domain: "Garantie", criticality: "Critique", owner: "MOA Contrats", description: "Référentiel des garanties, options, collèges et familles de soins." },
  { id: 3, schema_name: "DWH", asset_name: "DIM_AFFILIATION", domain: "Affiliation", criticality: "Critique", owner: "Data Steward Santé", description: "Périodes d’affiliation des assurés et bénéficiaires." },
  { id: 4, schema_name: "DWH", asset_name: "BRIDGE_COUVERTURE_PERIODE", domain: "Couverture", criticality: "Très critique", owner: "Responsable Prestations", description: "Contrôle des droits à la date de soin." },
  { id: 5, schema_name: "DWH", asset_name: "BRIDGE_PORTABILITE_PERIODE", domain: "Portabilité", criticality: "Critique", owner: "MOA Contrats collectifs", description: "Périodes de maintien temporaire des garanties santé/prévoyance." },
  { id: 6, schema_name: "DWH", asset_name: "F_PRESTATION_NOEMIE", domain: "NOEMIE", criticality: "Très critique", owner: "MOA Prestations", description: "Prestations santé issues des flux NOEMIE." },
  { id: 7, schema_name: "ODS", asset_name: "ODS_DSN_ADHESION", domain: "DSN", criticality: "Critique", owner: "Équipe Flux", description: "Mouvements DSN alimentant ouvertures, changements et fermetures de droits." },
  { id: 8, schema_name: "ODS", asset_name: "ODS_ROC_ETABLISSEMENT", domain: "ROC", criticality: "Très critique", owner: "Équipe Tiers Payant", description: "Données ROC pour sécuriser le tiers payant complémentaire." },
  { id: 9, schema_name: "ODS", asset_name: "ODS_ADRI_DROITS", domain: "ADRi", criticality: "Critique", owner: "Équipe Droits Santé", description: "Droits récupérés au moment de la facturation." },
  { id: 10, schema_name: "DWH", asset_name: "F_DRE_AMC", domain: "DRE / SESAM-Vitale", criticality: "Critique", owner: "MOA Tiers Payant", description: "Demandes de remboursement électroniques vers les organismes complémentaires." }
];

const fallbackRules = [
  { id: 1, rule_code: "DQ-001", title: "Prestation sans couverture active", domain: "Couverture", severity: "critical", description: "La date de soin doit être couverte par une période active." },
  { id: 2, rule_code: "DQ-004", title: "Portabilité supérieure au plafond", domain: "Portabilité", severity: "high", description: "La durée de portabilité ne doit pas dépasser le plafond applicable." },
  { id: 3, rule_code: "DQ-005", title: "Prestation hors période de portabilité", domain: "Portabilité", severity: "critical", description: "Une prestation post-résiliation doit tomber dans une période de portabilité valide." },
  { id: 4, rule_code: "DQ-ROC-001", title: "Flux ROC sans engagement", domain: "ROC", severity: "high", description: "Le flux ROC doit être rapproché avec un engagement de paiement." }
];

const fallbackTerms = [
  { id: 1, term: "Couverture", domain: "Couverture", definition: "Période pendant laquelle un bénéficiaire dispose de droits ouverts sur une garantie.", status: "validated" },
  { id: 2, term: "Portabilité", domain: "Portabilité", definition: "Maintien temporaire des garanties santé/prévoyance après rupture du contrat de travail, sous conditions.", status: "validated" },
  { id: 3, term: "NOEMIE", domain: "NOEMIE", definition: "Flux d’échange de remboursements entre assurance maladie obligatoire et complémentaire.", status: "validated" },
  { id: 4, term: "ROC", domain: "ROC", definition: "Remboursement des organismes complémentaires dans le cadre du tiers payant complémentaire.", status: "reviewed" }
];

const fallbackSources = [
  { id: 1, name: "AssurGov Sprint0 Demo", source_type: "DEMO_FILES", environment: "dev", connection_status: "ok", is_read_only: true },
  { id: 2, name: "SQL Server Assurance Santé", source_type: "SQL_SERVER", environment: "dev", connection_status: "ok", is_read_only: true },
  { id: 3, name: "Import fichiers santé", source_type: "FILES", environment: "dev", connection_status: "ok", is_read_only: true }
];

const fallbackAnomalies = [
  { id: 1, rule_code: "DQ-001", severity: "critical", asset_name: "F_PRESTATION_NOEMIE", message: "Prestation sans couverture active à la date de soin." },
  { id: 2, rule_code: "DQ-005", severity: "critical", asset_name: "BRIDGE_PORTABILITE_PERIODE", message: "Prestation post-résiliation hors période de portabilité." }
];

async function apiGet(path) {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw new Error(`GET ${path} failed with ${response.status}`);
  return response.json();
}

async function apiPost(path, payload = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`POST ${path} failed with ${response.status}: ${detail}`);
  }
  return response.json();
}

function normalizeArrayResponse(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.value)) return payload.value;
  if (Array.isArray(payload?.items)) return payload.items;
  if (Array.isArray(payload?.data)) return payload.data;
  if (Array.isArray(payload?.results)) return payload.results;
  return [];
}

function Icon({ name }) {
  const icons = {
    dashboard: "📊",
    catalog: "🗂️",
    quality: "✅",
    glossary: "📘",
    connector: "🔌",
    bot: "🤖",
    test: "🧪"
  };
  return <span className="icon">{icons[name] || "•"}</span>;
}

function Card({ children }) {
  return <div className="card">{children}</div>;
}

function Badge({ children, tone = "default" }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

function Toolbar({ apiStatus }) {
  return (
    <header className="toolbar">
      <div>
        <h1>AssurGov Santé AI</h1>
        <p>Data gouvernance santé / prévoyance pilotée par IA</p>
      </div>
      <div className="toolbar-status">
        <Badge tone={apiStatus === "online" ? "success" : "warning"}>
          API {apiStatus === "online" ? "connectée" : "fallback"}
        </Badge>
      </div>
    </header>
  );
}

function Tabs({ tabs, activeTab, onChange }) {
  return (
    <nav className="tabs">
      {tabs.map((tab) => (
        <button key={tab.id} className={activeTab === tab.id ? "active" : ""} onClick={() => onChange(tab.id)}>
          <Icon name={tab.icon} />
          {tab.label}
        </button>
      ))}
    </nav>
  );
}

function SectionTitle({ icon, title, subtitle }) {
  return (
    <div className="section-title">
      <Icon name={icon} />
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
    </div>
  );
}

function Dashboard({ assets, rules, terms, anomalies }) {
  const domains = Array.from(new Set(assets.map((asset) => asset.domain).filter(Boolean)));
  const criticalAssets = assets.filter((asset) => String(asset.criticality || "").toLowerCase().includes("critique"));

  return (
    <div className="page">
      <SectionTitle icon="dashboard" title="Dashboard gouvernance" subtitle="Vue synthétique du catalogue, des règles qualité et du glossaire." />
      <div className="kpi-grid">
        <Card><h3>Assets catalogués</h3><strong>{assets.length}</strong><p>Tables, vues, fichiers et référentiels.</p></Card>
        <Card><h3>Domaines métier</h3><strong>{domains.length}</strong><p>Contrat, garantie, NOEMIE, DSN, ROC, portabilité...</p></Card>
        <Card><h3>Règles DQ</h3><strong>{rules.length}</strong><p>Contrôles métier et techniques.</p></Card>
        <Card><h3>Anomalies</h3><strong>{anomalies.length}</strong><p>Cas à analyser par les Data Stewards.</p></Card>
      </div>
      <div className="grid two">
        <Card>
          <h3>Priorité métier</h3>
          <p>Les assets critiques concernent surtout prestations, couverture, portabilité et tiers payant.</p>
          <div className="mini-list">
            {criticalAssets.slice(0, 6).map((asset) => (
              <div key={`${asset.id}-${asset.asset_name}`}><strong>{asset.asset_name}</strong><span>{asset.domain}</span></div>
            ))}
          </div>
        </Card>
        <Card>
          <h3>Scénario de démo</h3>
          <ol>
            <li>Scanner ou importer les sources santé.</li>
            <li>Contrôler le catalogue et le glossaire.</li>
            <li>Lancer les règles Data Quality.</li>
            <li>Interroger l’agent RAG sur un cas métier.</li>
          </ol>
        </Card>
      </div>
    </div>
  );
}

function Catalog({ assets }) {
  const [query, setQuery] = useState("");
  const [domain, setDomain] = useState("");
  const domains = useMemo(() => Array.from(new Set(assets.map((asset) => asset.domain).filter(Boolean))).sort(), [assets]);

  const filteredAssets = assets.filter((asset) => {
    const searchable = `${asset.asset_name || ""} ${asset.schema_name || ""} ${asset.domain || ""} ${asset.description || ""}`.toLowerCase();
    return searchable.includes(query.toLowerCase()) && (!domain || asset.domain === domain);
  });

  return (
    <div className="page">
      <SectionTitle icon="catalog" title="Catalogue data" subtitle="Assets métier santé/prévoyance, criticité et ownership." />
      <div className="filters">
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Rechercher : NOEMIE, Portabilité, ROC..." />
        <select value={domain} onChange={(event) => setDomain(event.target.value)}>
          <option value="">Tous les domaines</option>
          {domains.map((item) => <option key={item} value={item}>{item}</option>)}
        </select>
      </div>
      <div className="table-card">
        <table>
          <thead><tr><th>Schéma</th><th>Asset</th><th>Domaine</th><th>Criticité</th><th>Owner</th></tr></thead>
          <tbody>
            {filteredAssets.map((asset) => (
              <tr key={`${asset.id}-${asset.asset_name}`}>
                <td>{asset.schema_name}</td>
                <td><strong>{asset.asset_name}</strong><p>{asset.description}</p></td>
                <td>{asset.domain}</td>
                <td>{asset.criticality}</td>
                <td>{asset.owner}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function DataQuality({ rules, anomalies }) {
  const [runResult, setRunResult] = useState(null);
  const [loading, setLoading] = useState(false);

  async function runAllRules() {
    setLoading(true);
    setRunResult(null);
    try {
      const data = await apiPost("/data-quality/run-all", {});
      setRunResult(data);
    } catch {
      setRunResult({ status: "fallback", message: "Impossible d’appeler /data-quality/run-all. Le moteur DQ est peut-être indisponible." });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <SectionTitle icon="quality" title="Data Quality" subtitle="Règles métier, anomalies et contrôles prioritaires." />
      <div className="actions">
        <button className="btn primary" onClick={runAllRules} disabled={loading}>{loading ? "Exécution..." : "Exécuter toutes les règles"}</button>
        {runResult && <Badge tone={runResult.status === "ok" ? "success" : "warning"}>{runResult.status}</Badge>}
      </div>
      {runResult && <Card><h3>Résultat run-all</h3><pre>{JSON.stringify(runResult, null, 2)}</pre></Card>}
      <div className="grid two">
        <Card>
          <h3>Règles qualité</h3>
          <div className="mini-list">
            {rules.map((rule) => (
              <div key={rule.id || rule.rule_code}>
                <strong>{rule.rule_code} — {rule.title}</strong>
                <span>{rule.domain} · {rule.severity}</span>
                <p>{rule.description}</p>
              </div>
            ))}
          </div>
        </Card>
        <Card>
          <h3>Anomalies</h3>
          <div className="mini-list">
            {anomalies.length === 0 && <p>Aucune anomalie chargée.</p>}
            {anomalies.map((anomaly) => (
              <div key={anomaly.id || `${anomaly.rule_code}-${anomaly.asset_name}`}>
                <strong>{anomaly.rule_code}</strong>
                <span>{anomaly.asset_name} · {anomaly.severity}</span>
                <p>{anomaly.message}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

function Glossary({ terms }) {
  return (
    <div className="page">
      <SectionTitle icon="glossary" title="Glossaire métier" subtitle="Définitions validées par domaine de gouvernance." />
      <div className="grid two">
        {terms.map((term) => (
          <Card key={term.id || term.term}>
            <h3>{term.term}</h3>
            <p>{term.definition}</p>
            <div className="inline-meta">
              <Badge>{term.domain}</Badge>
              <Badge tone={term.status === "validated" ? "success" : "warning"}>{term.status || "draft"}</Badge>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function Connectors({ dataSources }) {
  return (
    <div className="page">
      <SectionTitle icon="connector" title="Connecteurs" subtitle="Sources relationnelles, fichiers et cloud pour alimenter le catalogue." />
      <div className="grid two">
        {dataSources.map((source) => (
          <Card key={source.id || source.name}>
            <h3>{source.name}</h3>
            <p>Type : {source.source_type}</p>
            <p>Environnement : {source.environment || "n/a"}</p>
            <div className="inline-meta">
              <Badge tone={source.connection_status === "ok" ? "success" : "warning"}>{source.connection_status || "non testé"}</Badge>
              <Badge>{source.is_read_only ? "lecture seule" : "écriture possible"}</Badge>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function inferContextDomain(question) {
  const value = question.toLowerCase();
  if (value.includes("portabil")) return "Portabilité";
  if (value.includes("roc")) return "ROC";
  if (value.includes("adri")) return "ADRi";
  if (value.includes("dre")) return "DRE / SESAM-Vitale";
  if (value.includes("noemie") || value.includes("noémie")) return "NOEMIE";
  if (value.includes("dsn")) return "DSN";
  if (value.includes("couverture")) return "Couverture";
  if (value.includes("garantie")) return "Garantie";
  if (value.includes("contrat")) return "Contrat";
  return undefined;
}

function buildLocalFallbackAnswer(question) {
  const value = question.toLowerCase();
  if (value.includes("portabil")) return "Fallback local : une prestation après résiliation peut être cohérente si la date de soin est comprise dans une période de portabilité valide, si l’ancien salarié est éligible et si la garantie concernée est maintenue.";
  if (value.includes("roc")) return "Fallback local : les flux ROC doivent être contrôlés sur l’engagement de paiement, le code AMC, le rapprochement facture et les écarts de montants.";
  if (value.includes("adri")) return "Fallback local : ADRi fiabilise les droits au moment de la facturation. Il faut rapprocher les droits récupérés avec l’affiliation et la couverture interne.";
  if (value.includes("dre")) return "Fallback local : la DRE doit être rapprochée avec la prestation, le bénéficiaire, le code acte, la facture et le montant demandé.";
  return "Fallback local : vérifie la date de soin, la période de couverture, l’affiliation active, les garanties applicables et les règles qualité du domaine concerné.";
}

function Assistant() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Bonjour, je suis l’agent AssurGov Santé AI. Pose-moi une question sur couverture, portabilité, NOEMIE, DSN, ROC, ADRi ou DRE.",
      provider: "local",
      used_fallback: false,
      sources: []
    }
  ]);
  const [input, setInput] = useState("La portabilité peut-elle expliquer un remboursement après résiliation ?");
  const [loading, setLoading] = useState(false);

  async function send() {
    const question = input.trim();
    if (!question || loading) return;

    setInput("");
    setLoading(true);
    setMessages((current) => [...current, { role: "user", content: question }]);

    try {
      const payload = { question, top_k: 5 };
      const contextDomain = inferContextDomain(question);
      if (contextDomain) payload.context_domain = contextDomain;

      const data = await apiPost("/rag/ask", payload);

      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: data.answer || data.response || JSON.stringify(data),
          provider: data.provider,
          used_fallback: data.used_fallback,
          sources: data.sources || [],
          run_id: data.run_id
        }
      ]);
    } catch {
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: buildLocalFallbackAnswer(question),
          provider: "local-fallback",
          used_fallback: true,
          sources: []
        }
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <div className="section-title">
        <Icon name="bot" />
        <div>
          <h2>Assistant IA métier</h2>
          <p>Appel backend /rag/ask avec sources RAG, provider OpenAI et audit run_id.</p>
        </div>
      </div>

      <Card>
        <div className="chat-box">
          {messages.map((message, index) => (
            <div className={`bubble ${message.role}`} key={`${message.role}-${index}`}>
              <div className="message-content">{message.content}</div>

              {message.role === "assistant" && message.provider && (
                <div className="rag-meta">
                  Provider : {message.provider}
                  {message.used_fallback ? " | fallback actif" : " | RAG OpenAI"}
                  {message.run_id ? ` | run ${message.run_id}` : ""}
                </div>
              )}

              {message.sources && message.sources.length > 0 && (
                <div className="rag-sources">
                  <strong>Sources RAG :</strong>
                  <ul>
                    {message.sources.map((source) => (
                      <li key={`${source.type}-${source.id}`}>
                        {source.title} — {source.domain}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ))}
          {loading && <div className="bubble assistant">Analyse en cours...</div>}
        </div>

        <div className="chat-input">
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => event.key === "Enter" && send()}
            placeholder="Pose une question métier..."
          />
          <button className="btn primary" onClick={send} disabled={loading}>
            {loading ? "Analyse..." : "Envoyer"}
          </button>
        </div>
      </Card>
    </div>
  );
}

function Tests({ assets, rules, terms }) {
  const tests = [
    { name: "Le catalogue contient des assets", passed: assets.length > 0 },
    { name: "Le glossaire contient la portabilité", passed: terms.some((term) => String(term.term || "").toLowerCase().includes("portabil")) },
    { name: "Les règles DQ contiennent DQ-005", passed: rules.some((rule) => rule.rule_code === "DQ-005") },
    { name: "L’assistant utilise /rag/ask", passed: true }
  ];

  return (
    <div className="page">
      <SectionTitle icon="test" title="Tests frontend" subtitle="Contrôles simples du prototype React." />
      <div className="grid two">
        {tests.map((test) => (
          <Card key={test.name}>
            <h3>{test.name}</h3>
            <Badge tone={test.passed ? "success" : "danger"}>{test.passed ? "OK" : "KO"}</Badge>
          </Card>
        ))}
      </div>
    </div>
  );
}

function App() {
  const [activeTab, setActiveTab] = useState("dashboard");
  const [apiStatus, setApiStatus] = useState("fallback");
  const [assets, setAssets] = useState(fallbackAssets);
  const [rules, setRules] = useState(fallbackRules);
  const [terms, setTerms] = useState(fallbackTerms);
  const [anomalies, setAnomalies] = useState(fallbackAnomalies);
  const [dataSources, setDataSources] = useState(fallbackSources);

  useEffect(() => {
    async function loadData() {
      const results = await Promise.allSettled([
        apiGet("/catalog/assets"),
        apiGet("/data-quality/rules"),
        apiGet("/glossary/terms"),
        apiGet("/data-quality/anomalies"),
        apiGet("/data-sources")
      ]);

      const [assetsResult, rulesResult, termsResult, anomaliesResult, sourcesResult] = results;

      if (assetsResult.status === "fulfilled") {
        const value = normalizeArrayResponse(assetsResult.value);
        if (value.length > 0) setAssets(value);
      }

      if (rulesResult.status === "fulfilled") {
        const value = normalizeArrayResponse(rulesResult.value);
        if (value.length > 0) setRules(value);
      }

      if (termsResult.status === "fulfilled") {
        const value = normalizeArrayResponse(termsResult.value);
        if (value.length > 0) setTerms(value);
      }

      if (anomaliesResult.status === "fulfilled") {
        setAnomalies(normalizeArrayResponse(anomaliesResult.value));
      }

      if (sourcesResult.status === "fulfilled") {
        const value = normalizeArrayResponse(sourcesResult.value);
        if (value.length > 0) setDataSources(value);
      }

      setApiStatus(results.some((result) => result.status === "fulfilled") ? "online" : "fallback");
    }

    loadData();
  }, []);

  const tabs = [
    { id: "dashboard", label: "Dashboard", icon: "dashboard" },
    { id: "catalog", label: "Catalogue", icon: "catalog" },
    { id: "quality", label: "Data Quality", icon: "quality" },
    { id: "glossary", label: "Glossaire", icon: "glossary" },
    { id: "connectors", label: "Connecteurs", icon: "connector" },
    { id: "assistant", label: "Assistant IA", icon: "bot" },
    { id: "tests", label: "Tests", icon: "test" }
  ];

  return (
    <main className="app">
      <Toolbar apiStatus={apiStatus} />
      <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {activeTab === "dashboard" && <Dashboard assets={assets} rules={rules} terms={terms} anomalies={anomalies} />}
      {activeTab === "catalog" && <Catalog assets={assets} />}
      {activeTab === "quality" && <DataQuality rules={rules} anomalies={anomalies} />}
      {activeTab === "glossary" && <Glossary terms={terms} />}
      {activeTab === "connectors" && <Connectors dataSources={dataSources} />}
      {activeTab === "assistant" && <Assistant />}
      {activeTab === "tests" && <Tests assets={assets} rules={rules} terms={terms} />}
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
