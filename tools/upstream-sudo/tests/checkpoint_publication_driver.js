// SPDX-License-Identifier: GPL-3.0-or-later
// Run the real orchestration factory against a local bare Git repository.
// Faults affect only these fake connector responses; no network tool is used.
const fs = require("node:fs");
const path = require("node:path");
const child = require("node:child_process");
const config = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const calls = [];
const notifications = [];
const git = (args, input, extraEnv = {}) => child.execFileSync(
  "git", ["-C", config.remote, ...args], {
    input, encoding: "utf8", stdio: ["pipe", "pipe", "pipe"],
    env: {...process.env, ...extraEnv},
  }).trim();
const result = value => ({structuredContent: {content: JSON.stringify(value)}});
const remoteCommit = sha => {
  const [actual, tree, parents] = git(["show", "-s", "--format=%H%n%T%n%P", sha]).split("\n");
  return {sha: actual, tree: {sha: tree}, parents: parents ? parents.split(" ").map(sha => ({sha})) : []};
};
let createdSha;
const tools = {
  exec_command: async ({cmd}) => {
    const run = child.spawnSync(cmd, {shell: "/bin/sh", encoding: "utf8", maxBuffer: 16 * 1024 * 1024});
    return {exit_code: run.status, output: run.stdout + run.stderr};
  },
  mcp__codex_apps__github_fetch: async ({url}) => {
    const base = "https://api.github.com/repos/" + config.repository + "/git/";
    if (!url.startsWith(base)) throw Error("Unexpected test destination");
    const resource = url.slice(base.length);
    calls.push({kind: "fetch", resource});
    try {
      if (resource.startsWith("ref/heads/")) {
        return result({object: {sha: git(["rev-parse", "refs/heads/" + decodeURIComponent(resource.slice(10))])}});
      }
      if (resource.startsWith("commits/")) {
        const commit = remoteCommit(resource.slice(8));
        if (config.fault === "parent-tree" && commit.sha === config.extraParent) commit.tree.sha = "0".repeat(40);
        if (commit.sha === createdSha) {
          if (config.fault === "reordered-readback") commit.parents = [commit.parents[0], ...commit.parents.slice(1).reverse()];
          if (config.fault === "missing-readback") commit.parents.pop();
          if (config.fault === "wrong-readback") commit.parents[1].sha = commit.parents[0].sha;
        }
        return result(commit);
      }
      if (resource.startsWith("trees/")) {
        const sha = resource.slice(6);
        if (config.fault === "missing-tree" && sha === config.extraTree) return {isError: true};
        if (git(["cat-file", "-t", sha]) !== "tree") throw Error("Expected tree");
        return result({sha, tree: []});
      }
      throw Error("Unknown test GitHub read");
    } catch (error) {
      return {isError: true};
    }
  },
  mcp__codex_apps__github_create_tree: async ({base_tree_sha, tree_elements}) => {
    const environment = {GIT_INDEX_FILE: path.join(config.directory, "driver-index")};
    git(["read-tree", base_tree_sha], undefined, environment);
    const records = [];
    let bytes = 0;
    for (const entry of tree_elements) {
      let sha = entry.sha;
      if (Object.hasOwn(entry, "content")) {
        bytes += Buffer.byteLength(entry.content, "utf8");
        sha = git(["hash-object", "-w", "--stdin"], entry.content);
      }
      records.push((sha === null ? "0 " + "0".repeat(40) : entry.mode + " " + entry.type + " " + sha) + "\t" + entry.path + "\0");
    }
    git(["update-index", "-z", "--index-info"], records.join(""), environment);
    const sha = git(["write-tree"], undefined, environment);
    calls.push({kind: "tree", sha, entries: tree_elements.length, content_bytes: bytes});
    return {structuredContent: {sha}};
  },
  mcp__codex_apps__github_create_commit: async ({message, parent_sha, additional_parent_shas = [], tree_sha}) => {
    const parents = [parent_sha, ...additional_parent_shas];
    createdSha = git(["commit-tree", tree_sha, ...parents.flatMap(sha => ["-p", sha])], message + "\n");
    calls.push({kind: "commit", sha: createdSha, parents});
    return {structuredContent: {sha: createdSha}};
  },
  mcp__codex_apps__github_update_ref: async ({branch_name, sha, expected_sha, force}) => {
    calls.push({kind: "ref", sha, expected_sha, force});
    if (config.fault === "update") return {isError: true};
    if (force !== false) throw Error("Unexpected forced update");
    git(["update-ref", "refs/heads/" + branch_name, sha, expected_sha]);
    return {structuredContent: {sha}};
  },
};
const source = fs.readFileSync(config.factory, "utf8");
const publish = new Function("tools", "store", "notify", source)(tools, () => {}, value => notifications.push(value));
publish(config).then(
  value => process.stdout.write(JSON.stringify({ok: true, value, calls, notifications}) + "\n"),
  error => process.stdout.write(JSON.stringify({ok: false, error: error.message, calls, notifications}) + "\n"),
);
