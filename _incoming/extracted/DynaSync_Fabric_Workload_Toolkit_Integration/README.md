# DynaSync Fabric Workload Toolkit Integration Kit

This package contains the current DynaSync CDC engine plus a Fabric Workload Toolkit overlay to start testing the app inside Microsoft Fabric.

## Included

- `dynasync_engine/` — current React + FastAPI implementation that connects Dataverse to Fabric Lakehouse Bronze tables.
- `workload_toolkit_overlay/Frontend/` — DynaSync editor component plus Product/Item manifest templates for a Fabric workload shell.
- `workload_toolkit_overlay/BackendBridge/` — bridge notes/stub to call FastAPI from the workload backend.
- `workload_toolkit_overlay/scripts/` — helper scripts for local testing and copying the overlay into the Microsoft sample.

## Important

This is an integration kit, not a Microsoft-signed final workload package. You still need the official Microsoft Fabric Workload Development Kit sample/Extensibility Toolkit and DevGateway for local Fabric testing.

## Test order

1. Validate DynaSync standalone engine works.
2. Start the official Fabric Workload sample frontend/devserver and DevGateway.
3. Copy the DynaSync overlay into the sample.
4. Wire `DynaSyncWorkloadHost` into the sample item editor route/action.
5. Open Fabric workspace and create the `DynaSync CDC Sync` item.

## Start DynaSync CDC backend

```powershell
cd workload_toolkit_overlay/scripts
.\start-dynasync-backend.ps1
```

## Optional standalone frontend test

```powershell
cd workload_toolkit_overlay/scripts
.\start-standalone-frontend.ps1
```

## Copy overlay into the Microsoft WDK sample

```powershell
cd workload_toolkit_overlay/scripts
.\copy-overlay-to-wdk-sample.ps1 -WdkSampleRoot "C:\path\to\Microsoft-Fabric-workload-development-sample"
```

Then wire the sample route/action to render:

```tsx
import DynaSyncWorkloadHost from "./dynasync/DynaSyncWorkloadHost";
```

## Current CDC behavior

- Initial sync: Dataverse `account` table -> OneLake CSV -> Fabric Lakehouse table using Load Table API Overwrite.
- Automatic polling: uses Dataverse delta link; if changes are detected, re-extracts the full table and overwrites Bronze table for stable test behavior.
- Future production step: replace refresh-overwrite with incremental staging + Delta MERGE.
