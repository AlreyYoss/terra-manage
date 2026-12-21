export interface ResourceConfig {
  type: string;
  name: string;
  attributes: Record<string, unknown>;
}

export interface DataSourceConfig {
  type: string;
  name: string;
  attributes: Record<string, unknown>;
}

export interface Project {
  provider: string;
  name: string;
  region: string;
  environment?: string;
  resources: ResourceConfig[];
  data_sources: DataSourceConfig[];
  acknowledged_worldwide: boolean;
  enable_outputs: boolean;
}

export type Severity = "error" | "warning" | "info";

export interface Finding {
  severity: Severity;
  message: string;
  resource?: string | null;
  field?: string | null;
}

export interface CatalogResource {
  id: string;
  label: string;
  category: string;
  terraform_type: string;
  status: string;
  reason?: string | null;
  required: string[];
  optional: string[];
  sensitive: string[];
}

export interface Catalog {
  provider: string;
  display_name: string;
  provider_source: string;
  provider_version_constraint: string;
  terraform_min_version: string;
  resources: CatalogResource[];
}

export interface TemplateParameter {
  name: string;
  required?: boolean | string;
  default?: unknown;
  description?: string;
}

export interface Template {
  id: string;
  provider: string;
  name: string;
  description: string;
  variants: string[];
  parameters: TemplateParameter[];
  uploaded?: boolean;
  resource_count?: number;
}

export interface ValidationResponse {
  ok: boolean;
  findings: Finding[];
}

export interface GenerateResponse {
  files: Record<string, string>;
  findings: Finding[];
}

export interface ApplyTemplateResponse {
  project: Project;
  added: string[];
  added_data_sources: string[];
  findings: Finding[];
}

export interface AmiImagePreset {
  id: string;
  label: string;
  owner: string;
  name_filter: string;
}

export interface OptionsPayload {
  regions: string[];
  region_labels: Record<string, string>;
  instance_types: string[];
  common_ports: number[];
  port_presets: string[];
  cidr_presets: string[];
  ami_images: AmiImagePreset[];
  allow_custom_image: boolean;
  field_options: Record<string, string[]>;
  notes: Record<string, string>;
}

export interface DependencySuggestion {
  resource: string;
  field: string;
  suggested_type: string;
  reason: string;
  multiple: boolean;
  reference_attribute: string;
  suggested_label?: string;
  default_attributes?: Record<string, unknown>;
}

export interface DependencyReport {
  nodes: { label: string; type: string; terraform_type: string | null }[];
  edges: { from: string; to: string }[];
  cycles: string[][];
  missing_references: { resource: string; reference: string }[];
  duplicates: { type: string; labels: string[] }[];
  suggestions: DependencySuggestion[];
}

export interface CliCheckResult {
  name: string;
  status: string;
  message: string;
  exit_code: number | null;
  output: string | null;
}

export interface CliValidationResponse {
  cli_available: boolean;
  cli_version: string | null;
  status: string;
  checks: CliCheckResult[];
  lock_file: string | null;
  findings: Finding[];
}

export interface CloudResource {
  id: string;
  name: string;
  os?: string;
  vcpus?: string;
  ram?: string;
  state?: string;
}