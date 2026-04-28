import { bootstrap } from '@ms-fabric/workload-client';
import './i18n';

function printFormattedAADErrorMessage(hashMessage: string): void {
    const hashString = hashMessage.slice(1);

    // Decode URL encoding and parse key-value pairs
    const searchParams = new URLSearchParams(hashString);
    const formattedMessage: Record<string, string> = {};

    searchParams.forEach((value, key) => {
        formattedMessage[key] = decodeURIComponent(value);
    });

    // Print formatted message
    document.documentElement.innerHTML = "There was a problem with the consent, open browser debug console for more details";
    for (const key in formattedMessage) {
        if (Object.prototype.hasOwnProperty.call(formattedMessage, key)) {
            console.error(`${key}: ${formattedMessage[key]}`);
        }
    }
}

/** 
 * This is used for authentication API as a redirect URI.
 * Delete this code if you do not plan on using authentication API.
 * You can change the redirectUriPath to whatever suits you.
 */
const redirectUriPath = '/close';
const url = new URL(window.location.href);
if (url.pathname?.startsWith(redirectUriPath)) {
    // Handle errors, Please refer to https://learn.microsoft.com/en-us/entra/identity-platform/reference-error-codes
    if (url?.hash?.includes("error")) {
        // Handle missing service principal error
        if (url.hash.includes("AADSTS650052")) {
            printFormattedAADErrorMessage(url?.hash);
            // handle user declined the consent error
        } else if (url.hash.includes("AADSTS65004")) {
            printFormattedAADErrorMessage(url?.hash);
        } else {
            window.close();
        }
    } else {
        // close the window in case there are no errors
        window.close();
    }
    // IMPORTANT: Stop execution here - don't continue to bootstrap
    // The window.close() may not work immediately, so we prevent further execution
    throw new Error('Redirect URI handler - stopping execution after close attempt');
}

console.log('****Runtime: Environment Variables****');
console.log('process.env.WORKLOAD_NAME: ' + process.env.WORKLOAD_NAME);
console.log('**************************************');

function renderBootstrapError(errorMessage: string, stack?: string) {
    const friendlyMessage = `This workload must be launched from the Fabric host or DevGateway. Direct browser access is not supported.`;
    document.documentElement.innerHTML = `
        <div style="font-family: Segoe UI, Arial, sans-serif; min-height: 100vh; display: flex; align-items: center; justify-content: center; background: #111; color: #fff; padding: 32px;">
            <div style="max-width: 760px; width: 100%; background: #1c1c1c; border-radius: 16px; box-shadow: 0 24px 48px rgba(0,0,0,.35); padding: 32px;">
                <h1 style="margin-top: 0; color: #f04848;">Fabric Workload Host Required</h1>
                <p style="font-size: 16px; line-height: 1.6;">${friendlyMessage}</p>
                <ol style="font-size: 15px; line-height: 1.7;">
                    <li>Start the frontend dev server: <code>pwsh ./scripts/Run/StartDevServer.ps1</code></li>
                    <li>Start the Fabric DevGateway: <code>pwsh ./scripts/Run/StartDevGateway.ps1</code></li>
                    <li>Open the workload in Fabric: <code>https://app.fabric.microsoft.com/workloadhub/detail/${process.env.WORKLOAD_NAME}.Product?experience=fabric-developer</code></li>
                    <li>Launch the <strong>DynaSync CDC Sync</strong> item editor from Fabric.</li>
                </ol>
                <p style="font-size: 14px; color: #aaa;">Error: ${errorMessage}</p>
                ${stack ? `<pre style="background: #000; color: #f5f5f5; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 12px;">${stack}</pre>` : ''}
            </div>
        </div>
    `;
}

window.addEventListener('error', (event) => {
    const message = event.error?.message || event.message || 'Unknown runtime error';
    console.error('Unhandled error captured:', event.error || event.message);
    renderBootstrapError(message, event.error?.stack);
    event.preventDefault();
});

window.addEventListener('unhandledrejection', (event) => {
    const message = event.reason?.message || String(event.reason || 'Unhandled promise rejection');
    console.error('Unhandled promise rejection captured:', event.reason);
    renderBootstrapError(message, event.reason?.stack);
    event.preventDefault();
});

console.log('🚀 Starting bootstrap process...');
try {
    bootstrap({
        initializeWorker: (params) => {
            console.log('👷 Initializing worker with params:', params);
            return import('./index.worker').then(({ initialize }) => {
                return initialize(params);
            });
        },
        initializeUI: (params) => {
            console.log('🎨 Initializing UI with params:', params);
            return import('./index.ui').then(({ initialize }) => {
                return initialize(params);
            });
        },
    });
} catch (error: any) {
    console.error('❌ Workload bootstrap failed:', error);
    renderBootstrapError(error?.message ?? String(error), error?.stack);
}
