/*! SPDX-License-Identifier: Apache-2.0 */
import { ChakraProvider } from "@chakra-ui/react";
import { render as rtlRender, type RenderOptions } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";

import { localSystem } from "../src/theme";

/** Testing Library's render, inside the Chakra provider that Airflow gives the plugin in the UI. */
const Wrapper = ({ children }: { children: ReactNode }) => (
  <ChakraProvider value={localSystem}>{children}</ChakraProvider>
);

export const render = (ui: ReactElement, options?: RenderOptions) =>
  rtlRender(ui, { wrapper: Wrapper, ...options });
