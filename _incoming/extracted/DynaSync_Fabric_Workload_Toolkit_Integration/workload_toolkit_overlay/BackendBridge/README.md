# DynaSync Backend Bridge for Fabric Workload Toolkit

For the first toolkit test, keep the FastAPI CDC engine in `dynasync_engine/backend`.
The Fabric workload backend can proxy item lifecycle/actions to this FastAPI service.

Local dev flow:

1. Start `dynasync_engine/backend` on `http://127.0.0.1:8000`.
2. Add a workload backend action/controller that forwards create/update/start-sync calls to FastAPI.
3. Store Fabric item metadata in the workload backend item definition, but use FastAPI for CDC execution.

This avoids rewriting all Dataverse/Fabric CDC code into .NET for the first Fabric iframe integration test.
