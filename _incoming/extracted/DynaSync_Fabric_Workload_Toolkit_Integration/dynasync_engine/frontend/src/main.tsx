import React, { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  PublicClientApplication,
  AccountInfo,
  AuthenticationResult,
} from "@azure/msal-browser";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  Cloud,
  Database,
  KeyRound,
  Layers3,
  LockKeyhole,
  LogOut,
  PlayCircle,
  RefreshCw,
  Rocket,
  Search,
  ShieldCheck,
  Sparkles,
  Table2,
} from "lucide-react";
import { api, Entity, Job, Workspace } from "./lib/api";
import "./styles.css";

type AuthMode = "oauth" | "service_principal";

type FormState = {
  authMode: AuthMode;
  tenantId: string;
  clientId: string;
  clientSecret: string;
  environmentUrl: string;
  tables: string[];
  workspaceId: string;
  workspaceName: string;
  bronzeLakehouseName: string;
  createSilverLakehouse: boolean;
  silverLakehouseName: string;
  createGoldLakehouse: boolean;
  goldLakehouseName: string;
  pollingEnabled: boolean;
};

type TokenSet = {
  dataverse?: string;
  fabric?: string;
  storage?: string;
};

const STEPS = ["Auth", "D365", "Tables", "Fabric", "Review", "Sync"];

const initial: FormState = {
  authMode: (localStorage.getItem("dynasync_auth_mode") as AuthMode) || "oauth",
  tenantId:
    localStorage.getItem("dynasync_tenant_id") ||
    import.meta.env.VITE_AZURE_TENANT_ID ||
    "",
  clientId:
    localStorage.getItem("dynasync_client_id") ||
    import.meta.env.VITE_AZURE_CLIENT_ID ||
    "",
  clientSecret: "",
  environmentUrl:
    localStorage.getItem("dynasync_env_url") ||
    "https://org3cb55d36.crm.dynamics.com",
  tables: [],
  workspaceId: "",
  workspaceName: "",
  bronzeLakehouseName: "bronze_d365",
  createSilverLakehouse: false,
  silverLakehouseName: "silver_d365",
  createGoldLakehouse: false,
  goldLakehouseName: "gold_d365",
  pollingEnabled: false,
};

function cleanUrl(url: string) {
  return url.trim().replace(/\/$/, "");
}

function mask(value: string, keep = 6) {
  if (!value) return "not set";
  if (value.length <= keep * 2) return value;
  return `${value.slice(0, keep)}…${value.slice(-keep)}`;
}

function StepPill({ index, active, done, label }: { index: number; active: boolean; done: boolean; label: string }) {
  return (
    <div className={`stepPill ${active ? "active" : ""} ${done ? "done" : ""}`}>
      <div className="stepDot">{done ? <Check size={16} /> : index + 1}</div>
      <span>{label}</span>
    </div>
  );
}

function CardHeader({
  eyebrow,
  title,
  description,
  icon,
  onBack,
}: {
  eyebrow: string;
  title: string;
  description?: string;
  icon: React.ReactNode;
  onBack?: () => void;
}) {
  return (
    <div className="cardHeader">
      <div className="cardTitleRow">
        {onBack && (
          <button className="iconButton" onClick={onBack} aria-label="Back">
            <ArrowLeft size={20} />
          </button>
        )}
        <div className="cardIcon">{icon}</div>
        <div>
          <div className="eyebrow">{eyebrow}</div>
          <h2>{title}</h2>
        </div>
      </div>
      {description && <p className="lead">{description}</p>}
    </div>
  );
}

function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  );
}

function FooterNav({
  onBack,
  onNext,
  nextLabel,
  nextDisabled,
  loading,
}: {
  onBack?: () => void;
  onNext?: () => void;
  nextLabel?: string;
  nextDisabled?: boolean;
  loading?: boolean;
}) {
  return (
    <div className="wizardFooter">
      {onBack ? (
        <button className="button secondary" onClick={onBack}>
          <ArrowLeft size={18} /> Back
        </button>
      ) : (
        <span />
      )}
      {onNext && (
        <button className="button primary" onClick={onNext} disabled={nextDisabled || loading}>
          {loading ? <RefreshCw className="spin" size={18} /> : null}
          {loading ? "Working..." : nextLabel || "Next"}
          {!loading && <ArrowRight size={18} />}
        </button>
      )}
    </div>
  );
}

function SummaryItem({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="summaryItem">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function App() {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState<FormState>(initial);
  const [entities, setEntities] = useState<Entity[]>([]);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(false);
  const [account, setAccount] = useState<AccountInfo | null>(null);
  const [tokens, setTokens] = useState<TokenSet>({});
  const msalRef = useRef<PublicClientApplication | null>(null);

  const isOAuth = form.authMode === "oauth";
  const isServicePrincipal = form.authMode === "service_principal";
  const authReady = isOAuth
    ? !!account
    : Boolean(form.tenantId && form.clientId && form.clientSecret);

  const filtered = useMemo(() => {
    const q = search.toLowerCase().trim();
    return entities
      .filter(
        (e) =>
          !q ||
          e.logical_name.toLowerCase().includes(q) ||
          (e.display_name || "").toLowerCase().includes(q),
      )
      .slice(0, 200);
  }, [entities, search]);

  const selectedEntityCards = useMemo(
    () => entities.filter((e) => form.tables.includes(e.logical_name)),
    [entities, form.tables],
  );

  const update = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((f) => ({ ...f, [key]: value }));

  function resetMsal() {
    msalRef.current = null;
    setAccount(null);
    setTokens({});
  }

  function goBack() {
    setError(null);
    setStep((s) => Math.max(0, s - 1));
  }

  function goHome() {
    setError(null);
    setJob(null);
    setStep(0);
  }

  async function getMsal(): Promise<PublicClientApplication> {
    if (!form.tenantId || !form.clientId) {
      throw new Error("Tenant ID and Public SPA Client ID are required before signing in.");
    }

    if (!msalRef.current) {
      msalRef.current = new PublicClientApplication({
        auth: {
          clientId: form.clientId.trim(),
          authority: `https://login.microsoftonline.com/${form.tenantId.trim()}`,
          redirectUri: import.meta.env.VITE_REDIRECT_URI || window.location.origin,
        },
        cache: { cacheLocation: "sessionStorage" },
      });
      await msalRef.current.initialize();
    }

    return msalRef.current;
  }

  async function signIn() {
    setError(null);
    setLoading(true);

    try {
      localStorage.setItem("dynasync_auth_mode", form.authMode);
      localStorage.setItem("dynasync_tenant_id", form.tenantId.trim());
      localStorage.setItem("dynasync_client_id", form.clientId.trim());

      const msal = await getMsal();
      const res = await msal.loginPopup({ scopes: ["openid", "profile", "offline_access"] });
      setAccount(res.account);
      setStep(1);
    } catch (e: any) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  }

  function continueWithServicePrincipal() {
    setError(null);

    if (!form.tenantId || !form.clientId || !form.clientSecret) {
      setError("Tenant ID, Client ID, and Client Secret are required for Service Principal mode.");
      return;
    }

    localStorage.setItem("dynasync_auth_mode", form.authMode);
    localStorage.setItem("dynasync_tenant_id", form.tenantId.trim());
    localStorage.setItem("dynasync_client_id", form.clientId.trim());
    setTokens({});
    setAccount(null);
    setStep(1);
  }

  async function signOut() {
    if (account) {
      const msal = await getMsal();
      await msal.logoutPopup({ account });
    }
    resetMsal();
    setStep(0);
  }

  async function acquire(scopes: string[]): Promise<AuthenticationResult> {
    if (!account) throw new Error("Please sign in with Microsoft first.");
    const msal = await getMsal();

    try {
      return await msal.acquireTokenSilent({ account, scopes });
    } catch {
      return await msal.acquireTokenPopup({ account, scopes });
    }
  }

  async function getDataverseToken() {
    if (isServicePrincipal) return undefined;
    const env = cleanUrl(form.environmentUrl);
    const result = await acquire([`${env}/user_impersonation`]);
    setTokens((t) => ({ ...t, dataverse: result.accessToken }));
    return result.accessToken;
  }

  async function getFabricToken() {
    if (isServicePrincipal) return undefined;
    const result = await acquire([
      "https://api.fabric.microsoft.com/Workspace.ReadWrite.All",
      "https://api.fabric.microsoft.com/Item.ReadWrite.All",
      "https://api.fabric.microsoft.com/Lakehouse.ReadWrite.All",
    ]);
    setTokens((t) => ({ ...t, fabric: result.accessToken }));
    return result.accessToken;
  }

  async function getStorageToken() {
    if (isServicePrincipal) return undefined;
    const result = await acquire(["https://storage.azure.com/user_impersonation"]);
    setTokens((t) => ({ ...t, storage: result.accessToken }));
    return result.accessToken;
  }

  function headers(extra?: Partial<TokenSet>) {
    const h: Record<string, string> = { "X-Auth-Mode": form.authMode };

    if (isServicePrincipal) {
      h["X-Tenant-Id"] = form.tenantId.trim();
      h["X-Client-Id"] = form.clientId.trim();
      h["X-Client-Secret"] = form.clientSecret;
      return h;
    }

    const merged = { ...tokens, ...extra };
    if (merged.dataverse) h["X-Dataverse-Token"] = merged.dataverse;
    if (merged.fabric) h["X-Fabric-Token"] = merged.fabric;
    if (merged.storage) h["X-Storage-Token"] = merged.storage;
    return h;
  }

  async function loadTables() {
    setError(null);
    setLoading(true);

    try {
      if (!authReady) throw new Error("Complete authentication first.");

      localStorage.setItem("dynasync_env_url", cleanUrl(form.environmentUrl));
      const dvToken = await getDataverseToken();
      const res = await api<{ mode: string; is_mock: boolean; auth: string; entities: Entity[] }>(
        `/api/d365/entities?environment_url=${encodeURIComponent(cleanUrl(form.environmentUrl))}`,
        { headers: headers({ dataverse: dvToken }) },
      );

      setEntities(res.entities);

      if (res.is_mock) {
        setError("Backend is in mock mode. Set DYNASYNC_EXECUTION_MODE=real in backend/.env to read real Dataverse tables.");
      }

      setStep(2);
    } catch (e: any) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  }

  async function loadWorkspaces() {
    setError(null);
    setLoading(true);

    try {
      const fabricToken = await getFabricToken();
      const res = await api<{ workspaces: Workspace[] }>("/api/fabric/workspaces", {
        headers: headers({ fabric: fabricToken }),
      });
      setWorkspaces(res.workspaces);
      setStep(3);
    } catch (e: any) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  }

  async function startJob() {
    setError(null);
    setLoading(true);

    try {
      let dvToken: string | undefined;
      let fabricToken: string | undefined;
      let storageToken: string | undefined;

      if (isOAuth) {
        [dvToken, fabricToken, storageToken] = await Promise.all([
          getDataverseToken(),
          getFabricToken(),
          getStorageToken(),
        ]);
      }

      const body = {
        environment_url: cleanUrl(form.environmentUrl),
        tables: form.tables,
        workspace_id: form.workspaceId,
        workspace_name: form.workspaceName,
        bronze_lakehouse_name: form.bronzeLakehouseName,
        create_silver_lakehouse: form.createSilverLakehouse,
        silver_lakehouse_name: form.silverLakehouseName,
        create_gold_lakehouse: form.createGoldLakehouse,
        gold_lakehouse_name: form.goldLakehouseName,
        polling_enabled: form.pollingEnabled,
        poll_interval_seconds: 120,
        batch_page_size: 5000,
      };

      const res = await api<{ job_id: string }>("/api/v1/sync-jobs", {
        method: "POST",
        body: JSON.stringify(body),
        headers: headers({ dataverse: dvToken, fabric: fabricToken, storage: storageToken }),
      });

      setJob({ job_id: res.job_id, status: "queued", progress: 0, payload: body, logs: [] });
      setStep(5);
    } catch (e: any) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!job?.job_id || ["completed", "failed", "cancelled"].includes(job.status)) return;

    const timer = window.setInterval(async () => {
      try {
        setJob(await api<Job>(`/api/v1/sync-jobs/${job.job_id}`));
      } catch (e: any) {
        setError(e.message || String(e));
      }
    }, 1500);

    return () => window.clearInterval(timer);
  }, [job?.job_id, job?.status]);

  function toggleTable(name: string) {
    update(
      "tables",
      form.tables.includes(name)
        ? form.tables.filter((t) => t !== name)
        : [...form.tables, name],
    );
  }

  return (
    <main>
      <section className="heroPanel">
        <div className="brandBlock">
          <div className="logoOrb"><Rocket size={42} /></div>
          <div>
            <div className="eyebrow">D365 → Custom CDC → Fabric</div>
            <h1>DynaSync</h1>
            <p className="heroCopy">Create Bronze tables in Fabric from Dataverse, then prepare the same flow for automatic incremental ingestion.</p>
          </div>
        </div>

        <div className="heroMeta">
          <SummaryItem label="Auth" value={form.authMode === "oauth" ? "OAuth" : "Service Principal"} />
          <SummaryItem label="Workspace" value={form.workspaceName || "Not selected"} />
          <SummaryItem label="Tables" value={form.tables.length || 0} />
        </div>
      </section>

      <section className="topBar">
        <div className="stepper">
          {STEPS.map((label, index) => (
            <StepPill
              key={label}
              index={index}
              label={label}
              active={step === index}
              done={index < step || (index === 5 && job?.status === "completed")}
            />
          ))}
        </div>

        <div className="authStatus">
          {isOAuth && account ? (
            <>
              <span className="statusPill success"><ShieldCheck size={14} /> {account.username}</span>
              <button className="ghostButton" onClick={signOut}><LogOut size={16} /> Sign out</button>
            </>
          ) : isServicePrincipal && step > 0 ? (
            <>
              <span className="statusPill info"><KeyRound size={14} /> SP {mask(form.clientId, 5)}</span>
              <button className="ghostButton" onClick={() => setStep(0)}>Change auth</button>
            </>
          ) : (
            <span className="statusPill muted"><LockKeyhole size={14} /> Not signed in</span>
          )}
        </div>
      </section>

      {error && (
        <div className="errorBanner">
          <AlertTriangle size={20} />
          <span>{error}</span>
        </div>
      )}

      {step === 0 && (
        <section className="card glassCard">
          <CardHeader
            eyebrow="Step 1"
            title="Choose authentication"
            icon={<ShieldCheck size={24} />}
            description="Use OAuth for interactive Microsoft sign-in, or Service Principal for admin/production-style runs. Client secrets are never stored in the browser."
          />

          <div className="authChoiceGrid">
            <button
              className={`authChoice ${isOAuth ? "selected" : ""}`}
              onClick={() => { update("authMode", "oauth"); resetMsal(); }}
            >
              <div className="choiceIcon"><ShieldCheck /></div>
              <strong>OAuth</strong>
              <span>Microsoft popup. Best for demos and interactive setup.</span>
            </button>

            <button
              className={`authChoice ${isServicePrincipal ? "selected" : ""}`}
              onClick={() => { update("authMode", "service_principal"); resetMsal(); }}
            >
              <div className="choiceIcon"><KeyRound /></div>
              <strong>Service Principal</strong>
              <span>Tenant, client ID and secret. Best for backend sync testing.</span>
            </button>
          </div>

          <div className="formGrid two">
            <Field label="Tenant ID">
              <input
                value={form.tenantId}
                onChange={(e) => update("tenantId", e.target.value)}
                placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
              />
            </Field>

            <Field label={isOAuth ? "Public SPA Client ID" : "Service Principal Client ID"}>
              <input
                value={form.clientId}
                onChange={(e) => update("clientId", e.target.value)}
                placeholder="Application / Client ID"
              />
            </Field>
          </div>

          {isServicePrincipal && (
            <Field label="Client Secret" hint="Use the secret value, not the secret ID. This is sent only to the backend for the run.">
              <input
                type="password"
                value={form.clientSecret}
                onChange={(e) => update("clientSecret", e.target.value)}
                placeholder="Secret VALUE"
                autoComplete="off"
              />
            </Field>
          )}

          <FooterNav
            onNext={isOAuth ? signIn : continueWithServicePrincipal}
            nextLabel={isOAuth ? "Sign in with Microsoft" : "Continue"}
            nextDisabled={
              isOAuth
                ? !form.tenantId || !form.clientId
                : !form.tenantId || !form.clientId || !form.clientSecret
            }
            loading={loading}
          />
        </section>
      )}

      {step === 1 && (
        <section className="card glassCard">
          <CardHeader
            eyebrow="Step 2"
            title="Connect D365 / Dataverse"
            icon={<Database size={24} />}
            onBack={goBack}
            description="Provide the Dataverse environment URL. DynaSync reads metadata and finds tables that support Change Tracking."
          />

          <Field label="Dataverse Environment URL">
            <input
              value={form.environmentUrl}
              onChange={(e) => update("environmentUrl", e.target.value)}
              placeholder="https://org.crm.dynamics.com"
            />
          </Field>

          <FooterNav
            onBack={goBack}
            onNext={loadTables}
            nextLabel="Load Dataverse Tables"
            nextDisabled={!form.environmentUrl}
            loading={loading}
          />
        </section>
      )}

      {step === 2 && (
        <section className="card glassCard">
          <CardHeader
            eyebrow="Step 3"
            title="Select Dataverse tables"
            icon={<Table2 size={24} />}
            onBack={goBack}
            description="Choose the tables to land into the Bronze Lakehouse. For the first validation, pick one table such as account."
          />

          <div className="searchBox">
            <Search size={20} />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search tables..." />
          </div>

          <div className="selectedChips">
            {form.tables.length ? (
              selectedEntityCards.map((e) => (
                <button key={e.logical_name} onClick={() => toggleTable(e.logical_name)}>
                  {e.logical_name} ×
                </button>
              ))
            ) : (
              <span>No tables selected yet.</span>
            )}
          </div>

          <div className="entityGrid">
            {filtered.map((e) => (
              <button
                key={e.logical_name}
                className={`entityCard ${form.tables.includes(e.logical_name) ? "selected" : ""} ${!e.track_changes ? "disabledLook" : ""}`}
                onClick={() => toggleTable(e.logical_name)}
              >
                <div className="entityTop">
                  <strong>{e.logical_name}</strong>
                  {form.tables.includes(e.logical_name) && <CheckCircle2 size={20} />}
                </div>
                <span>{e.display_name}</span>
                <small>{e.track_changes ? "Change Tracking enabled" : "Change Tracking OFF"}</small>
              </button>
            ))}
          </div>

          <FooterNav
            onBack={goBack}
            onNext={loadWorkspaces}
            nextLabel="Next: Fabric"
            nextDisabled={!form.tables.length}
            loading={loading}
          />
        </section>
      )}

      {step === 3 && (
        <section className="card glassCard">
          <CardHeader
            eyebrow="Step 4"
            title="Fabric Bronze landing layer"
            icon={<Cloud size={24} />}
            onBack={goBack}
            description="Select the Fabric workspace and the Bronze Lakehouse name. Silver and Gold can stay unchecked until Bronze is validated."
          />

          <div className="formGrid two">
            <Field label="Fabric workspace">
              <select
                value={form.workspaceId}
                onChange={(e) => {
                  const w = workspaces.find((x) => x.id === e.target.value);
                  update("workspaceId", e.target.value);
                  update("workspaceName", w?.display_name || "");
                }}
              >
                <option value="">Choose workspace...</option>
                {workspaces.map((w) => (
                  <option key={w.id} value={w.id}>{w.display_name}</option>
                ))}
              </select>
            </Field>

            <Field label="Bronze Lakehouse name">
              <input
                value={form.bronzeLakehouseName}
                onChange={(e) => update("bronzeLakehouseName", e.target.value)}
              />
            </Field>
          </div>

          <div className="layerOptions">
            <label className="modernCheck">
              <input
                type="checkbox"
                checked={form.createSilverLakehouse}
                onChange={(e) => update("createSilverLakehouse", e.target.checked)}
              />
              <span><Layers3 size={18} /> Create Silver Lakehouse later</span>
            </label>

            {form.createSilverLakehouse && (
              <input value={form.silverLakehouseName} onChange={(e) => update("silverLakehouseName", e.target.value)} />
            )}

            <label className="modernCheck">
              <input
                type="checkbox"
                checked={form.createGoldLakehouse}
                onChange={(e) => update("createGoldLakehouse", e.target.checked)}
              />
              <span><Sparkles size={18} /> Create Gold Lakehouse later</span>
            </label>

            {form.createGoldLakehouse && (
              <input value={form.goldLakehouseName} onChange={(e) => update("goldLakehouseName", e.target.value)} />
            )}

            <label className="modernCheck">
              <input
                type="checkbox"
                checked={form.pollingEnabled}
                onChange={(e) => update("pollingEnabled", e.target.checked)}
              />
              <span><RefreshCw size={18} /> Run one delta sync after initial load</span>
            </label>
          </div>

          <FooterNav
            onBack={goBack}
            onNext={() => setStep(4)}
            nextLabel="Review"
            nextDisabled={!form.workspaceId || !form.bronzeLakehouseName}
          />
        </section>
      )}

      {step === 4 && (
        <section className="card glassCard">
          <CardHeader
            eyebrow="Step 5"
            title="Review & create Bronze tables"
            icon={<PlayCircle size={24} />}
            onBack={goBack}
            description="This creates or reuses the Bronze Lakehouse, extracts selected Dataverse tables, writes the batches to OneLake, and loads the Fabric table."
          />

          <div className="reviewGrid">
            <SummaryItem label="Auth mode" value={form.authMode === "oauth" ? "OAuth" : "Service Principal"} />
            <SummaryItem label="Dataverse" value={cleanUrl(form.environmentUrl)} />
            <SummaryItem label="Workspace" value={form.workspaceName || form.workspaceId} />
            <SummaryItem label="Bronze" value={form.bronzeLakehouseName} />
            <SummaryItem label="Tables" value={form.tables.join(", ")} />
            <SummaryItem label="Silver / Gold" value={`${form.createSilverLakehouse ? "Silver" : "No Silver"} · ${form.createGoldLakehouse ? "Gold" : "No Gold"}`} />
          </div>

          <pre className="previewBlock">
            {JSON.stringify(
              {
                authMode: form.authMode,
                tenantId: "configured",
                clientId: "configured",
                clientSecret: form.clientSecret ? "*** backend only ***" : undefined,
                environmentUrl: cleanUrl(form.environmentUrl),
                tables: form.tables,
                workspaceName: form.workspaceName,
                bronzeLakehouseName: form.bronzeLakehouseName,
                createSilverLakehouse: form.createSilverLakehouse,
                createGoldLakehouse: form.createGoldLakehouse,
                pollingEnabled: form.pollingEnabled,
              },
              null,
              2,
            )}
          </pre>

          <FooterNav
            onBack={goBack}
            onNext={startJob}
            nextLabel="Create Bronze Tables"
            loading={loading}
          />
        </section>
      )}

      {step === 5 && (
        <section className="card glassCard">
          <CardHeader
            eyebrow="Step 6"
            title="Sync job"
            icon={job?.status === "completed" ? <CheckCircle2 size={24} /> : <RefreshCw size={24} />}
            onBack={() => setStep(4)}
            description="Watch the backend job create Fabric assets and load Bronze tables."
          />

          <div className="jobHero">
            <div>
              <span className={`statusPill ${job?.status === "completed" ? "success" : job?.status === "failed" ? "danger" : "info"}`}>
                {job?.status || "queued"}
              </span>
              <h3>{job?.current_step || "Waiting for backend"}</h3>
              <p>Job: {job?.job_id}</p>
            </div>
            <div className="progressRing">{job?.progress || 0}%</div>
          </div>

          <div className="progressBar"><span style={{ width: `${job?.progress || 0}%` }} /></div>

          {job?.error && (
            <div className="errorBanner compact">
              <AlertTriangle size={18} />
              <span>{job.error}</span>
            </div>
          )}

          <pre className="logsBlock">
            {job?.logs
              ?.map((l) => `[${l.level}] ${l.message}${l.data ? "\n" + JSON.stringify(l.data, null, 2) : ""}`)
              .join("\n\n")}
          </pre>

          {job?.result && <pre className="previewBlock">{JSON.stringify(job.result, null, 2)}</pre>}

          <div className="wizardFooter">
            <button className="button secondary" onClick={() => setStep(4)}><ArrowLeft size={18} /> Back to review</button>
            <button className="button ghost" onClick={goHome}>Start new sync</button>
          </div>
        </section>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
