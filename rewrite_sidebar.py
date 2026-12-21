
p = r'D:\Codes\terraform-generator\frontend\src\styles.css'
c = open(p, encoding='utf-8').read()

start = c.find('/* Sidebar layout (D57) */')
end = c.find('.app-content .app {')

if start == -1 or end == -1:
    print(f'ERROR: markers not found')
    exit(1)

clean_css = """/* Sidebar layout (D57) */
.app-layout {
  display: flex;
  min-height: 100vh;
}

.sidebar {
  width: 200px;
  background: var(--panel);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  transition: width 0.25s cubic-bezier(0.16, 1, 0.3, 1);
  box-shadow: 2px 0 12px rgba(124, 58, 237, 0.06);
  z-index: 10;
  flex-shrink: 0;
}

.sidebar.collapsed {
  width: 56px;
}

/* Brand row */
.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 12px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 4px;
}

.sidebar-logo {
  width: 28px;
  height: 28px;
  min-width: 28px;
  border-radius: 6px;
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-dark) 100%);
  color: #fff;
  font-size: 0.68rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 6px rgba(124, 58, 237, 0.3);
}

.sidebar-brand-text {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text);
  white-space: nowrap;
}

.sidebar-toggle {
  margin-left: auto;
  padding: 4px;
  border: none;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  border-radius: 4px;
  transition: color 0.2s, background 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
}

.sidebar-toggle:hover {
  color: var(--accent);
  background: var(--accent-light);
}

.sidebar-chevron {
  width: 14px;
  height: 14px;
  transition: transform 0.25s ease;
}

.sidebar-chevron.rotated {
  transform: rotate(180deg);
}

/* Sidebar items */
.sidebar-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 0 12px;
}

.sidebar-item {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 10px 0;
  border-radius: 0;
  cursor: pointer;
  transition: background 0.2s ease, color 0.2s ease;
  color: var(--muted);
  position: relative;
}

.sidebar-item:hover:not(.disabled) {
  background: var(--accent-light);
  color: var(--accent-dark);
}

.sidebar-item.active {
  background: var(--accent);
  color: #fff;
}

.sidebar-item.disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.sidebar-icon {
  width: 20px;
  height: 20px;
  min-width: 20px;
  flex-shrink: 0;
}

.sidebar-label {
  font-size: 0.82rem;
  font-weight: 500;
  white-space: nowrap;
}

.sidebar-soon {
  margin-left: auto;
  font-size: 0.6rem;
  font-weight: 600;
  padding: 2px 6px;
  border-radius: 8px;
  background: var(--accent-light);
  color: var(--accent-dark);
}

/* Collapsed state */
.sidebar.collapsed .sidebar-brand {
  justify-content: center;
  padding: 14px 0;
}

.sidebar.collapsed .sidebar-toggle {
  display: none;
}

.app-content {
  flex: 1;
  min-width: 0;
  padding: 0;
}

"""

c = c[:start] + clean_css + c[end:]
open(p, 'w', encoding='utf-8').write(c)
print(f'Sidebar CSS rewritten, total: {len(c)} chars')
