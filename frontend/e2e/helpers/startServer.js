import { createServer } from 'vite';

export default async function startServer(config, cacheDir = 'playwright/.cache/vite') {
  const { hostname, port } = new URL(config.projects[0].use.baseURL);
  process.env.VITE_API_BASE_URL = '/api';
  // Keeping Vite in the runner lets teardown close its listener directly on Windows.
  const vite = await createServer({
    cacheDir,
    server: { host: hostname, port: Number(port), strictPort: true, watch: null, hmr: false },
  });
  try {
    await vite.listen();
  } catch (error) {
    await vite.close();
    throw error;
  }
  return () => vite.close();
}
