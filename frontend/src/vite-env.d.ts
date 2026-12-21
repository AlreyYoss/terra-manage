/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_SESSION_TOKEN?: string;
  readonly VITE_API_BASE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}