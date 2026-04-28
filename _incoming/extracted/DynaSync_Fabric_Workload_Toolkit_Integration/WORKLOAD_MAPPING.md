# DynaSync to Fabric Workload Mapping

| Standalone prototype | Fabric workload target |
|---|---|
| React wizard | Fabric item editor for `DynaSyncCdcItem` |
| FastAPI backend | Workload backend action proxy + CDC engine |
| SQLite job store | Workload item metadata + job/checkpoint store |
| OAuth/SP dropdown | Workload item editor auth section |
| Fabric workspace picker | Use current Fabric workspace context where possible |
| Bronze Lakehouse creation | Fabric item action invokes Lakehouse API |
| Auto polling loop | Production worker or workload backend service |

For the first Fabric iframe test, keep the CDC engine as FastAPI and use the Workload backend as a proxy.
