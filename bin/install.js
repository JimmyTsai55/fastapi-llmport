#!/usr/bin/env node
"use strict";

/**
 * Installer for the "fastapi-clean-llm" Claude Code skill.
 *
 * Copies the skill files into the user's Claude skills directory so Claude Code
 * can auto-discover them. Run via:
 *   npx github:JimmyTsai55/fastapi-clean-llm           # global install
 *   npx github:JimmyTsai55/fastapi-clean-llm --project # install into ./.claude/skills
 */

const fs = require("fs");
const os = require("os");
const path = require("path");

const SKILL_NAME = "fastapi-clean-llm";

// Files/dirs that are installer/repo machinery — never copied into the skill dir.
const EXCLUDE = new Set([
  "bin",
  "node_modules",
  "package.json",
  "package-lock.json",
  ".claude-plugin",
  ".git",
  ".github",
  ".gitignore",
  ".npmignore",
]);

function parseArgs(argv) {
  const args = { project: false, force: false, help: false };
  for (const a of argv) {
    if (a === "--project" || a === "-p") args.project = true;
    else if (a === "--force" || a === "-f") args.force = true;
    else if (a === "--help" || a === "-h") args.help = true;
  }
  return args;
}

function printHelp() {
  console.log(`
Install the "${SKILL_NAME}" Claude Code skill.

Usage:
  npx github:JimmyTsai55/${SKILL_NAME} [options]

Options:
  -p, --project   Install into ./.claude/skills (current project) instead of the
                  global ~/.claude/skills
  -f, --force     Overwrite an existing installation
  -h, --help      Show this help

After installing, restart Claude Code to load the skill.
`);
}

function targetDir(project) {
  const base = project
    ? path.join(process.cwd(), ".claude", "skills")
    : path.join(os.homedir(), ".claude", "skills");
  return path.join(base, SKILL_NAME);
}

function copyRecursive(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    if (EXCLUDE.has(entry.name)) continue;
    const s = path.join(src, entry.name);
    const d = path.join(dest, entry.name);
    if (entry.isDirectory()) copyRecursive(s, d);
    else fs.copyFileSync(s, d);
  }
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    printHelp();
    return;
  }

  // The package root is the parent of this bin/ directory.
  const srcRoot = path.join(__dirname, "..");

  // Sanity check: make sure we are copying an actual skill.
  if (!fs.existsSync(path.join(srcRoot, "SKILL.md"))) {
    console.error(`✗ Could not find SKILL.md next to the installer. Aborting.`);
    process.exit(1);
  }

  const dest = targetDir(args.project);

  if (fs.existsSync(dest) && !args.force) {
    console.error(
      `✗ "${dest}" already exists.\n  Re-run with --force to overwrite it.`
    );
    process.exit(1);
  }

  copyRecursive(srcRoot, dest);

  console.log(`✓ Installed "${SKILL_NAME}" to:\n    ${dest}`);
  console.log(`  Restart Claude Code to load the skill.`);
}

main();
