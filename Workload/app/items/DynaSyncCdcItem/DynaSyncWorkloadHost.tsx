import React from "react";
import DynaSyncEditor from "./DynaSyncEditor";
import "./dynasync.css";

// Mount this component in your Fabric Workload item editor route/action.
// In the Microsoft sample, register this route/action in the workload frontend shell.
export default function DynaSyncWorkloadHost() {
  return <DynaSyncEditor />;
}
