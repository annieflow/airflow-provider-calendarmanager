/*! SPDX-License-Identifier: Apache-2.0 */
import { ChakraProvider } from "@chakra-ui/react";

import { App } from "./App";
import { ColorModeProvider } from "./context/colorMode";
import { localSystem } from "./theme";

/** Airflow props (dagId, ...) are not used: this page is a navigation entry, not tied to a Dag. */
export interface PluginComponentProps {
  [key: string]: unknown;
}

/**
 * The plugin component Airflow loads. It uses the Chakra system of the Airflow UI (globalThis.ChakraUISystem), so
 * the page has the same theme as the rest of Airflow, and falls back to Chakra's default theme outside Airflow.
 */
// eslint-disable-next-line @typescript-eslint/no-unused-vars -- the signature Airflow calls the component with
const PluginComponent = (_props: PluginComponentProps) => (
  <ChakraProvider value={globalThis.ChakraUISystem ?? localSystem}>
    <ColorModeProvider>
      <App />
    </ColorModeProvider>
  </ChakraProvider>
);

export default PluginComponent;
