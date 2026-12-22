import type { ProjectFileItem, ScriptType } from "../services/apiClient";

export interface RobloxTreeFolder {
  kind: "folder";
  key: string;
  name: string;
  service: string;
  children: RobloxTreeNode[];
  fileCount: number;
}

export interface RobloxTreeFile {
  kind: "file";
  key: string;
  name: string;
  service: string;
  file: ProjectFileItem;
}

export type RobloxTreeNode = RobloxTreeFolder | RobloxTreeFile;

const SERVICE_ORDER = [
  "ReplicatedStorage",
  "ServerScriptService",
  "ServerStorage",
  "StarterPlayer",
  "StarterGui",
  "Workspace",
  "Lighting",
  "SoundService",
  "docs",
];

function serviceRank(name: string): number {
  const idx = SERVICE_ORDER.indexOf(name);
  return idx === -1 ? SERVICE_ORDER.length : idx;
}

export function scriptTypeBadge(scriptType: ScriptType): string {
  switch (scriptType) {
    case "Script":
      return "S";
    case "LocalScript":
      return "LS";
    case "ModuleScript":
      return "MS";
    case "Markdown":
      return "MD";
    case "JSON":
      return "JS";
  }
}

export function buildRobloxExplorerTree(files: ProjectFileItem[]): RobloxTreeNode[] {
  interface MutableFolder {
    kind: "folder";
    key: string;
    name: string;
    service: string;
    folders: Map<string, MutableFolder>;
    files: RobloxTreeFile[];
  }

  const root = new Map<string, MutableFolder>();
  const rootFiles: RobloxTreeFile[] = [];

  for (const file of files) {
    const parts = file.path.split("/").filter(Boolean);
    if (parts.length === 0) continue;
    if (parts.length === 1) {
      rootFiles.push({
        kind: "file",
        key: file.path,
        name: parts[0],
        service: file.service,
        file,
      });
      continue;
    }

    let currentMap = root;
    let currentKey = "";
    let currentFolder: MutableFolder | null = null;
    for (let i = 0; i < parts.length - 1; i += 1) {
      const segment = parts[i];
      currentKey = currentKey ? `${currentKey}/${segment}` : segment;
      let next = currentMap.get(segment);
      if (!next) {
        next = {
          kind: "folder",
          key: currentKey,
          name: segment,
          service: i === 0 ? segment : file.service,
          folders: new Map(),
          files: [],
        };
        currentMap.set(segment, next);
      }
      currentFolder = next;
      currentMap = next.folders;
    }

    if (currentFolder) {
      currentFolder.files.push({
        kind: "file",
        key: file.path,
        name: parts[parts.length - 1],
        service: file.service,
        file,
      });
    }
  }

  function finalize(folder: MutableFolder): RobloxTreeFolder {
    const childFolders = Array.from(folder.folders.values())
      .sort((a, b) => a.name.localeCompare(b.name))
      .map(finalize);
    const childFiles = folder.files.slice().sort((a, b) => a.name.localeCompare(b.name));
    const fileCount =
      childFiles.length + childFolders.reduce((sum, f) => sum + f.fileCount, 0);
    return {
      kind: "folder",
      key: folder.key,
      name: folder.name,
      service: folder.service,
      children: [...childFolders, ...childFiles],
      fileCount,
    };
  }

  const topFolders = Array.from(root.values())
    .sort((a, b) => {
      const rankDiff = serviceRank(a.name) - serviceRank(b.name);
      return rankDiff !== 0 ? rankDiff : a.name.localeCompare(b.name);
    })
    .map(finalize);

  const sortedRootFiles = rootFiles.slice().sort((a, b) => a.name.localeCompare(b.name));
  return [...topFolders, ...sortedRootFiles];
}

export function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
