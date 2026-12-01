import { copyFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";

const source = join("node_modules", "@fontsource-variable", "manrope");
const destination = join("static", "fonts");
mkdirSync(destination, { recursive: true });
copyFileSync(join(source, "files", "manrope-latin-wght-normal.woff2"), join(destination, "manrope-latin.woff2"));
copyFileSync(join(source, "LICENSE"), join(destination, "OFL-LICENSE.txt"));
console.log("Manrope font copied to static/fonts");
