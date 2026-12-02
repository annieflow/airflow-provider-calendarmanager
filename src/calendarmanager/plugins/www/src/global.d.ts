/*! SPDX-License-Identifier: Apache-2.0 */

import type { SystemContext } from "@chakra-ui/react";

export type global = object;

declare global {
  var ChakraUISystem: SystemContext | undefined;
}
