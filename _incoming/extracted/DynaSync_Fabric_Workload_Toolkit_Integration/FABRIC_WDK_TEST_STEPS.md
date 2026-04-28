# Test DynaSync inside Fabric with Workload Toolkit

## Prerequisites

- Fabric workspace where the test user is admin/member.
- Microsoft Fabric Workload Development Kit sample or Extensibility Toolkit installed.
- Local DevServer and DevGateway configured.
- App registration with redirect URI and delegated permissions for Dataverse, Fabric, and Azure Storage if using OAuth mode.

## Steps

1. Run `dynasync_engine/backend` on `http://127.0.0.1:8000`.
2. Confirm `http://127.0.0.1:8000/docs` opens.
3. Copy `workload_toolkit_overlay/Frontend/src/dynasync` into the Workload sample frontend.
4. Copy manifest templates from `workload_toolkit_overlay/Frontend/Package`.
5. In the Workload sample frontend action/router, map `open.DynaSyncEditor` to `DynaSyncWorkloadHost`.
6. Start the Workload sample frontend dev server.
7. Start DevGateway and register the local workload instance.
8. Open Fabric workspace and create a new `DynaSync CDC Sync` item.
9. Use OAuth or Service Principal mode.
10. Select Dataverse table `account`, choose workspace/lakehouse, and start sync.
11. Validate Files and Tables in the created Lakehouse.

## Validation SQL

```sql
SELECT TOP 50
    accountid,
    name,
    telephone1,
    address1_city,
    modifiedon,
    createdon
FROM account
ORDER BY modifiedon DESC;
```
