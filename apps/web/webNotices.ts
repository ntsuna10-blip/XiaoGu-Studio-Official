import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { checkBrandAssets } from "./brandAssets.ts";
import type { Plugin } from "vite";

function packageNotice(dir: string, root: string) {
  const read = (file: string) => readFileSync(join(dir, file), "utf8").trim();
  const { name, version } = JSON.parse(read("package.json"));
  if (name === "@lobehub/icons-static-svg" && version === "1.102.0") {
    const iconLicense = readFileSync(
      join(root, "apps/web/src/assets/provider-logos/LobeHub-LICENSE.txt"),
      "utf8",
    ).trim();
    if (!iconLicense.includes("Copyright (c) 2023 LobeHub"))
      throw new Error("Missing LobeHub attribution");
    return `${name} ${version}\n\n${iconLicense}`;
  }
  const files = readdirSync(dir).filter((file) =>
    /^(licen[sc]e|notice)(\.(md|txt))?$/i.test(file),
  );
  const text = files.some((file) => /^licen/i.test(file))
    ? files.sort().map(read).join("\n\n")
    : read("README.md")
        .split(/^## License\s*$/im)[1]
        ?.trim();
  if (!text) throw new Error(`Missing license text for ${name}`);
  return `${name} ${version}\n\n${text}`;
}

export function webNotices(root: string): Plugin {
  return {
    name: "opendirector-web-notices",
    apply: "build",
    buildStart() {
      checkBrandAssets(root);
    },
    generateBundle(_, bundle) {
      const packages = new Set<string>();
      for (const chunk of Object.values(bundle)) {
        if (chunk.type !== "chunk") continue;
        for (const id of Object.keys(chunk.modules)) {
          const path = id.replaceAll("\\", "/").replace(/^\0/, "");
          const marker = "/node_modules/";
          const prefix = path.lastIndexOf(marker);
          if (prefix < 0) continue;
          const name = path
            .slice(prefix + marker.length)
            .match(/^(?:@[^/]+\/)?[^/]+/)?.[0];
          if (name) packages.add(path.slice(0, prefix + marker.length) + name);
        }
      }
      const notices = [...packages]
        .map((dir) => packageNotice(dir, root))
        .sort();
      if (!notices.length) throw new Error("No bundled package notices found");

      // The AAC package includes a separately licensed FFmpeg WASM binary.
      // Preserve its upstream licence files verbatim and use the existing pinned source manifest.
      const aac = [...packages].find((dir) => dir.endsWith("/@mediabunny/aac-encoder"));
      if (aac) {
        const { version } = JSON.parse(readFileSync(join(aac, "package.json"), "utf8"));
        const { mediabunny } = JSON.parse(
          readFileSync(join(root, "apps/desktop/installer/sources.json"), "utf8"),
        );
        if (version !== mediabunny.version ||
            !/^[a-f0-9]{64}$/.test(mediabunny.wasmSha256) ||
            !mediabunny.components.some((item: { name: string; ref: string }) =>
              item.name === "FFmpeg-aac-wasm" && item.ref === mediabunny.embeddedWasmFfmpegRef))
          throw new Error("AAC WASM corresponding source pins do not match the bundled encoder");
        const licenceDir = "licenses/FFmpeg-aac-wasm";
        for (const file of ["LICENSE.md", "COPYING.LGPLv2.1"]) {
          const source = readFileSync(join(aac, "licenses/ffmpeg", file));
          if (!source.byteLength) throw new Error(`Empty AAC WASM licence: ${file}`);
          this.emitFile({ type: "asset", fileName: `${licenceDir}/${file}`, source });
        }
        const sourceRevisions = [
          `FFmpeg AAC WebAssembly (${mediabunny.embeddedWasmLicense})`,
          `mediabunny ${mediabunny.coreVersion}; @mediabunny/aac-encoder ${version}`,
          `Embedded WASM SHA-256: ${mediabunny.wasmSha256}`,
          "Exact source revisions:",
          ...mediabunny.components.map((item: { name: string; url: string; ref: string }) =>
            `${item.name}: ${item.url} @ ${item.ref}`),
          "These references identify the source. They are not a substitute for providing",
          "the corresponding source and applicable build materials when distributing this binary.",
          "",
        ].join("\n");
        this.emitFile({ type: "asset", fileName: `${licenceDir}/SOURCE-REVISIONS.txt`, source: sourceRevisions });
        notices.push(`FFmpeg AAC WebAssembly — separate licence and source information:\n${licenceDir}/LICENSE.md\n${licenceDir}/COPYING.LGPLv2.1\n${licenceDir}/SOURCE-REVISIONS.txt`);
      }

      for (const fileName of ["LICENSE", "LICENSES/Apache-2.0.txt", "LICENSE-EXCEPTIONS.md", "NOTICE"]) {
        const source = readFileSync(join(root, fileName), "utf8");
        if (!source.trim()) throw new Error(`Empty ${fileName}`);
        this.emitFile({ type: "asset", fileName, source });
      }
      this.emitFile({
        type: "asset",
        fileName: "THIRD_PARTY_LICENSES.txt",
        source: notices.join("\n\n") + "\n",
      });
    },
  };
}
