import { copyFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const source = join(root, 'node_modules', 'leaflet', 'dist');
const target = join(root, 'static', 'vendor', 'leaflet');
mkdirSync(join(target, 'images'), { recursive: true });
for (const name of ['leaflet.js', 'leaflet.css']) copyFileSync(join(source, name), join(target, name));
for (const name of ['marker-icon.png', 'marker-icon-2x.png', 'marker-shadow.png', 'layers.png', 'layers-2x.png']) {
  copyFileSync(join(source, 'images', name), join(target, 'images', name));
}
console.log('Leaflet assets copied to static/vendor/leaflet');
