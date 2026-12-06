import startServer from '../e2e/helpers/startServer.js';

export default async function startLiveServer(config) {
  const target = new URL(process.env.NVIP_LIVE_BACKEND ?? 'http://127.0.0.1:8000');
  if (target.protocol !== 'http:' || target.hostname !== '127.0.0.1' ||
      target.pathname !== '/' || target.username || target.password || target.search || target.hash) {
    throw new Error('NVIP_LIVE_BACKEND must be a loopback HTTP origin, such as http://127.0.0.1:8000.');
  }
  const health = await fetch(new URL('/api/health', target), {
    redirect: 'error', signal: AbortSignal.timeout(5000),
  }).catch((error) => { throw new Error('Start the local NVIP Python backend before running the live suite.', { cause: error }); });
  if (!health.ok || (await health.json()).status !== 'ok') throw new Error('The local NVIP health check did not return status ok.');
  process.env.API_PROXY_TARGET = target.origin;
  return startServer(config, 'playwright/.cache/live-vite');
}
