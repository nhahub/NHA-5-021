import { execFileSync } from 'node:child_process';
import { copyFile, mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const examples = [
  'negative_correct.png', 'not_planet.png', 'planet.png',
  'satellite-2018.jpg', 'satellite-2019.jpg',
];

export async function copyExamples(source, output) {
  const target = join(output, 'examples');
  await mkdir(target, { recursive: true });
  await Promise.all(examples.map(name => copyFile(join(source, name), join(target, name))));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const frontend = fileURLToPath(new URL('../frontend/', import.meta.url));
  execFileSync(process.execPath, [join(frontend, 'node_modules/vite/bin/vite.js'), 'build'], {
    cwd: frontend,
    stdio: 'inherit',
  });
  await copyExamples(fileURLToPath(new URL('../AI/static/examples/', import.meta.url)), join(frontend, 'dist'));
}
