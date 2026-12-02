/*! SPDX-License-Identifier: Apache-2.0 */
import react from "@vitejs/plugin-react";
import { resolve } from "node:path";
import cssInjectedByJsPlugin from "vite-plugin-css-injected-by-js";
import { defineConfig } from "vitest/config";

// Airflow 3.1+ loads a React plugin as a UMD file whose global is `AirflowPlugin` and whose default export is the
// component. React and friends come from Airflow itself, so they are external here.
export default defineConfig(({ command }) => ({
  base: "./",
  plugins: [react(), cssInjectedByJsPlugin()],
  // the bundle runs inside Airflow's page, where there is no `process`; tests must keep the development React
  define:
    command === "build" ? { "process.env.NODE_ENV": JSON.stringify("production"), global: "globalThis" } : {},
  build: {
    outDir: resolve(__dirname, "dist"),
    emptyOutDir: false,
    lib: {
      entry: resolve(__dirname, "src/main.tsx"),
      formats: ["umd"],
      name: "AirflowPlugin",
      fileName: () => "main.js",
    },
    rollupOptions: {
      external: ["react", "react-dom", "react-router-dom", "react/jsx-runtime"],
      output: {
        globals: {
          react: "React",
          "react-dom": "ReactDOM",
          "react-router-dom": "ReactRouterDOM",
          "react/jsx-runtime": "ReactJSXRuntime",
        },
      },
    },
  },
  test: { environment: "happy-dom", globals: true, setupFiles: "./tests/setup.ts", css: false },
}));
