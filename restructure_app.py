
"""Restructure App.tsx to add sidebar with tabs: Generate, Upload, Manage(soon)."""

import re

f = r"D:\Codes\terraform-generator\frontend\src\App.tsx"
with open(f, "r", encoding="utf-8") as fh:
    lines = fh.readlines()

# 1. Add sidebar state after cloudAzs state line
for i, line in enumerate(lines):
    if "const [cloudAzs, setCloudAzs]" in line:
        insert_idx = i + 1
        # Find the upload state lines too
        break

# Find upload state to insert after
for i, line in enumerate(lines):
    if "const [uploadBusy, setUploadBusy]" in line:
        insert_idx = i + 1
        break

sidebar_state = """
  // Sidebar state (D57)
  const [activeTab, setActiveTab] = useState<"generate" | "upload">("generate");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [uploadedTemplates, setUploadedTemplates] = useState<Record<string, unknown>[]>([]);
"""

lines.insert(insert_idx, sidebar_state)

# 2. Find and extract the upload section (from "" before upload-section to its closing </div>)
upload_start = None
upload_end = None
for i, line in enumerate(lines):
    if 'className="upload-section"' in line:
        # Find the start (the  line before it, or the div line)
        for j in range(i, max(i-5, 0), -1):
            if "# AI" in lines[j] or 'className="upload-section"' in lines[j]:
                upload_start = j
                break
        break

if upload_start is None:
    raise Exception("Could not find upload section start")

# Find the closing </div> for upload-section (track nesting)
depth = 0
for i in range(upload_start, len(lines)):
    if 'className="upload-section"' in lines[i]:
        depth = 1
        continue
    if depth > 0:
        depth += lines[i].count("<div") - lines[i].count("</div>")
        if depth <= 0:
            upload_end = i + 1  # include the closing </div>
            break

if upload_end is None:
    raise Exception("Could not find upload section end")

# Extract upload section lines
upload_lines = lines[upload_start:upload_end]

# Remove the upload section from its current position
# Also remove the  line if present
if "# AI" in upload_lines[0]:
    upload_lines = upload_lines[1:]  # remove AI watermark line

del lines[upload_start:upload_end]

# 3. Find the return statement and wrap content in sidebar layout
# Find "return (" followed by <div className="app">
return_idx = None
for i, line in enumerate(lines):
    if "return (" in line and i > 400:  # after state declarations
        return_idx = i
        break

if return_idx is None:
    raise Exception("Could not find return statement")

# Find the <div className="app"> line
app_div_idx = None
for i in range(return_idx, min(return_idx + 10, len(lines))):
    if 'className="app"' in lines[i]:
        app_div_idx = i
        break

if app_div_idx is None:
    raise Exception("Could not find app div")

# Replace the opening div
lines[app_div_idx] = '    <div className="app-layout">\n'

# Insert sidebar before the header
sidebar_html = """      <aside className={sidebarCollapsed ? "sidebar collapsed" : "sidebar"}>
        <button className="sidebar-toggle" onClick={() => setSidebarCollapsed(!sidebarCollapsed)}>
          {sidebarCollapsed ? "\\u25B6" : "\\u25C0"}
        </button>
        <div className="sidebar-items">
          <div
            className={"sidebar-item" + (activeTab === "generate" ? " active" : "")}
            onClick={() => setActiveTab("generate")}
          >
            <span className="sidebar-icon">\\u26A1</span>
            {!sidebarCollapsed && <span className="sidebar-label">Generate</span>}
          </div>
          <div
            className={"sidebar-item" + (activeTab === "upload" ? " active" : "")}
            onClick={() => { setActiveTab("upload"); void loadUploaded(); }}
          >
            <span className="sidebar-icon">\\u1F4E6</span>
            {!sidebarCollapsed && <span className="sidebar-label">Upload Template</span>}
          </div>
          <div className="sidebar-item disabled" title="Coming soon">
            <span className="sidebar-icon">\\u1F527</span>
            {!sidebarCollapsed && <span className="sidebar-label">Manage (soon)</span>}
          </div>
        </div>
      </aside>
      <div className="app-content">
"""

# Insert sidebar after the app-layout div
lines.insert(app_div_idx + 1, sidebar_html)

# Now find the closing </div> for app-layout (the last </div> before the closing );)
# and the cat-mascot SVG
# We need to add </div> to close app-content before the final </div>

# Find the cat-mascot SVG line
cat_idx = None
for i, line in enumerate(lines):
    if 'className="cat-mascot"' in line:
        cat_idx = i
        break

# Find the </div> that closes app-layout (after cat-mascot SVG)
# The SVG ends with </svg>, then </div> closes app
app_close_idx = None
for i in range(cat_idx if cat_idx else len(lines)-10, len(lines)):
    if "</svg>" in lines[i]:
        # Next </div> is the app close
        for j in range(i+1, min(i+5, len(lines))):
            if "</div>" in lines[j] and "app" not in lines[j]:
                app_close_idx = j
                break
        break

if app_close_idx is None:
    raise Exception("Could not find app closing div")

# Insert </div> to close app-content before the app-layout close
lines.insert(app_close_idx, "      </div>\n")

# 4. Wrap existing content (header through footer) in a generate tab conditional
# Find the <header> line
header_idx = None
for i in range(app_div_idx + 2, len(lines)):
    if "<header>" in lines[i]:
        header_idx = i
        break

# Find the </footer> line
footer_idx = None
for i in range(len(lines)):
    if "</footer>" in lines[i]:
        footer_idx = i
        break

if header_idx is None or footer_idx is None:
    raise Exception("Could not find header/footer")

# Insert generate tab wrapper before header
lines.insert(header_idx, '        {activeTab === "generate" && (\n')
lines.insert(header_idx + 1, '          <>\n')

# Adjust footer_idx for the 2 inserted lines
footer_idx += 2

# Insert closing after footer
lines.insert(footer_idx + 1, '          </>\n')
lines.insert(footer_idx + 2, '        )}\n')

# 5. Insert upload tab content after the generate tab closing
upload_tab_content = """        {activeTab === "upload" && (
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
                <input
                  type="file"
                  accept=".zip"
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file || !uploadName.trim()) return;
                    setUploadBusy(true);
                    setError("");
                    try {
                      const reader = new FileReader();
                      reader.onload = async () => {
                        const base64 = (reader.result as string).split(",")[1];
                        const result = await api.uploadTemplate(uploadName.trim(), uploadDescription.trim(), base64);
                        setNotice(`Uploaded: ${result.template.name} (${result.template.provider_display}, ${result.template.resource_count} resources)`);
                        setUploadName("");
                        setUploadDescription("");
                        void loadUploaded();
                      };
                      reader.readAsDataURL(file);
                    } catch (caught) {
                      setError(describeApiError(caught));
                    } finally {
                      setUploadBusy(false);
                    }
                  }}
                  disabled={uploadBusy || !uploadName.trim()}
                />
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
"""

# Find the line after the generate tab closing ")}"
# Search for the closing we just inserted
insert_after = footer_idx + 3  # after the ")}" we inserted
lines.insert(insert_after, upload_tab_content)

# 6. Add loadUploaded function before the return statement
# Find a good place - after the loadCloudResources function
load_uploaded_fn = """
  async function loadUploaded() {
    try {
      const result = await api.uploadedTemplates();
      setUploadedTemplates(result.templates);
    } catch {
      // ignore - templates will just be empty
    }
  }

"""

# Find the return statement and insert before it
for i, line in enumerate(lines):
    if "return (" in line and i > 400:
        lines.insert(i, load_uploaded_fn)
        break

# Write the modified file
with open(f, "w", encoding="utf-8") as fh:
    fh.writelines(lines)

print("App.tsx restructured with sidebar layout")
