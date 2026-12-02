/*! SPDX-License-Identifier: Apache-2.0 */
import { App } from "./App";

/** Airflow props (dagId, ...) are not used: this page is a navigation entry, not tied to a Dag. */
export interface PluginComponentProps {
  [key: string]: unknown;
}

// eslint-disable-next-line @typescript-eslint/no-unused-vars -- the signature Airflow calls the component with
const PluginComponent = (_props: PluginComponentProps) => <App />;

export default PluginComponent;
