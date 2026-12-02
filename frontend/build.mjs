import { realpathSync } from "node:fs";
import { build } from "vite";

// Normalize the directory before Vite and esbuild resolve HTML entry points.
const root = realpathSync.native(process.cwd());
process.chdir(root);
await build({ root, configFile: false });
