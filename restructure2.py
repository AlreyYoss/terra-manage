
"""Restructure App.tsx: add sidebar with tabs. Uses string replacement."""
import re

f = r"D:\Codes\terraform-generator\frontend\src\App.tsx"
with open(f, "r", encoding="utf-8") as fh:
    content = fh.read()

# 1. Add sidebar state after uploadBusy state
old_state = '  const [uploadBusy, setUploadBusy] = useState(false);'
new_state = old_state + '\n\n  // Sidebar state (D57)\n  const [activeTab, setActiveTab] = useState<"generate" | "upload">("generate");\n  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);\n  const [uploadedTemplates, setUploadedTemplates] = useState<Record<string, unknown>[]>([]);'
content = content.replace(old_state, new_state, 1)

# 2. Replace return + app div with sidebar layout
old_return = '  return (\n    <div className="app">'
new_return = "  async function loadUploaded() {\n    try {\n      const result = await api.uploadedTemplates();\n      setUploadedTemplates(result.templates);\n    } catch {\n      // ignore\n    }\n  }\n\n  return (\n    <div className=\"app-layout\">\n      <aside className={sidebarCollapsed ? \"sidebar collapsed\" : \"sidebar\"}>\n        <button className=\"sidebar-toggle\" onClick={() => setSidebarCollapsed(!sidebarCollapsed)}>\n          {sidebarCollapsed ? \"▶\" : \"◀\"}\n        </button>\n        <div className=\"sidebar-items\">\n          <div className={\"sidebar-item\" + (activeTab === \"generate\" ? \" active\" : \"\")} onClick={() => setActiveTab(\"generate\")}>\n            <span className=\"sidebar-icon\">⚡</span>\n            {!sidebarCollapsed && <span className=\"sidebar-label\">Generate</span>}\n          </div>\n          <div className={\"sidebar-item\" + (activeTab === \"upload\" ? \" active\" : \"\")} onClick={() => { setActiveTab(\"upload\"); void loadUploaded(); }}>\n            <span className=\"sidebar-icon\">὎6</span>\n            {!sidebarCollapsed && <span className=\"sidebar-label\">Upload Template</span>}\n          </div>\n          <div className=\"sidebar-item disabled\" title=\"Coming soon\">\n            <span className=\"sidebar-icon\">ὒ7</span>\n            {!sidebarCollapsed && <span className=\"sidebar-label\">Manage (soon)</span>}\n          </div>\n        </div>\n      </aside>\n      <div className=\"app-content\">\n        {activeTab === \"generate\" && (\n          <>\n    <div className=\"app\">"
content = content.replace(old_return, new_return, 1)

# 3. Remove the upload section from Setup page
upload_pattern = r'# AI[^\n]*\n\s*<div className="upload-section">.*?</div>\s*</div>'
content = re.sub(upload_pattern, '', content, count=1, flags=re.DOTALL)

# 4. Close generate tab + add upload tab before cat mascot
old_footer = '      </footer>\n      <svg className="cat-mascot"'
new_footer = """      </footer>
          </>
        )}
        {activeTab === "upload" && (
          <main className="upload-page">
            <h2>Upload Template</h2>
            <p className="muted">Upload a Terraform template as a .zip file. The .tf files will be parsed automatically.</p>
            {error && <div className="banner error">{error}</div>}
            {notice && !error && <div className="banner notice">{notice}</div>}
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
      </div>
      <svg className="cat-mascot\""""
content = content.replace(old_footer, new_footer, 1)

with open(f, "w", encoding="utf-8") as fh:
    fh.write(content)
print("Done - App.tsx restructured")
