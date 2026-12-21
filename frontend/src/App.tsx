// AI生成
import { useEffect, useMemo, useRef, useState } from "react";
import { api, apiBase, describeApiError, hasSessionToken, setSessionToken } from "./api";
import { Infrastructure3D, buildGraphFromResources } from "./components/Infrastructure3D";
import ShapePreview from "./ShapePreview";
import {
  filenameFromDisposition,
  formatAttributeValue,
  packageFileName,
  parseAttributeValue,
  slugify,
} from "./lib";
import { messages, fieldLabels } from "./messages";
import { ComboBox } from "./components/ComboBox";
import type {
  Catalog,
  CatalogResource,
  CliValidationResponse,
  CloudResource,
  DependencyReport,
  DependencySuggestion,
  Finding,
  OptionsPayload,
  Project,
  ResourceConfig,
  Template,
} from "./types";
import "./styles.css";

function emptyProject(provider: string = "aws"): Project {
  return {
    provider: provider,
    name: "demo",
    region: "",
    resources: [],
    data_sources: [],
    acknowledged_worldwide: false,
    enable_outputs: true,
  };
}

function TokenGate({ onReady }: { onReady: () => void }) {
  const [token, setToken] = useState("");
  return (
    <div className="token-gate">
      <h1>{messages.title}</h1>
      <p className="muted">{messages.subtitle}</p>
      <label>
        <span>{messages.tokenLabel}</span>
        <input
          value={token}
          onChange={(event) => setToken(event.target.value)}
          placeholder={messages.tokenPrompt}
        />
      </label>
      <button
        disabled={!token.trim()}
        onClick={() => {
          setSessionToken(token);
          onReady();
        }}
      >
        {messages.connect}
      </button>
      <p className="muted">API: {apiBase()}</p>
    </div>
  );
}

function FindingsList({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) {
    return <p className="muted">{messages.noFindings}</p>;
  }
  return (
    <ul className="findings">
      {findings.map((finding, index) => (
        <li key={index} className={`finding ${finding.severity}`}>
          <span className="badge">{finding.severity}</span>
          <span>{finding.message}</span>
          {(finding.resource || finding.field) && (
            <span className="muted">
              ({[finding.resource, finding.field].filter(Boolean).join(".")})
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

function _refResourceType(field: string): string | null {
  if (!field.endsWith("_id") && !field.endsWith("_ids")) return null;
  if (field.includes("security_group")) return "security_group";
  if (field.includes("subnet")) return "subnet";
  if (field.includes("vpc")) return "vpc";
  if (field.includes("internet_gateway") || field.includes("igw")) return "internet_gateway";
  return null;
}

const BOOLEAN_FIELDS = new Set([
  "enable_dns_hostnames",
  "enable_dns_support",
  "map_public_ip_on_launch",
  "associate_public_ip_address",
  "publicly_accessible",
  "force_destroy",
  "versioning",
  "enable_versioning",
  "is_website",
  "block_public_access",
]);

function ResourceEditor({
  resource,
  meta,
  fieldOptions,
  allResources,
  region,
  cloudImages,
  cloudFlavors,
  cloudAzs,
  onChange,
  onRemove,
}: {
  resource: ResourceConfig;
  meta: CatalogResource;
  fieldOptions: Record<string, string[]>;
  allResources: ResourceConfig[];
  region: string;
  cloudImages: CloudResource[];
  cloudFlavors: CloudResource[];
  cloudAzs: CloudResource[];
  onChange: (field: string, raw: string) => void;
  onRemove: () => void;
}) {
  const isInstance = resource.type === "instance" || resource.type === "ecs";
  const fields = [...meta.required, ...meta.optional].filter(
    (field) => !meta.sensitive.includes(field) &&
      !(isInstance && (field === "key_name" || field === "key_pair" || field === "user_data")),
  ).sort((a, b) => {
    // Push ingress_rules and security_group_rules to the very bottom
    if (a === "ingress_rules" || a === "security_group_rules") return 1;
    if (b === "ingress_rules" || b === "security_group_rules") return -1;
    return 0;
  });
  const currentAuth = resource.attributes["user_data"] ? "password" : "key_pair";
  return (
    <div className="resource-card">
      <div className="resource-head">
        <div>
          <strong>{meta.label}</strong>
          <code>
            {meta.terraform_type} "{resource.name}"
          </code>
        </div>
        <button className="secondary" onClick={onRemove}>
          {messages.remove}
        </button>
      </div>
      {fields.length === 0 ? (
        <p className="muted">No configurable fields in this scope.</p>
      ) : (
        <div className="field-grid">
          {fields.map((field) => {
            const suggestions = fieldOptions[field] ?? [];
            const refType = _refResourceType(field);
            const refOptions = refType
              ? allResources.filter((r) => r.type === refType && r.name !== resource.name)
              : [];
            const isRefField = refType !== null && refOptions.length > 0;
            return (
              <label key={field}>
                <span>
                  {fieldLabels[field] ?? field}
                  {meta.required.includes(field) ? " *" : ""}
                </span>
                {isRefField ? (
                  <select
                    value={formatAttributeValue(resource.attributes[field])}
                    onChange={(event) => onChange(field, event.target.value)}
                  >
                    <option value="">-- select --</option>
                    {refOptions.map((r) => (
                      <option key={r.name} value={`@${r.name}.id`}>
                        {r.name}
                      </option>
                    ))}
                  </select>
                ) : BOOLEAN_FIELDS.has(field) ? (
                  <select
                    value={formatAttributeValue(resource.attributes[field])}
                    onChange={(event) => onChange(field, event.target.value)}
                  >
                    <option value="">-- select --</option>
                    <option value="true">true</option>
                    <option value="false">false</option>
                  </select>
                ) : field === "image_id" && cloudImages.length > 0 ? (
                  <select
                    value={formatAttributeValue(resource.attributes[field])}
                    onChange={(event) => onChange(field, event.target.value)}
                  >
                    <option value="">-- select image --</option>
                    {cloudImages.map((img) => (
                      <option key={img.id} value={img.id}>
                        {img.name || img.id} {img.os ? `(${img.os})` : ""}
                      </option>
                    ))}
                  </select>
                ) : field === "flavor_id" && cloudFlavors.length > 0 ? (
                  <select
                    value={formatAttributeValue(resource.attributes[field])}
                    onChange={(event) => onChange(field, event.target.value)}
                  >
                    <option value="">-- select flavor --</option>
                    {cloudFlavors.map((flv) => (
                      <option key={flv.id} value={flv.id}>
                        {flv.name || flv.id} {flv.vcpus ? `(${flv.vcpus} vCPU, ${flv.ram}MB)` : ""}
                      </option>
                    ))}
                  </select>
                ) : field.includes("availability_zone") && cloudAzs.length > 0 ? (
                  <select
                    value={formatAttributeValue(resource.attributes[field])}
                    onChange={(event) => onChange(field, event.target.value)}
                  >
                    <option value="">-- select AZ --</option>
                    {cloudAzs.map((az) => (
                      <option key={az.id} value={az.id}>
                        {az.name || az.id}
                      </option>
                    ))}
                  </select>
                ) : field.includes("availability_zone") ? (
                  <select
                    value={formatAttributeValue(resource.attributes[field])}
                    onChange={(event) => onChange(field, event.target.value)}
                  >
                    <option value="">-- select --</option>
                    {region && ["a", "b", "c", "d", "e", "f"].map((az) => (
                      <option key={az} value={`${region}${az}`}>
                        {region}{az}
                      </option>
                    ))}
                  </select>
                ) : field === "ingress_rules" ? (() => {
                  const rawRules = resource.attributes[field];
                  const rules: Array<Record<string, unknown>> = Array.isArray(rawRules)
                    ? rawRules as Array<Record<string, unknown>>
                    : typeof rawRules === "string" && rawRules.trim()
                      ? (() => { try { return JSON.parse(rawRules); } catch { return []; } })()
                      : [];
                  const updateRule = (i: number, key: string, val: string) => {
                    const updated = rules.map((r, idx) => idx === i ? { ...r, [key]: val } : r);
                    onChange(field, JSON.stringify(updated));
                  };
                  const removeRule = (i: number) => {
                    onChange(field, JSON.stringify(rules.filter((_, idx) => idx !== i)));
                  };
                  const addRule = () => {
                    onChange(field, JSON.stringify([...rules, { ip_protocol: "tcp", from_port: 80, to_port: 80, cidr_ipv4: "0.0.0.0/0" }]));
                  };
                  return (
                    <div className="ingress-editor">
                      {rules.map((rule, i) => (
                        <div key={i} className="ingress-row">
                          <select value={String(rule.ip_protocol ?? "tcp")} onChange={(e) => updateRule(i, "ip_protocol", e.target.value)}>
                            <option value="tcp">tcp</option>
                            <option value="udp">udp</option>
                            <option value="icmp">icmp</option>
                          </select>
                          <input type="number" value={String(rule.from_port ?? "")} placeholder="from" onChange={(e) => updateRule(i, "from_port", e.target.value)} />
                          <input type="number" value={String(rule.to_port ?? "")} placeholder="to" onChange={(e) => updateRule(i, "to_port", e.target.value)} />
                          <input value={String(rule.cidr_ipv4 ?? "")} placeholder="0.0.0.0/0" onChange={(e) => updateRule(i, "cidr_ipv4", e.target.value)} />
                          <button className="secondary" onClick={() => removeRule(i)}>x</button>
                        </div>
                      ))}
                      <button className="secondary" onClick={addRule}>+ Add rule</button>
                    </div>
                  );
                })() : field === "security_group_rules" ? (() => {
                  const rawRules = resource.attributes[field];
                  const rules: Array<Record<string, unknown>> = Array.isArray(rawRules)
                    ? rawRules as Array<Record<string, unknown>>
                    : typeof rawRules === "string" && rawRules.trim()
                      ? (() => { try { return JSON.parse(rawRules); } catch { return []; } })()
                      : [];
                  const updateRule = (i: number, key: string, val: string) => {
                    const updated = rules.map((r, idx) => idx === i ? { ...r, [key]: val } : r);
                    onChange(field, JSON.stringify(updated));
                  };
                  const removeRule = (i: number) => {
                    onChange(field, JSON.stringify(rules.filter((_, idx) => idx !== i)));
                  };
                  const addRule = () => {
                    onChange(field, JSON.stringify([...rules, { direction: "ingress", protocol: "tcp", port_range_min: 80, port_range_max: 80, remote_ip_prefix: "0.0.0.0/0" }]));
                  };
                  return (
                    <div className="ingress-editor">
                      {rules.map((rule, i) => (
                        <div key={i} className="ingress-row">
                          <select value={String(rule.direction ?? "ingress")} onChange={(e) => updateRule(i, "direction", e.target.value)}>
                            <option value="ingress">ingress</option>
                            <option value="egress">egress</option>
                          </select>
                          <select value={String(rule.protocol ?? "tcp")} onChange={(e) => updateRule(i, "protocol", e.target.value)}>
                            <option value="tcp">tcp</option>
                            <option value="udp">udp</option>
                            <option value="icmp">icmp</option>
                          </select>
                          <input type="number" value={String(rule.port_range_min ?? "")} placeholder="from port" onChange={(e) => updateRule(i, "port_range_min", e.target.value)} />
                          <input type="number" value={String(rule.port_range_max ?? "")} placeholder="to port" onChange={(e) => updateRule(i, "port_range_max", e.target.value)} />
                          <input value={String(rule.remote_ip_prefix ?? "")} placeholder="0.0.0.0/0" onChange={(e) => updateRule(i, "remote_ip_prefix", e.target.value)} />
                          <button className="secondary" onClick={() => removeRule(i)}>x</button>
                        </div>
                      ))}
                      <button className="secondary" onClick={addRule}>+ Add rule</button>
                    </div>
                  );
                })() : suggestions.length > 0 ? (
                  <ComboBox
                    value={formatAttributeValue(resource.attributes[field])}
                    options={suggestions}
                    placeholder={field.endsWith("_id") ? "Select or type @resource.id" : ""}
                    label={field}
                    onChange={(value) => onChange(field, value)}
                  />
                ) : (
                  <input
                    value={formatAttributeValue(resource.attributes[field])}
                    placeholder={field.endsWith("_id") ? "Select or type @resource.id" : ""}
                    onChange={(event) => onChange(field, event.target.value)}
                  />
                )}
                {refType && refOptions.length === 0 && (
                  <span className="muted">No {refType} created yet. Add one first.</span>
                )}
              </label>
            );
          })}
        </div>
      )}
      {isInstance && (
        <div className="field-grid" style={{ marginTop: 12 }}>
          <label>
            <span>Auth method</span>
            <select
              value={currentAuth}
              onChange={(event) => {
                if (event.target.value === "key_pair") {
                  onChange("user_data", "");
                } else {
                  onChange("key_name", "");
                  onChange("user_data", "#!/bin/bash\n# password auth\n");
                }
              }}
            >
              <option value="key_pair">Key pair</option>
              <option value="password">Password</option>
            </select>
          </label>
          {currentAuth === "key_pair" && (
            <label>
              <span>Key pair name</span>
              <input
                value={formatAttributeValue(resource.attributes["key_name"])}
                onChange={(event) => onChange("key_name", event.target.value)}
                placeholder="my-key-pair"
              />
            </label>
          )}
          {currentAuth === "password" && (() => {
            const ud = String(resource.attributes["user_data"] ?? "");
            const m = ud.match(/echo "([^:]+):([^"]*)"/);
            const m2 = ud.match(/# password auth for (\S+)/);
            const curUser = m ? m[1] : m2 ? m2[1] : "ec2-user";
            const curPwd = m ? m[2] : "";
            return (
              <>
                <label>
                  <span>OS username</span>
                  <input
                    value={curUser}
                    placeholder="ec2-user"
                    onChange={(event) => {
                      const u = event.target.value || "ec2-user";
                      if (curPwd) {
                        onChange("user_data", `#!/bin/bash\necho "${u}:${curPwd}" | chpasswd\n`);
                      } else {
                        onChange("user_data", `#!/bin/bash\n# password auth for ${u}\n`);
                      }
                    }}
                  />
                </label>
                <label>
                  <span>Password (sets user_data)</span>
                  <input
                    type="password"
                    value={curPwd}
                    placeholder="Set EC2 password"
                    onChange={(event) => {
                      const pwd = event.target.value;
                      if (pwd) {
                        onChange("user_data", `#!/bin/bash\necho "${curUser}:${pwd}" | chpasswd\n`);
                      } else {
                        onChange("user_data", `#!/bin/bash\n# password auth for ${curUser}\n`);
                      }
                    }}
                  />
                </label>
              </>
            );
          })()}
        </div>
      )}
      {meta.sensitive.length > 0 && (
        <p className="muted">
          {messages.sensitiveNote}: {meta.sensitive.join(", ")}
        </p>
      )}
    </div>
  );
}

function resourceTypeIcon(type: string) {
  const t = type.toLowerCase();
  if (t.includes("instance") || t.includes("compute") || t.includes("server"))
    return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="4" width="18" height="6" rx="1"/><rect x="3" y="14" width="18" height="6" rx="1"/><circle cx="7" cy="7" r="1" fill="currentColor"/><circle cx="7" cy="17" r="1" fill="currentColor"/></svg>;
  if (t.includes("vpc") || t.includes("network") || t.includes("subnet") || t.includes("gateway"))
    return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15 15 0 0 1 0 20"/><path d="M12 2a15 15 0 0 0 0 20"/></svg>;
  if (t.includes("s3") || t.includes("bucket") || t.includes("storage") || t.includes("disk") || t.includes("volume"))
    return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M3 7l9-4 9 4-9 4-9-4z"/><path d="M3 7v10l9 4 9-4V7"/></svg>;
  if (t.includes("iam") || t.includes("role") || t.includes("policy") || t.includes("key"))
    return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 4l4 4-2 2"/></svg>;
  if (t.includes("db") || t.includes("rds") || t.includes("database") || t.includes("sql"))
    return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.7 4 3 9 3s9-1.3 9-3V5"/><path d="M3 12c0 1.7 4 3 9 3s9-1.3 9-3"/></svg>;
  if (t.includes("container") || t.includes("docker"))
    return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="2" y="8" width="20" height="12" rx="2"/><path d="M6 8V4h12v4"/></svg>;
  if (t.includes("security") || t.includes("firewall") || t.includes("group"))
    return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 2l8 4v6c0 5-3.5 9-8 10-4.5-1-8-5-8-10V6l8-4z"/></svg>;
  return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="9" y1="9" x2="15" y2="15"/><line x1="15" y1="9" x2="9" y2="15"/></svg>;
}

function Workbench() {
  const [step, setStep] = useState(0);
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [project, setProject] = useState<Project>(emptyProject);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [files, setFiles] = useState<Record<string, string>>({});
  const [selectedFile, setSelectedFile] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [busyAction, setBusyAction] = useState("");
  const [options, setOptions] = useState<OptionsPayload | null>(null);
  const [dependencies, setDependencies] = useState<DependencyReport | null>(null);
  const [lockFile, setLockFile] = useState<string | null>(null); // D13: 来自真实 init 的 lock file
  const [zipFileName, setZipFileName] = useState(""); // 自定义 ZIP 文件名

  const [templateChoice, setTemplateChoice] = useState("");
  const [image, setImage] = useState("");
  const [ami, setAmi] = useState("");
  const [amiOwner, setAmiOwner] = useState("");
  const [amiNameFilter, setAmiNameFilter] = useState("");
  const [instanceType, setInstanceType] = useState("");
  const [ingressCidr, setIngressCidr] = useState("");
  const [ports, setPorts] = useState("");
  const [authType, setAuthType] = useState("key_pair");
  const [keyName, setKeyName] = useState("");
  const [password, setPassword] = useState("");
  const [osUsername, setOsUsername] = useState("ec2-user");
  const [namePrefix, setNamePrefix] = useState("");

  const [newType, setNewType] = useState("vpc");
  const [newName, setNewName] = useState("");
  const [activeTab, setActiveTab] = useState("network");

  // Cloud credential panel state
  const [showCredPanel, setShowCredPanel] = useState(false);
  const [credAk, setCredAk] = useState("");
  const [credSk, setCredSk] = useState("");
  const [credToken, setCredToken] = useState("");
  const [cloudImages, setCloudImages] = useState<CloudResource[]>([]);
  const [cloudFlavors, setCloudFlavors] = useState<CloudResource[]>([]);
  const [cloudAzs, setCloudAzs] = useState<CloudResource[]>([]);

  // Upload template state (D54)
  const [uploadName, setUploadName] = useState("");
  const [uploadDescription, setUploadDescription] = useState("");
  const [uploadBusy, setUploadBusy] = useState(false);

  // Sidebar state (D57)
  const [sidebarTab, setSidebarTab] = useState<"generate" | "upload" | "manage">("manage");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [uploadedTemplates, setUploadedTemplates] = useState<Record<string, unknown>[]>([]);
  const [cloudLoading, setCloudLoading] = useState(false);
  const [cloudError, setCloudError] = useState("");
  const [manageProjects, setManageProjects] = useState<Record<string, unknown>[]>([]);
  const [manageTab, setManageTab] = useState<"projects" | "deploy" | "resources" | "metrics" | "visualize" | "shapes">("projects");
  const [manageSelected, setManageSelected] = useState<string | null>(null);
  const [manageMetrics, setManageMetrics] = useState<Record<string, unknown> | null>(null);
  const [manageResources, setManageResources] = useState<Record<string, unknown>[]>([]);
  const [manageHistory, setManageHistory] = useState<Record<string, unknown>[]>([]);
  const [deployOutput, setDeployOutput] = useState<{ type: string; data: string }[]>([]);
  const deployTerminalRef = useRef<HTMLDivElement>(null);
  const deployEventSourceRef = useRef<EventSource | null>(null);
  const [deployRunning, setDeployRunning] = useState(false);
  const [deployCurrentAction, setDeployCurrentAction] = useState<string>("");
  const [driftResult, setDriftResult] = useState<{ drifted: boolean; output: string } | null>(null);
  const [deployOutputs, setDeployOutputs] = useState<{ name: string; value: string; type: string; sensitive: boolean }[]>([]);
  const [planReview, setPlanReview] = useState<{ create: number; change: number; destroy: number; output: string } | null>(null);
  const [infra3dFullscreen, setInfra3dFullscreen] = useState(false);
  const [driftLoading, setDriftLoading] = useState(false);

  async function loadManageProjects() {
    try {
      const result = await api.manageProjects();
      setManageProjects(result.projects);
      const m = await api.manageMetrics();
      setManageMetrics(m);
    } catch (caught) {
      setError(describeApiError(caught));
    }
  }

  async function loadManageResources(name: string) {
    try {
      const r = await api.manageResources(name);
      setManageResources(r.resources);
    } catch (caught) { setError(describeApiError(caught)); }
  }

  async function loadDeployHistory(name: string) {
    try {
      const h = await api.manageHistory(name);
      setManageHistory(h.history);
    } catch { /* skip */ }
  }

  async function loadManageMetrics() {
    try {
      const m = await api.manageMetrics();
      setManageMetrics(m);
    } catch (caught) { setError(describeApiError(caught)); }
  }

  async function runDeploy(action: "plan" | "apply" | "destroy") {
    if (!manageSelected) return;
    setDeployRunning(true);
    setDeployCurrentAction(action);
    setDeployOutput([]);
    setDeployOutputs([]);
    try {
      const url = api.manageDeployUrl(manageSelected, action);
      const eventSource = new EventSource(url);
      deployEventSourceRef.current = eventSource;
      eventSource.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data.type === "done") {
            setDeployRunning(false);
            setDeployCurrentAction("");
            eventSource.close();
            deployEventSourceRef.current = null;
            void loadManageProjects();
            void loadDeployHistory(manageSelected);
            // D61: After apply, fetch output variables
            if (action === "apply") {
              api.manageOutputs(manageSelected).then((out) => setDeployOutputs(out.outputs)).catch(() => { /* skip */ });
            }
          }
          setDeployOutput((prev) => [...prev, { type: data.type, data: data.data || "" }]);
        } catch { /* skip */ }
      };
      eventSource.onerror = () => {
        setDeployRunning(false);
        setDeployCurrentAction("");
        eventSource.close();
        deployEventSourceRef.current = null;
      };
    } catch (caught) {
      setDeployRunning(false);
      setError(describeApiError(caught));
    }
  }

  // D62: Apply with plan review — run plan first, show summary, confirm before apply
  async function applyWithReview() {
    if (!manageSelected) return;
    setDeployRunning(true);
    setDeployCurrentAction("plan");
    setDeployOutput([]);
    setDeployOutputs([]);
    const collectedOutput: string[] = [];
    try {
      const url = api.manageDeployUrl(manageSelected, "plan");
      const eventSource = new EventSource(url);
      deployEventSourceRef.current = eventSource;
      eventSource.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data.type === "done") {
            setDeployRunning(false);
            setDeployCurrentAction("");
            eventSource.close();
            deployEventSourceRef.current = null;
            // Parse plan output for change summary
            const fullOutput = collectedOutput.join("\n");
            const match = fullOutput.match(/Plan:\s+(\d+)\s+to add,\s+(\d+)\s+to change,\s+(\d+)\s+to destroy/);
            if (match) {
              setPlanReview({ create: parseInt(match[1]), change: parseInt(match[2]), destroy: parseInt(match[3]), output: fullOutput });
            } else {
              // Fallback: count keywords
              const create = (fullOutput.match(/will be created/g) || []).length;
              const destroy = (fullOutput.match(/will be destroyed/g) || []).length;
              const change = (fullOutput.match(/will be modified|will be replaced/g) || []).length;
              setPlanReview({ create, change, destroy, output: fullOutput });
            }
          } else {
            collectedOutput.push(data.data || "");
          }
          setDeployOutput((prev) => [...prev, { type: data.type, data: data.data || "" }]);
        } catch { /* skip */ }
      };
      eventSource.onerror = () => {
        setDeployRunning(false);
        setDeployCurrentAction("");
        eventSource.close();
        deployEventSourceRef.current = null;
      };
    } catch (caught) {
      setDeployRunning(false);
      setError(describeApiError(caught));
    }
  }

  async function runDrift() {
    if (!manageSelected) return;
    setDriftLoading(true);
    setDriftResult(null);
    try {
      const result = await api.manageDrift(manageSelected);
      setDriftResult({ drifted: result.drifted, output: result.output });
    } catch (caught) { setError(describeApiError(caught)); }
    finally { setDriftLoading(false); }
  }

  async function loadCloudResources() {
    if (!credAk.trim() || !credSk.trim() || !project.region) return;
    setCloudLoading(true);
    setCloudError("");
    try {
      const [imgs, flvs, azs] = await Promise.all([
        api.cloudImages(project.provider, project.region, credAk.trim(), credSk.trim(), credToken.trim() || undefined),
        api.cloudFlavors(project.provider, project.region, credAk.trim(), credSk.trim(), credToken.trim() || undefined),
        api.cloudAzs(project.provider, project.region, credAk.trim(), credSk.trim(), credToken.trim() || undefined),
      ]);
      setCloudImages(imgs.items);
      setCloudFlavors(flvs.items);
      setCloudAzs(azs.items);
      setNotice(`Loaded ${imgs.items.length} images, ${flvs.items.length} flavors, ${azs.items.length} AZs.`);
    } catch (caught) {
      setCloudError(describeApiError(caught));
    } finally {
      setCloudLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [catalogData, templateData, optionsData] = await Promise.all([
          api.catalog(project.provider),
          api.templates(),
          api.options(project.provider),
        ]);
        if (!active) return;
        setCatalog(catalogData);
        setTemplates(templateData);
        setOptions(optionsData);
      } catch (caught) {
        if (active) setError(describeApiError(caught));
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [project.provider]);

  // Auto-dismiss notice after 4 seconds
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  // Load manage projects on mount (Manage is default page)
  useEffect(() => {
    void loadManageProjects();
  }, []);

  // Auto-scroll deploy terminal to bottom on new output
  useEffect(() => {
    if (deployTerminalRef.current) {
      deployTerminalRef.current.scrollTop = deployTerminalRef.current.scrollHeight;
    }
  }, [deployOutput]);

  // D60h: Metrics auto-refresh every 30 seconds when Metrics tab is active
  useEffect(() => {
    if (manageTab !== "metrics") return;
    void loadManageMetrics();
    const interval = setInterval(() => void loadManageMetrics(), 30000);
    return () => clearInterval(interval);
  }, [manageTab]);

  const typesById = useMemo(() => {
    const map = new Map<string, CatalogResource>();
    catalog?.resources.forEach((resource) => map.set(resource.id, resource));
    return map;
  }, [catalog]);

  const enabledTypes = useMemo(
    () => catalog?.resources.filter((resource) => resource.status === "enabled") ?? [],
    [catalog],
  );

  function resetDerived() {
    setFindings([]);
    setFiles({});
    setSelectedFile("");
  }

  function patchProject(update: Partial<Project>) {
    setProject((current) => ({ ...current, ...update }));
    resetDerived();
  }

  function setAttribute(index: number, field: string, raw: string) {
    setProject((current) => ({
      ...current,
      resources: current.resources.map((resource, position) => {
        if (position !== index) return resource;
        const attributes = { ...resource.attributes };
        if (raw.trim() === "") delete attributes[field];
        else attributes[field] = parseAttributeValue(raw);
        return { ...resource, attributes };
      }),
    }));
    resetDerived();
  }

  function removeResource(index: number) {
    setProject((current) => ({
      ...current,
      resources: current.resources.filter((_, position) => position !== index),
    }));
    resetDerived();
  }

  function addResource() {
    const meta = typesById.get(newType);
    if (!meta) return;
    const label = (newName.trim() || `${slugify(meta.id)}_1`).trim();
    setProject((current) => ({
      ...current,
      resources: [...current.resources, { type: meta.id, name: label, attributes: {} }],
    }));
    setNewName("");
    resetDerived();
  }

  async function applyTemplate() {
    if (!templateChoice) return;
    // If project already has resources, ask user to confirm overwrite
    let projectToSend = project;
    if (project.resources.length > 0) {
      const ok = window.confirm(
        "项目已有资源，再次 Apply 将覆盖现有配置。是否继续？"
      );
      if (!ok) return;
      // Clear existing resources before re-applying
      projectToSend = { ...project, resources: [], data_sources: [] };
      setProject(projectToSend);
    }
    const lastSep = templateChoice.lastIndexOf("::");
    const templateId = templateChoice.substring(0, lastSep);
    const variant = templateChoice.substring(lastSep + 2);
    const templateOptions: Record<string, unknown> = {
      instance_type: instanceType || "t3.micro",
      image: image || "amazon-linux-2023",
      acknowledge_worldwide: project.acknowledged_worldwide,
      name_prefix: namePrefix.trim(),
    };
    // private variant must not use 0.0.0.0/0; only set ingress_cidr if user provided one
    if (ingressCidr.trim()) {
      templateOptions.ingress_cidr = ingressCidr.trim();
    } else if (variant !== "private") {
      templateOptions.ingress_cidr = "0.0.0.0/0";
      templateOptions.acknowledge_worldwide = true;
    }
    const parsedPorts = (ports || "80,443")
      .split(",")
      .map((port) => Number(port.trim()))
      .filter((port) => Number.isFinite(port) && port > 0);
    if (parsedPorts.length > 0) templateOptions.ports = parsedPorts;
    templateOptions.auth_type = authType || "key_pair";
    if (authType === "key_pair" && keyName.trim()) {
      templateOptions.key_name = keyName.trim();
    }
    if (authType === "password" && password.trim()) {
      templateOptions.password = password.trim();
      templateOptions.username = osUsername.trim() || "ec2-user";
    }

    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.applyTemplate(projectToSend, templateId, variant, templateOptions);
      setProject(result.project);
      setFindings(result.findings);
      setFiles({});
      setSelectedFile("");
      setNotice(
        result.added.length + result.added_data_sources.length > 0
          ? `Template applied! Added: ${[...result.added, ...result.added_data_sources].join(", ")}`
          : "Template already applied (no changes).",
      );
      if (result.added.length + result.added_data_sources.length > 0) {
        setStep(1);
      };
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  async function runValidate() {
    setBusy(true);
    setBusyAction("validate");
    setError("");
    try {
      const result = await api.validate(project);
      setFindings(result.findings);
      setNotice(result.ok ? "Validation passed." : "Validation found blocking errors.");
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setBusy(false);
      setBusyAction("");
    }
  }

  async function runGenerate() {
    setBusy(true);
    setBusyAction("generate");
    setError("");
    try {
      const result = await api.generate(project);
      setFiles(result.files);
      setFindings(result.findings);
      setSelectedFile(Object.keys(result.files)[0] ?? "");
      setNotice(`Generated ${Object.keys(result.files).length} file(s).`);
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setBusy(false);
      setBusyAction("");
    }
  }

  async function runDependencies() {
    setBusy(true);
    setError("");
    try {
      const result = await api.dependencies(project);
      setDependencies(result);
      setNotice("Dependency analysis complete.");
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setBusy(false);
    }
  }

  async function runCliValidate() {
    setBusy(true);
    setBusyAction("cli-validate");
    setError("");
    setNotice("Running terraform init + validate... this may take a moment.");
    try {
      const result: CliValidationResponse = await api.validateCli(project);
      setFindings(result.findings);
      // D13: 存储 init 生成的 lock file，下载时打入 ZIP
      setLockFile(result.lock_file);
      if (result.lock_file) {
        setNotice(`CLI validation ${result.status}. Lock file captured (${result.lock_file.length} bytes).`);
      } else if (result.status === "blocked") {
        const detail = result.checks?.map((c) => c.message).filter(Boolean).join(" ") || "";
        setNotice(`CLI validation blocked. ${detail}`);
      } else {
        setNotice(`CLI validation ${result.status}. No lock file produced.`);
      }
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setBusy(false);
      setBusyAction("");
    }
  }

  function addSuggestion(suggestion: DependencySuggestion) {
    const label = suggestion.suggested_label;
    const attributes = suggestion.default_attributes;
    if (!label || !attributes) return;
    const reference = { $ref: `${label}.${suggestion.reference_attribute}` };
    setProject((current) => {
      const resources = current.resources.map((resource) =>
        resource.name === suggestion.resource
          ? {
              ...resource,
              attributes: {
                ...resource.attributes,
                [suggestion.field]: suggestion.multiple ? [reference] : reference,
              },
            }
          : resource,
      );
      return {
        ...current,
        resources: [
          ...resources,
          { type: suggestion.suggested_type, name: label, attributes: { ...attributes } },
        ],
      };
    });
    setDependencies(null);
    resetDerived();
  }

  async function saveToManage() {
    setError("");
    try {
      let fileList = Object.entries(files).map(([path, content]) => ({ path, content }));
      if (fileList.length === 0 && project.resources.length > 0) {
        const result = await api.generate(project);
        fileList = Object.entries(result.files).map(([path, content]) => ({ path, content }));
      }
      await api.manageSaveProject(project.name, project as unknown as Record<string, unknown>, fileList);
      setNotice(`Project "${project.name}" saved to Manage.`);
    } catch (caught) { setError(describeApiError(caught)); }
  }

  async function runDownload() {
    setBusy(true);
    setBusyAction("download");
    setError("");
    try {
      const response = await api.package(project, lockFile ?? undefined);
      const blob = await response.blob();
      const defaultName = filenameFromDisposition(
        response.headers.get("content-disposition"),
        packageFileName(project.name),
      );
      // 用户自定义文件名：有填就用，自动补 .zip 后缀
      const custom = zipFileName.trim();
      const filename = custom
        ? (custom.endsWith(".zip") ? custom : `${custom}.zip`)
        : defaultName;
      // 修复：anchor 需挂载到 DOM 才能在部分浏览器触发下载
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      // 修复：延迟回收 blob URL，避免浏览器还没开始下载就被撤销
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setNotice(`Downloaded ${filename}.`);
    } catch (caught) {
      setError(describeApiError(caught));
    } finally {
      setBusy(false);
      setBusyAction("");
    }
  }

  async function loadUploaded() {
    try {
      const result = await api.uploadedTemplates();
      setUploadedTemplates(result.templates);
    } catch {
      // ignore
    }
  }

  async function deleteTemplate(templateId: string) {
    // templateId is like "uploaded::uploaded-xxx", extract dir name
    const rawId = templateId.replace("uploaded::", "");
    const dirName = rawId.replace("uploaded-", "");
    if (!window.confirm("Delete this custom template?")) return;
    try {
      await api.deleteUploadedTemplate(dirName);
      // Refresh template list
      const templateData = await api.templates();
      setTemplates(templateData);
      setNotice("Template deleted.");
    } catch (caught) {
      setError(describeApiError(caught));
    }
  }

  return (
    <div className="app-layout">
      <aside className={sidebarCollapsed ? "sidebar collapsed" : "sidebar"}>
        <div className="sidebar-brand">
          <div className="sidebar-logo">TF</div>
          {!sidebarCollapsed && <span className="sidebar-brand-text">Terraform Gen</span>}
          <button className="sidebar-toggle" onClick={() => setSidebarCollapsed(!sidebarCollapsed)} title={sidebarCollapsed ? "Expand" : "Collapse"}>
            <svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg" className={"sidebar-chevron" + (sidebarCollapsed ? " rotated" : "")}>
              <path d="M10 4L6 8L10 12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
          </button>
        </div>
        <div className="sidebar-items">
          <div className={"sidebar-item" + (sidebarTab === "manage" ? " active" : "")} onClick={() => { setSidebarTab("manage"); void loadManageProjects(); }} title="Manage">
            <svg className="sidebar-icon" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="3" y="4" width="14" height="13" rx="2" stroke="currentColor" strokeWidth="2"/>
              <path d="M7 2v4M13 2v4M3 9h14" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
            </svg>
            {!sidebarCollapsed && <span className="sidebar-label">Manage</span>}
          </div>
          <div className={"sidebar-item" + (sidebarTab === "generate" ? " active" : "")} onClick={() => setSidebarTab("generate")} title="Generate">
            <svg className="sidebar-icon" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M11 2L4 11h5l-1 7 7-9h-5l1-7z" fill="currentColor" stroke="none"/>
            </svg>
            {!sidebarCollapsed && <span className="sidebar-label">Generate</span>}
          </div>
          <div className={"sidebar-item" + (sidebarTab === "upload" ? " active" : "")} onClick={() => { setSidebarTab("upload"); void loadUploaded(); }} title="Upload Template">
            <svg className="sidebar-icon" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M10 3v10M10 3L6 7M10 3l4 4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              <path d="M3 15v2h14v-2" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
            {!sidebarCollapsed && <span className="sidebar-label">Upload Template</span>}
          </div>
        </div>
      </aside>
      <div className="app-content">
        {sidebarTab === "generate" && (
          <>
    <div className="app">
      <header>
        <div>
          <h1>{messages.title}</h1>
          <p className="muted">{messages.subtitle}</p>
        </div>
        <nav className="progress-bar">
          {messages.steps.map((title, index) => (
            <div
              key={title}
              className={
                "progress-step" +
                (index === step ? " current" : "") +
                (index < step ? " done" : "")
              }
            >
              <div className="progress-circle">{index < step ? "\u2713" : index + 1}</div>
              <span className="progress-label">{title}</span>
            </div>
          ))}
        </nav>
      </header>

      <div className="cred-panel-toggle">
        <button className="secondary" onClick={() => setShowCredPanel(!showCredPanel)}>
          {showCredPanel ? "Hide" : "Show"} Cloud Credentials
        </button>
        {cloudImages.length > 0 && <span className="muted"> ({cloudImages.length} images, {cloudFlavors.length} flavors, {cloudAzs.length} AZs loaded)</span>}
      </div>
      {showCredPanel && (
        <div className="cred-panel">
          <p className="muted">Enter credentials to load real-time resource lists. Credentials are used in-memory only, never stored.</p>

          <div className="field-grid">
            <label>
              <span>{project.provider === "huaweicloud" ? "Access Key (AK)" : "Access Key ID"}</span>
              <input value={credAk} onChange={(e) => setCredAk(e.target.value)} placeholder="AK..." />
            </label>
            <label>
              <span>{project.provider === "huaweicloud" ? "Secret Key (SK)" : "Secret Access Key"}</span>
              <input type="password" value={credSk} onChange={(e) => setCredSk(e.target.value)} placeholder="SK..." />
            </label>
            {project.provider === "huaweicloud" && (
              <label>
                <span>Security Token (optional)</span>
                <input type="password" value={credToken} onChange={(e) => setCredToken(e.target.value)} placeholder="STS token..." />
              </label>
            )}
            <label>
              <span>Region</span>
              <input value={project.region} onChange={(e) => patchProject({ region: e.target.value })} placeholder="ap-southeast-3" />
            </label>
          </div>
          <button className="primary" disabled={cloudLoading || !credAk.trim() || !credSk.trim() || !project.region} onClick={() => void loadCloudResources()}>
            {cloudLoading ? "Loading..." : "Load Resources"}
          </button>
        </div>
      )}

      <main>
        {step === 0 && (
          <section>
            <h2>{messages.setupHeading}</h2>
            <div className="field-grid">
              <label>
                <span>Provider</span>
                <select
                  value={project.provider}
                  onChange={(event) => {
                    const newProvider = event.target.value;
                    setProject({ ...emptyProject(newProvider), name: project.name });
                  }}
                >
                  <option value="aws">AWS</option>
                  <option value="huaweicloud">Huawei Cloud</option>
                  <option value="docker">Docker</option>
                </select>
              </label>
              <label>
                <span>{messages.projectName}</span>
                <input
                  value={project.name}
                  onChange={(event) => patchProject({ name: event.target.value })}
                />
              </label>
              <label>
                <span>Name prefix (optional)</span>
                <input
                  value={namePrefix}
                  onChange={(event) => setNamePrefix(event.target.value)}
                  placeholder="e.g. prod-"
                />
              </label>
              {namePrefix.trim() && project.resources.length > 0 && (() => {
                const slug = project.name.trim().toLowerCase().replace(/[^a-z0-9_]+/g, "_").replace(/^_+|_+$/g, "") || "web";
                const oldPfx = `${slug}_`;
                return (
                <div className="prefix-preview">
                  <p className="muted">Preview:</p>
                  {project.resources.map((r) => (
                    <p key={r.name} className="muted">
                      {r.type}: <strong>{namePrefix.trim()}{r.name.startsWith(oldPfx) ? r.name.slice(oldPfx.length) : r.name}</strong>
                    </p>
                  ))}
                </div>
                );
              })()}
              <label>
                <span>{messages.region}</span>
                <ComboBox
                  value={project.region}
                  onChange={(value) => patchProject({ region: value })}
                  options={options?.regions ?? []}
                  optionLabels={options?.region_labels}
                  placeholder={project.provider === "huaweicloud" ? "cn-north-1" : "us-east-1"}
                  label={messages.region}
                />
              </label>
            </div>

            <h3>{messages.template}</h3>
            <div className="template-cards">
              <div
                className={"template-card" + (templateChoice === "" ? " selected" : "")}
                onClick={() => {
                  setTemplateChoice("");
                  setInstanceType("");
                  setImage("");
                  setPorts("");
                  setIngressCidr("");
                  patchProject({ region: "" });
                }}
              >
                <strong>{messages.templateNone}</strong>
                <span className="muted">Start from scratch with no resources.</span>
              </div>
              {templates.filter((template) => template.provider === project.provider && !template.uploaded).map((template) =>
                template.variants.map((variant) => {
                  const value = `${template.id}::${variant}`;
                  return (
                    <div
                      key={value}
                      className={"template-card" + (templateChoice === value ? " selected" : "")}
                      onClick={() => setTemplateChoice(value)}
                    >
                      <strong>{template.name}</strong>
                      {template.variants.length > 1 && (
                        <span className="template-variant">{variant}</span>
                      )}
                      <span className="muted">{template.description}</span>
                    </div>
                  );
                }),
              )}
            </div>

            {templates.filter((t) => t.provider === project.provider && t.uploaded).length > 0 && (
              <>
                <h3 className="custom-templates-header">Custom Templates</h3>
                <div className="template-cards custom-template-cards">
                  {templates.filter((t) => t.provider === project.provider && t.uploaded).map((template) => {
                    const value = `${template.id}::default`;
                    return (
                      <div
                        key={value}
                        className={"template-card custom-template-card" + (templateChoice === value ? " selected" : "")}
                        onClick={() => setTemplateChoice(value)}
                      >
                        <button className="template-delete-btn" title="Delete template" onClick={(e) => { e.stopPropagation(); void deleteTemplate(template.id); }}>
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>
                        </button>
                        <span className="custom-badge">Custom</span>
                        <strong>{template.name}</strong>
                        <span className="muted">{template.description}</span>
                        {template.resource_count && (
                          <span className="resource-count">{template.resource_count} resources</span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </>
            )}

            <div className="field-grid" style={{ display: "none" }}>
              <label>
                <span>{messages.instanceType}</span>
                <ComboBox
                  value={instanceType}
                  onChange={setInstanceType}
                  options={options?.instance_types ?? []}
                  placeholder="t3.micro"
                  label={messages.instanceType}
                />
              </label>
              <label>
                <span>{messages.amiImage}</span>
                <select value={image} onChange={(event) => setImage(event.target.value)}>
                  {(options?.ami_images ?? []).map((preset) => (
                    <option key={preset.id} value={preset.id}>
                      {preset.label}
                    </option>
                  ))}
                  {options?.allow_custom_image && (
                    <option value="custom">{messages.amiCustom}</option>
                  )}
                </select>
              </label>
              {image === "custom" && (
                <>
                  <label>
                    <span>{messages.amiOwner}</span>
                    <input
                      value={amiOwner}
                      onChange={(event) => setAmiOwner(event.target.value)}
                      placeholder="amazon"
                    />
                  </label>
                  <label>
                    <span>{messages.amiNameFilter}</span>
                    <input
                      value={amiNameFilter}
                      onChange={(event) => setAmiNameFilter(event.target.value)}
                      placeholder="my-ami-*"
                    />
                  </label>
                </>
              )}
              <label>
                <span>{messages.amiOverride}</span>
                <input
                  value={ami}
                  onChange={(event) => setAmi(event.target.value)}
                  placeholder="ami-... (optional)"
                />
              </label>
              <label>
                <span>{messages.ingressCidr}</span>
                <ComboBox
                  value={ingressCidr}
                  onChange={setIngressCidr}
                  options={options?.cidr_presets ?? []}
                  placeholder="203.0.113.0/24"
                  label={messages.ingressCidr}
                />
              </label>
              <label>
                <span>{messages.ports}</span>
                <ComboBox
                  value={ports}
                  onChange={setPorts}
                  options={options?.port_presets ?? []}
                  placeholder="80,443"
                  label={messages.ports}
                />
              </label>
              <label>
                <span>Auth method</span>
                <select value={authType} onChange={(event) => setAuthType(event.target.value)}>
                  <option value="key_pair">Key pair</option>
                  <option value="password">Password</option>
                </select>
              </label>
              {authType === "key_pair" && (
                <label>
                  <span>Key pair name</span>
                  <input
                    value={keyName}
                    onChange={(event) => setKeyName(event.target.value)}
                    placeholder="my-key-pair"
                  />
                </label>
              )}
              {authType === "password" && (
                <>
                  <label>
                    <span>OS username</span>
                    <input
                      value={osUsername}
                      onChange={(event) => setOsUsername(event.target.value)}
                      placeholder="ec2-user"
                    />
                  </label>
                  <label>
                    <span>Password</span>
                    <input
                      type="password"
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                      placeholder="Set EC2 password"
                    />
                  </label>
                </>
              )}
            </div>
            <p className="muted">{messages.amiNote}</p>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={project.acknowledged_worldwide}
                onChange={(event) =>
                  patchProject({ acknowledged_worldwide: event.target.checked })
                }
              />
              <span>{messages.ackWorldwide}</span>
            </label>
            {!templateChoice && (
              <p className="muted">Pick a template above, then click Apply to generate resources.</p>
            )}
            <button
              className={templateChoice ? "primary" : ""}
              disabled={!templateChoice || busy}
              onClick={() => void applyTemplate()}
            >
              {messages.applyTemplate}
            </button>
            <p className="muted">{project.resources.length} resource(s) configured.</p>
          </section>
        )}

        {step === 1 && (
          <section>
            <h2>Resources</h2>
            <div className="add-row">
              <select value={newType} onChange={(event) => setNewType(event.target.value)}>
                {enabledTypes.map((resource) => (
                  <option key={resource.id} value={resource.id}>
                    {resource.label}
                  </option>
                ))}
              </select>
              <input
                value={newName}
                onChange={(event) => setNewName(event.target.value)}
                placeholder="terraform_label"
              />
              <button onClick={addResource}>Add resource</button>
            </div>

            {project.resources.length === 0 && <p className="muted">No resources yet.</p>}
            {project.resources.length > 0 && (() => {
              const categories = [...new Set(project.resources.map((r) => typesById.get(r.type)?.category ?? "other"))];
              const visible = project.resources
                .map((resource, index) => ({ resource, index, meta: typesById.get(resource.type) }))
                .filter(({ meta }) => (meta?.category ?? "other") === activeTab);
              const tabLabels: Record<string, string> = {
                network: "Network", compute: "Compute", storage: "Storage",
                database: "Database", identity: "Identity",
                load_balancing: "Load Balancing", containers: "Containers",
              };
              return (
                <>
                  <div className="tab-bar">
                    {categories.map((cat) => (
                      <button
                        key={cat}
                        className={"tab" + (activeTab === cat ? " active" : "")}
                        onClick={() => setActiveTab(cat)}
                      >
                        {tabLabels[cat] ?? cat}
                      </button>
                    ))}
                  </div>
                  {visible.length === 0 && <p className="muted">No resources in this category.</p>}
                  {visible.map(({ resource, index, meta }) => {
                    if (!meta) return null;
                    return (
                      <ResourceEditor
                        key={`${resource.type}-${resource.name}-${index}`}
                        resource={resource}
                        meta={meta}
                        fieldOptions={options?.field_options ?? {}}
                        allResources={project.resources}
                        region={project.region}
                        cloudImages={cloudImages}
                        cloudFlavors={cloudFlavors}
                        cloudAzs={cloudAzs}
                        onChange={(field, raw) => setAttribute(index, field, raw)}
                        onRemove={() => removeResource(index)}
                      />
                    );
                  })}
                </>
              );
            })()}

            <button className="secondary" disabled={busy} onClick={() => void runValidate()}>
              {busy && busyAction === "validate" ? "Validating..." : messages.validate}
            </button>
            <FindingsList findings={findings} />
          </section>
        )}

        {step === 2 && (
          <section>
            <h2>Review</h2>
            {catalog && (
              <p className="muted">
                Provider: <strong>{catalog.display_name}</strong> ({catalog.provider_source} {catalog.provider_version_constraint}) · Terraform {catalog.terraform_min_version}
              </p>
            )}
            <button className="secondary" disabled={busy} onClick={() => void runGenerate()}>
              {busy && busyAction === "generate" ? "Generating..." : messages.generate}
            </button>
            <button className="secondary" disabled={busy || project.resources.length === 0} onClick={() => void runCliValidate()}>
              {busy && busyAction === "cli-validate" ? "Validating with terraform CLI..." : messages.cliValidate}
            </button>
            {lockFile && (
              <p className="muted">Lock file captured ({lockFile.length} bytes). Will be included in ZIP download.</p>
            )}
            <FindingsList findings={findings} />
            <h3>{messages.dependenciesHeading}</h3>
            <button className="secondary" disabled={busy} onClick={() => void runDependencies()}>
              {messages.analyzeDependencies}
            </button>
            {dependencies && (
              <div className="dependency-panel">
                <p className="muted">
                  {dependencies.nodes.length} resources · {dependencies.edges.length} references
                </p>
                {dependencies.cycles.map((cycle, index) => (
                  <p key={`cycle-${index}`} className="finding error">
                    <span className="badge">error</span> circular dependency: {cycle.join(" → ")}
                  </p>
                ))}
                {dependencies.missing_references.map((missing, index) => (
                  <p key={`missing-${index}`} className="finding error">
                    <span className="badge">error</span> {missing.resource} →{" "}
                    {missing.reference} (missing)
                  </p>
                ))}
                {dependencies.duplicates.map((duplicate, index) => (
                  <p key={`duplicate-${index}`} className="finding warning">
                    <span className="badge">warning</span> duplicate {duplicate.type}:{" "}
                    {duplicate.labels.join(", ")}
                  </p>
                ))}
                {dependencies.suggestions.length > 0 ? (
                  <ul className="findings">
                    {dependencies.suggestions.map((suggestion, index) => (
                      <li key={`suggestion-${index}`} className="finding info">
                        <span className="badge">suggest</span>
                        <span>{suggestion.reason}</span>
                        {suggestion.default_attributes && (
                          <button className="secondary" onClick={() => addSuggestion(suggestion)}>
                            {messages.addDependency}
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  dependencies.cycles.length === 0 &&
                  dependencies.missing_references.length === 0 && (
                    <p className="muted">{messages.noDependencies}</p>
                  )
                )}
              </div>
            )}
            {Object.keys(files).length > 0 && (
              <div className="preview">
                <ul className="file-list">
                  {Object.keys(files).map((name) => (
                    <li key={name}>
                      <button
                        className={name === selectedFile ? "file active" : "file"}
                        onClick={() => setSelectedFile(name)}
                      >
                        {name}
                      </button>
                    </li>
                  ))}
                </ul>
                <pre>{selectedFile ? files[selectedFile] : ""}</pre>
              </div>
            )}
          </section>
        )}

        {step === 3 && (
          <section>
            <h2>Download</h2>
            <p className="muted">
              {project.name} · {project.region} · {project.resources.length} resource(s)
            </p>
            <label>
              <span>ZIP file name (optional)</span>
              <input
                value={zipFileName}
                onChange={(event) => setZipFileName(event.target.value)}
                placeholder={packageFileName(project.name)}
              />
            </label>
            <button disabled={busy || project.resources.length === 0} onClick={() => void runDownload()}>
              {busy && busyAction === "download" ? "Packaging..." : messages.download}
            </button>
            <button className="secondary" disabled={busy || project.resources.length === 0} onClick={() => void saveToManage()}>
              Save to Manage
            </button>
            {project.resources.length === 0 && (
              <p className="muted">No resources configured. Go back to Setup to apply a template or add resources first.</p>
            )}
            <FindingsList findings={findings} />
          </section>
        )}
      </main>

      <footer>
        <button className="secondary" disabled={step === 0} onClick={() => setStep(step - 1)}>
          {messages.back}
        </button>
        <span className="muted">
          Step {step + 1} of {messages.steps.length}
        </span>
        <button className="secondary" disabled={step === messages.steps.length - 1} onClick={() => setStep(step + 1)}>
          {messages.next}
        </button>
      </footer>
    </div>
          </>
        )}
        {sidebarTab === "upload" && (
          <main className="upload-page">
            <h2>Upload Template</h2>
            <p className="muted">Upload a Terraform template as a .zip file. The .tf files will be parsed automatically.</p>

            <div className="upload-form">
              <div className="field-grid">
                <label>
                  <span>Template name</span>
                  <input value={uploadName} onChange={(e) => setUploadName(e.target.value)} placeholder="my-template" />
                </label>
                <label>
                  <span>Description (optional)</span>
                  <input value={uploadDescription} onChange={(e) => setUploadDescription(e.target.value)} placeholder="Description" />
                </label>
              </div>
              <div className="upload-file-row">
                <input type="file" accept=".zip" onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (!file || !uploadName.trim()) return;
                  setUploadBusy(true); setError("");
                  try {
                    const reader = new FileReader();
                    reader.onload = async () => {
                      const base64 = (reader.result as string).split(",")[1];
                      const result = await api.uploadTemplate(uploadName.trim(), uploadDescription.trim(), base64);
                      setNotice("Uploaded: " + result.template.name + " (" + result.template.provider_display + ", " + result.template.resource_count + " resources)");
                      setUploadName(""); setUploadDescription(""); void loadUploaded();
                    };
                    reader.readAsDataURL(file);
                  } catch (caught) { setError(describeApiError(caught)); }
                  finally { setUploadBusy(false); }
                }} disabled={uploadBusy || !uploadName.trim()} />
                {uploadBusy && <span className="muted">Uploading...</span>}
              </div>
            </div>
            <h3>Uploaded Templates</h3>
            {uploadedTemplates.length === 0 ? (
              <p className="muted">No uploaded templates yet.</p>
            ) : (
              <div className="template-cards">
                {uploadedTemplates.map((t) => (
                  <div key={t.id as string} className="template-card">
                    <strong>{t.name as string}</strong>
                    <span className="template-variant">{t.provider_display as string}</span>
                    <span className="muted">{t.resource_count as number} resources</span>
                    <span className="muted">{t.description as string}</span>
                  </div>
                ))}
              </div>
            )}
          </main>
        )}
        {sidebarTab === "manage" && (
          <main className="manage-page">
            <h2>Manage</h2>
            <nav className="manage-tabs">
              <button className={manageTab === "projects" ? "manage-tab active" : "manage-tab"} onClick={() => { setManageTab("projects"); void loadManageProjects(); }}>Projects</button>
              <button className={manageTab === "deploy" ? "manage-tab active" : "manage-tab"} onClick={() => { setManageTab("deploy"); if (manageSelected) void loadDeployHistory(manageSelected); }}>Deploy</button>
              <button className={manageTab === "resources" ? "manage-tab active" : "manage-tab"} onClick={() => { setManageTab("resources"); if (manageSelected) void loadManageResources(manageSelected); }}>Resources</button>
              <button className={manageTab === "metrics" ? "manage-tab active" : "manage-tab"} onClick={() => { setManageTab("metrics"); void loadManageMetrics(); }}>Metrics</button>
              <button className={manageTab === "visualize" ? "manage-tab active" : "manage-tab"} onClick={() => { setManageTab("visualize"); if (manageSelected) void loadManageResources(manageSelected); }}>Visualize</button>
              <button className={manageTab === "shapes" ? "manage-tab active" : "manage-tab"} onClick={() => setManageTab("shapes")}>Shapes</button>
            </nav>

            {manageTab === "projects" && (
              <div className="manage-projects">
                {manageProjects.length === 0 ? (
                  <div className="manage-empty">
                    <svg viewBox="0 0 64 64" width="48" height="48" fill="none" xmlns="http://www.w3.org/2000/svg" className="manage-empty-icon">
                      <rect x="8" y="12" width="48" height="40" rx="6" stroke="var(--accent)" strokeWidth="2" opacity="0.4"/>
                      <path d="M20 28h24M20 36h16" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" opacity="0.4"/>
                    </svg>
                    <p className="muted">No projects yet.</p>
                    <button className="manage-cta-btn" onClick={() => setSidebarTab("generate")}>Go to Generate</button>
                  </div>
                ) : (
                  <div className="manage-project-cards">
                    {manageProjects.map((p) => {
                      const status = p.deploy_status as string;
                      const statusClass = status === "success" ? "ok" : status === "failed" ? "err" : status === "running" ? "run" : "idle";
                      const provider = p.provider as string;
                      const providerClass = provider === "aws" ? "aws" : provider === "huaweicloud" ? "huawei" : provider === "docker" ? "docker" : "other";
                      return (
                        <div key={p.name as string} className={"manage-project-card" + (manageSelected === p.name ? " selected" : "")} onClick={() => { setManageSelected(p.name as string); }}>
                          <div className="manage-card-header">
                            <strong>{p.name as string}</strong>
                            <span className={"manage-status-badge " + statusClass}>{status}</span>
                          </div>
                          <div className="manage-card-body">
                            <span className={"provider-badge " + providerClass}>{provider}</span>
                            <span className="muted">{p.resource_count as number} resources</span>
                            {(p.last_deploy as string | null) && <span className="muted">Last: {new Date(p.last_deploy as string).toLocaleString()}</span>}
                          </div>
                          <div className="manage-card-actions">
                            <button onClick={(e) => { e.stopPropagation(); setManageSelected(p.name as string); setManageTab("deploy"); }}>Deploy</button>
                            <button onClick={async (e) => { e.stopPropagation(); try { await api.manageArchiveProject(p.name as string); void loadManageProjects(); } catch (c) { setError(describeApiError(c)); } }}>Archive</button>
                            <button onClick={async (e) => { e.stopPropagation(); try { await api.manageDeleteProject(p.name as string); void loadManageProjects(); } catch (c) { setError(describeApiError(c)); } }}>Delete</button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            {manageTab === "deploy" && (
              <div className="manage-deploy">
                {!manageSelected ? (
                  <p className="muted">Select a project from the Projects tab first.</p>
                ) : (
                  <>
                    <div className="deploy-header">
                      <h3>{manageSelected}</h3>
                      <div className="deploy-actions">
                        <button className={"deploy-btn plan" + (deployCurrentAction === "plan" ? " current" : "")} disabled={deployRunning} onClick={() => void runDeploy("plan")}>{deployCurrentAction === "plan" ? "Running Plan..." : "Plan"}</button>
                        <button className={"deploy-btn apply" + (deployCurrentAction === "apply" ? " current" : "")} disabled={deployRunning} onClick={() => void applyWithReview()}>{deployCurrentAction === "apply" ? "Running Apply..." : "Apply"}</button>
                        <button className={"deploy-btn destroy" + (deployCurrentAction === "destroy" ? " current" : "")} disabled={deployRunning} onClick={() => void runDeploy("destroy")}>{deployCurrentAction === "destroy" ? "Running Destroy..." : "Destroy"}</button>
                      </div>
                    </div>
                    <div className="deploy-toolbar">
                      <button className="deploy-tool-btn" onClick={() => setDeployOutput([])} disabled={deployOutput.length === 0}>Clear</button>
                      <button className="deploy-tool-btn stop" onClick={() => { if (deployEventSourceRef.current) { deployEventSourceRef.current.close(); deployEventSourceRef.current = null; } setDeployRunning(false); setDeployCurrentAction(""); }} disabled={!deployRunning}>Stop</button>
                    </div>
                    <div className="deploy-terminal" ref={deployTerminalRef}>
                      {deployOutput.length === 0 ? (
                        <span className="muted">Click Plan / Apply / Destroy to start. Output will stream here in real-time.</span>
                      ) : (
                        deployOutput.map((line, i) => (
                          <div key={i} className={"terminal-line " + line.type}>{line.data}</div>
                        ))
                      )}
                      {deployRunning && <div className="terminal-line status">Running...</div>}
                    </div>
                    {manageResources.length > 0 && (() => {
                      const proj = manageProjects.find((p) => p.name === manageSelected);
                      const provider = (proj?.provider as string) || "aws";
                      const graphData = buildGraphFromResources(manageResources, provider);
                      return (
                        <div className="deploy-3d-panel">
                          <h4>3D Infrastructure {deployRunning && deployCurrentAction === "apply" ? "(Deploying...)" : ""}</h4>
                          <Infrastructure3D data={graphData} provider={provider} deployMode={deployRunning && deployCurrentAction === "apply"} />
                        </div>
                      );
                    })()}
                    {deployOutputs.length > 0 && (
                      <div className="deploy-outputs">
                        <h4>Output Variables</h4>
                        <div className="output-list">
                          {deployOutputs.map((o) => (
                            <div key={o.name} className="output-item">
                              <span className="output-name">{o.name}</span>
                              <span className={"output-value" + (o.sensitive ? " sensitive" : "")}>{o.value}</span>
                              {!o.sensitive && (
                                <button className="output-copy-btn" title="Copy" onClick={() => void navigator.clipboard.writeText(o.value)}>
                                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
                                </button>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    {manageHistory.length > 0 && (
                      <div className="deploy-history">
                        <h4>Deploy History</h4>
                        <div className="history-list">
                          {manageHistory.map((h, i) => {
                            const action = h.action as string;
                            const status = h.status as string;
                            const stClass = status === "success" ? "ok" : status === "failed" ? "err" : "run";
                            return (
                              <div key={i} className="history-item">
                                <span className={"history-action " + stClass}>{action}</span>
                                <span className={"history-status " + stClass}>{status}</span>
                                <span className="history-time">{h.timestamp as string}</span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>
            )}

            {manageTab === "resources" && (
              <div className="manage-resources">
                {!manageSelected ? (
                  <p className="muted">Select a project from the Projects tab first.</p>
                ) : (
                  <>
                    <div className="resources-header">
                      <h3>{manageSelected}</h3>
                      <button className="drift-btn" disabled={driftLoading} onClick={() => void runDrift()}>Detect Drift</button>
                    </div>
                    {driftResult && (
                      <div className={"drift-result " + (driftResult.drifted ? "drifted" : "synced")}>
                        <strong>{driftResult.drifted ? "Drift Detected" : "No Drift (In Sync)"}</strong>
                        <pre className="drift-output">{driftResult.output}</pre>
                      </div>
                    )}
                    <table className="resource-table">
                      <thead>
                        <tr><th>Type</th><th>Name</th><th>Status</th></tr>
                      </thead>
                      <tbody>
                        {manageResources.length === 0 ? (
                          <tr><td colSpan={3} className="muted">No resources found.</td></tr>
                        ) : (
                          manageResources.map((r, i) => {
                            const st = r.status as string;
                            const stClass = st === "success" ? "ok" : st === "failed" ? "err" : st === "running" ? "run" : "idle";
                            return (
                              <tr key={i}>
                                <td><span className="resource-type-icon">{resourceTypeIcon(r.type as string)}</span>{r.type as string}</td>
                                <td>{r.name as string}</td>
                                <td><span className={"manage-status-badge " + stClass}>{st}</span></td>
                              </tr>
                            );
                          })
                        )}
                      </tbody>
                    </table>
                  </>
                )}
              </div>
            )}

            {manageTab === "metrics" && (
              <div className="manage-metrics">
                {!manageMetrics ? (
                  <p className="muted">Loading metrics...</p>
                ) : (
                  <>
                    <div className="metrics-cards">
                      <div className="metric-card"><div className="metric-value">{manageMetrics.total_projects as number}</div><div className="metric-label">Total Projects</div></div>
                      <div className="metric-card"><div className="metric-value">{manageMetrics.active_projects as number}</div><div className="metric-label">Active</div></div>
                      <div className="metric-card"><div className="metric-value">{manageMetrics.total_resources as number}</div><div className="metric-label">Total Resources</div></div>
                      <div className="metric-card"><div className="metric-value">{manageMetrics.archived_projects as number}</div><div className="metric-label">Archived</div></div>
                    </div>
                    <div className="metrics-panels">
                      <div className="metrics-panel">
                        <h4>Provider Distribution</h4>
                        {Object.keys(manageMetrics.provider_distribution as Record<string, number>).length === 0 ? (
                          <p className="muted">No data</p>
                        ) : (
                          <div className="bar-chart">
                            {Object.entries(manageMetrics.provider_distribution as Record<string, number>).map(([k, v]) => {
                              const max = Math.max(...Object.values(manageMetrics.provider_distribution as Record<string, number>));
                              return (
                                <div key={k} className="bar-row">
                                  <span className="bar-label">{k}</span>
                                  <div className="bar-track"><div className="bar-fill" style={{ width: `${(v / max) * 100}%` }} /></div>
                                  <span className="bar-value">{v}</span>
                                </div>
                              );
                            })}
                          </div>
                        )}
                      </div>
                      <div className="metrics-panel">
                        <h4>Resource Types</h4>
                        {Object.keys(manageMetrics.type_distribution as Record<string, number>).length === 0 ? (
                          <p className="muted">No data</p>
                        ) : (
                          <div className="bar-chart">
                            {Object.entries(manageMetrics.type_distribution as Record<string, number>).map(([k, v]) => {
                              const max = Math.max(...Object.values(manageMetrics.type_distribution as Record<string, number>));
                              return (
                                <div key={k} className="bar-row">
                                  <span className="bar-label">{k}</span>
                                  <div className="bar-track"><div className="bar-fill purple" style={{ width: `${(v / max) * 100}%` }} /></div>
                                  <span className="bar-value">{v}</span>
                                </div>
                              );
                            })}
                          </div>
                        )}
                      </div>
                      <div className="metrics-panel">
                        <h4>Deploy Status</h4>
                        <div className="status-pies">
                          {Object.entries(manageMetrics.status_distribution as Record<string, number>).map(([k, v]) => {
                            const cls = k === "success" ? "ok" : k === "failed" ? "err" : k === "running" ? "run" : "idle";
                            return (
                              <div key={k} className={"status-pie " + cls}>
                                <div className="pie-value">{v}</div>
                                <div className="pie-label">{k}</div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    </div>
                  </>
                )}
              </div>
            )}

            {manageTab === "visualize" && (
              <div className="manage-visualize">
                {!manageSelected ? (
                  <p className="muted">Select a project from the Projects tab first.</p>
                ) : (
                  <>
                    <div className="infra3d-toolbar">
                      <h3>{manageSelected} - 3D Infrastructure</h3>
                      <button className="infra3d-fullscreen-btn" onClick={() => setInfra3dFullscreen(true)}>
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/></svg>
                        Fullscreen
                      </button>
                    </div>
                    {(() => {
                      const proj = manageProjects.find((p) => p.name === manageSelected);
                      const provider = (proj?.provider as string) || "aws";
                      const graphData = buildGraphFromResources(manageResources, provider);
                      return <Infrastructure3D data={graphData} provider={provider} />;
                    })()}
                  </>
                )}
              </div>
            )}
            {manageTab === "shapes" && (
              <div className="manage-shapes">
                <ShapePreview />
              </div>
            )}
          </main>
        )}
      </div>

      {planReview && (
        <div className="plan-review-overlay" onClick={() => setPlanReview(null)}>
          <div className="plan-review-modal" onClick={(e) => e.stopPropagation()}>
            <h3>Plan Review — Confirm Changes</h3>
            <div className="plan-summary">
              <span className="plan-badge create">+{planReview.create} to add</span>
              <span className="plan-badge change">~{planReview.change} to change</span>
              <span className="plan-badge destroy">-{planReview.destroy} to destroy</span>
            </div>
            {planReview.create === 0 && planReview.change === 0 && planReview.destroy === 0 && (
              <p className="plan-no-changes">No changes detected. Infrastructure is up-to-date.</p>
            )}
            <div className="plan-output-terminal">
              {planReview.output.split("\n").map((line, i) => (
                <div key={i} className="terminal-line stdout">{line}</div>
              ))}
            </div>
            <div className="plan-review-actions">
              <button className="deploy-btn apply" disabled={planReview.create === 0 && planReview.change === 0 && planReview.destroy === 0} onClick={() => { setPlanReview(null); void runDeploy("apply"); }}>Confirm Apply</button>
              <button className="deploy-tool-btn" onClick={() => setPlanReview(null)}>Cancel</button>
            </div>
          </div>
        </div>
      )}

      {infra3dFullscreen && manageSelected && (() => {
        const proj = manageProjects.find((p) => p.name === manageSelected);
        const provider = (proj?.provider as string) || "aws";
        const graphData = buildGraphFromResources(manageResources, provider);
        return (
          <>
            <div className="infra3d-fullscreen-overlay" onClick={() => setInfra3dFullscreen(false)} />
            <button className="infra3d-fullscreen-close" onClick={() => setInfra3dFullscreen(false)}>x</button>
            <Infrastructure3D data={graphData} provider={provider} fullscreen />
          </>
        );
      })()}

      <div className="toast-container">
        {error && (
          <div className="toast toast-error">
            <svg className="toast-icon" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M10 2L1 18h18L10 2z" fill="currentColor" opacity="0.9"/>
              <path d="M10 8v4" stroke="#fff" strokeWidth="2" strokeLinecap="round"/>
              <circle cx="10" cy="15" r="1" fill="#fff"/>
            </svg>
            <span className="toast-text">{error}</span>
            <button className="toast-close" onClick={() => setError("")}>×</button>
          </div>
        )}
        {cloudError && (
          <div className="toast toast-error">
            <svg className="toast-icon" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M10 2L1 18h18L10 2z" fill="currentColor" opacity="0.9"/>
              <path d="M10 8v4" stroke="#fff" strokeWidth="2" strokeLinecap="round"/>
              <circle cx="10" cy="15" r="1" fill="#fff"/>
            </svg>
            <span className="toast-text">{cloudError}</span>
            <button className="toast-close" onClick={() => setCloudError("")}>×</button>
          </div>
        )}
        {notice && !error && (
          <div className="toast toast-notice">
            <svg className="toast-icon" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="10" cy="10" r="9" fill="currentColor" opacity="0.9"/>
              <path d="M6 10l2.5 2.5L14 7" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" fill="none"/>
            </svg>
            <span className="toast-text">{notice}</span>
            <button className="toast-close" onClick={() => setNotice("")}>×</button>
          </div>
        )}
      </div>

      <svg className="cat-mascot" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Mascot">
        <circle cx="32" cy="34" r="22" fill="#7c3aed" opacity="0.15"/>
        <path d="M16 20 L20 8 L28 18 Z" fill="#7c3aed" opacity="0.8"/>
        <path d="M48 20 L44 8 L36 18 Z" fill="#7c3aed" opacity="0.8"/>
        <circle cx="24" cy="30" r="3.5" fill="#7c3aed"/>
        <circle cx="40" cy="30" r="3.5" fill="#7c3aed"/>
        <circle cx="24" cy="30" r="1.5" fill="#fff"/>
        <circle cx="40" cy="30" r="1.5" fill="#fff"/>
        <path d="M28 38 Q32 42 36 38" stroke="#7c3aed" strokeWidth="2" fill="none" strokeLinecap="round"/>
        <path d="M32 36 L30 40 L34 40 Z" fill="#7c3aed" opacity="0.6"/>
        <line x1="18" y1="36" x2="26" y2="37" stroke="#7c3aed" strokeWidth="1.5" opacity="0.4"/>
        <line x1="46" y1="36" x2="38" y2="37" stroke="#7c3aed" strokeWidth="1.5" opacity="0.4"/>
      </svg>
    </div>
  );
}

export default function App() {
  const [ready, setReady] = useState(hasSessionToken());
  return ready ? <Workbench /> : <TokenGate onReady={() => setReady(true)} />;
}
