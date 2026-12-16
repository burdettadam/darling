//! Bounded caller of pinned upstream Composefs APIs for the Linux VM comparison.

use std::collections::HashSet;
use std::ffi::OsStr;
use std::fs::{self, File};
use std::os::fd::OwnedFd;
use std::os::unix::fs::{DirBuilderExt, MetadataExt};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Instant;

use anyhow::{Context, Result, bail, ensure};
use composefs::erofs::format::{FormatConfig, FormatVersion};
use composefs::fs::{HardlinkBehavior, ObjectStore, ReadFilesystemOpts, read_filesystem_with_opts};
use composefs::fsverity::{Algorithm, FsVerityHashValue, Sha256HashValue};
use composefs::repository::{IntegrityPolicy, RepositoryConfig, VerityState};
use rustix::fs::{AtFlags, CWD, FlockOperation, Mode, OFlags, flock, open, unlinkat};
use rustix::fs::{StatVfsMountFlags, fstatfs, fstatvfs};
use rustix::process::{getegid, geteuid, getgid, getuid};
use serde_json::{Value, json};

use composefs_probe::{Repo, REVISION, explicit_secure, inspect_file, mount, native_errno, open_repository, verified_image};
const MAX_INVENTORY_ENTRIES: usize = 4096;
// A complete installation has at most one distinct payload per entry.
const MAX_PROJECTION_OBJECTS: usize = 16384;

fn profile() -> Value {
    json!({
        "composefs_version": "0.10.1",
        "composefs_commit": REVISION,
        "composefs_optional_features": [],
        "target": "x86_64-unknown-linux-gnu",
        "image_format": "v1",
        "fsverity_algorithm": "fsverity-sha256-12",
        "fsverity_block_size": 4096,
        "integrity_policy": "explicit-enabled",
        "content_verity": "require",
        "hardlinks": "tracked",
        "pre_6_15": false,
        "rhel9": false,
        "erofs_source_fd_required": true,
        "proc_source_fallback": false,
        "production_activation": false,
    })
}

fn path_argument(value: &OsStr) -> Result<PathBuf> {
    let path = PathBuf::from(value);
    ensure!(path.is_absolute(), "path must be absolute: {}", path.display());
    Ok(path)
}

fn digest_argument(value: &OsStr) -> Result<Sha256HashValue> {
    let text = value.to_str().context("digest is not UTF-8")?;
    ensure!(text.len() == 64, "expected a 64-character fs-verity SHA-256 digest");
    Sha256HashValue::from_hex(text).context("parsing expected fs-verity digest")
}

fn image_path(repo_path: &Path, digest: &Sha256HashValue) -> PathBuf {
    repo_path.join("objects").join(digest.to_object_pathname())
}

fn external_objects(repo: &Repo, path: &Path, digest: &Sha256HashValue) -> Result<Vec<Value>> {
    let mut identifiers: Vec<_> = repo.objects_for_image(&digest.to_hex())?.into_iter().collect();
    identifiers.sort_by_key(|id| id.to_hex());
    identifiers.into_iter().map(|id| {
        let path = image_path(path, &id);
        let metadata = fs::symlink_metadata(&path)?;
        ensure!(metadata.is_file(), "payload object is not a regular file");
        // Metadata only: no external-payload FD is retained or opened here.
        Ok(json!({"digest": id.to_hex(), "path": path, "size": metadata.len()}))
    }).collect()
}

fn inventory(path: &Path) -> Result<Value> {
    let mut pending = vec![path.to_path_buf()];
    let mut seen = HashSet::new();
    let mut entries = 0_usize;
    let (mut logical, mut allocated, mut files) = (0_u64, 0_u64, 0_u64);
    while let Some(directory) = pending.pop() {
        for entry in fs::read_dir(directory)? {
            let entry = entry?;
            entries += 1;
            ensure!(entries <= MAX_INVENTORY_ENTRIES, "repository inventory exceeds investigation bound");
            let metadata = fs::symlink_metadata(entry.path())?;
            if metadata.is_dir() {
                pending.push(entry.path());
            } else if metadata.is_file() {
                files += 1;
                logical = logical.checked_add(metadata.len()).context("logical-byte counter overflow")?;
                if seen.insert((metadata.dev(), metadata.ino())) {
                    allocated = allocated.checked_add(metadata.blocks().checked_mul(512).context("block counter overflow")?)
                        .context("allocated-byte counter overflow")?;
                }
            }
        }
    }
    Ok(json!({"logical_bytes": logical, "allocated_bytes": allocated, "files": files, "unique_files": seen.len()}))
}

fn open_tree(tree: &Path) -> Result<OwnedFd> {
    ensure!(fs::symlink_metadata(tree)?.is_dir(), "projection root is not a directory");
    Ok(open(tree, OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC, Mode::empty())?)
}

async fn commit_tree(repo: Arc<Repo>, dirfd: OwnedFd, name: &str) -> Result<Sha256HashValue> {
    let store: Arc<dyn ObjectStore<Sha256HashValue>> = repo.clone();
    let opts = ReadFilesystemOpts {
        store: Some(store),
        semaphore: Some(Arc::new(tokio::sync::Semaphore::new(2))),
        hardlinks: HardlinkBehavior::Tracked,
    };
    // The original root metadata is preserved; no OCI/boot transformation runs.
    let tree = read_filesystem_with_opts(dirfd, PathBuf::from("."), opts).await?;
    let digest = tree.commit_image(&repo, Some(name)).context("committing V1 image through upstream")?;
    repo.sync()?;
    Ok(digest)
}

async fn import_tree(repo: Arc<Repo>, tree: &Path, name: &str, repo_path: &Path) -> Result<Value> {
    let start = Instant::now();
    let digest = commit_tree(repo.clone(), open_tree(tree)?, name).await?;
    let mut result = verified_image(&repo, &digest)?;
    result["ref"] = json!(name);
    result["object_path"] = json!(image_path(repo_path, &digest));
    result["objects"] = json!(external_objects(&repo, repo_path, &digest)?);
    result["build_elapsed_ms"] = json!(start.elapsed().as_millis());
    Ok(result)
}

fn new_repository(repo_path: &Path) -> Result<Arc<Repo>> {
    match fs::symlink_metadata(repo_path) {
        Ok(metadata) => {
            ensure!(metadata.is_dir(), "repository path is not a directory");
            ensure!(fs::read_dir(repo_path)?.next().is_none(), "build requires an empty repository");
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    let mut configuration = RepositoryConfig::new(Algorithm::SHA256);
    configuration.erofs_formats = FormatConfig::single(FormatVersion::V1);
    let (mut repo, created) = Repo::init_path(CWD, repo_path, configuration)?;
    ensure!(created, "repository was not newly initialized");
    explicit_secure(&mut repo)?;
    repo.set_write_concurrency(2);
    Ok(Arc::new(repo))
}

fn build(repo_path: &Path, a: &Path, b: &Path) -> Result<Value> {
    let repo = new_repository(repo_path)?;
    let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(2).build()?;
    let first = runtime.block_on(import_tree(repo.clone(), a, "a", repo_path))?;
    let after_a = inventory(repo_path)?;
    let second = runtime.block_on(import_tree(repo.clone(), b, "b", repo_path))?;
    let after_b = inventory(repo_path)?;
    Ok(json!({
        "profile": profile(), "repository": repo_path,
        "images": {"a": first, "b": second},
        "storage_after_a": after_a, "storage_after_b": after_b,
    }))
}

// This development export never selects a generation or mounts the result.
// Keep the two-image comparison's inventory and receipt limits independent.
fn import_projection(repo_path: &Path, tree: &Path) -> Result<Value> {
    ensure!(
        !getuid().is_root() && getuid() == geteuid() && getgid().as_raw() != 0 && getgid() == getegid(),
        "projection import requires ordinary user and group IDs"
    );
    let dir = open_tree(tree)?;
    let flags = StatVfsMountFlags::RDONLY | StatVfsMountFlags::NOSUID | StatVfsMountFlags::NODEV;
    // EROFS_SUPER_MAGIC_V1 from linux/magic.h. Import from this same descriptor.
    ensure!(
        fstatfs(&dir)?.f_type as u64 == 0xe0f5_e1e2 && fstatvfs(&dir)?.f_flag.contains(flags),
        "expected a read-only nosuid,nodev EROFS projection"
    );
    fs::DirBuilder::new().mode(0o700).create(repo_path)
        .context("creating a fresh projection repository")?;
    let digest = {
        let repo = new_repository(repo_path)?;
        let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(2).build()?;
        runtime.block_on(commit_tree(repo, dir, "projection"))?
    };
    // Reopen after the writer and its worker threads retire. Upstream checks
    // each object against the fs-verity digest referenced by the image.
    let repo = open_repository(repo_path)?;
    let image = verified_image(&repo, &digest)?;
    let objects = repo.objects_for_image(&digest.to_hex())?;
    ensure!(objects.len() <= MAX_PROJECTION_OBJECTS, "projection object bound exceeded");
    for id in &objects {
        repo.open_object(id)?;
    }
    Ok(json!({
        "profile": profile(), "image": image, "external_objects_verified": objects.len(),
        "development_untrusted": true, "selected": false, "guest_execution_qualified": false,
    }))
}

fn remove_ref(repo_path: &Path, name: &OsStr) -> Result<Value> {
    ensure!(name == "a" || name == "b", "only investigation refs a and b may be removed");
    let repo = open_repository(repo_path)?;
    let relative = Path::new("images/refs").join(name);
    let full = repo_path.join(&relative);
    ensure!(fs::symlink_metadata(&full)?.is_symlink(), "named ref is not a symlink");
    let target = fs::read_link(&full)?;
    // Upstream exposes repo_fd for low-level repository operations but has no
    // image-ref deletion API. Only these two documented named refs are removed;
    // registered images and all object retention remain upstream GC's concern.
    unlinkat(repo.repo_fd(), &relative, AtFlags::empty())?;
    repo.sync()?;
    Ok(json!({"ref": name.to_string_lossy(), "previous_target": target, "removed": true}))
}

fn garbage_collect(repo_path: &Path) -> Result<Value> {
    let repo = open_repository(repo_path)?;
    let result = repo.gc(&[])?;
    repo.sync()?;
    Ok(json!({
        "objects_removed": result.objects_removed, "objects_bytes": result.objects_bytes,
        "images_pruned": result.images_pruned, "streams_pruned": result.streams_pruned,
        "storage": inventory(repo_path)?,
    }))
}

fn object_lock(repo_path: &Path, digest: &Sha256HashValue) -> Result<Value> {
    let repo = open_repository(repo_path)?;
    let (fd, verified) = repo.open_digest(digest)?;
    ensure!(verified, "image lock observation requires verified image");
    let locked = match flock(&fd, FlockOperation::NonBlockingLockExclusive) {
        Ok(()) => { flock(&fd, FlockOperation::Unlock)?; false }
        Err(rustix::io::Errno::WOULDBLOCK) => true,
        Err(error) => return Err(error.into()),
    };
    Ok(json!({"digest": digest.to_hex(), "locked": locked}))
}

fn policy_downgrade(repo_path: &Path, digest: &Sha256HashValue) -> Result<Value> {
    let mut repo = open_repository(repo_path)?;
    let refusal = match repo.set_insecure() {
        Ok(_) => bail!("upstream accepted downgrade after explicit secure selection"),
        Err(error) => format!("{error:#}"),
    };
    ensure!(repo.integrity_policy() == IntegrityPolicy::Explicit(VerityState::Enabled), "refused downgrade changed policy");
    let mut result = verified_image(&repo, digest)?;
    result["downgrade_refused"] = json!(true);
    result["refusal"] = json!(refusal);
    Ok(result)
}

fn execute(command: &str, args: &[std::ffi::OsString]) -> Result<Value> {
    match (command, args) {
        ("profile" | "info" | "--version", []) => Ok(profile()),
        ("import-projection", [repo, tree]) => import_projection(&path_argument(repo)?, &path_argument(tree)?),
        ("build", [repo, a, b]) => build(&path_argument(repo)?, &path_argument(a)?, &path_argument(b)?),
        ("verify", [repo, digest]) => verified_image(&open_repository(&path_argument(repo)?)?, &digest_argument(digest)?),
        ("mount", [repo, digest, target]) => mount(&path_argument(repo)?, &digest_argument(digest)?, &path_argument(target)?),
        ("remove-ref", [repo, name]) => remove_ref(&path_argument(repo)?, name),
        ("gc", [repo]) => garbage_collect(&path_argument(repo)?),
        ("object-lock", [repo, digest]) => object_lock(&path_argument(repo)?, &digest_argument(digest)?),
        ("policy-downgrade", [repo, digest]) => policy_downgrade(&path_argument(repo)?, &digest_argument(digest)?),
        ("inspect-object", [path]) => {
            let path = path_argument(path)?;
            let file = File::from(open(&path, OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::CLOEXEC, Mode::empty())?);
            let mut result = inspect_file(&file)?;
            result["path"] = json!(path);
            Ok(result)
        }
        _ => bail!("usage: composefs-probe profile | import-projection REPO TREE | build REPO TREE_A TREE_B | verify REPO DIGEST | mount REPO DIGEST TARGET | remove-ref REPO a|b | gc REPO | object-lock REPO DIGEST | inspect-object PATH | policy-downgrade REPO DIGEST"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn projection_import_rejects_an_ordinary_directory_before_repository_creation() {
        // The test directory is writable by the test runner. The output is an
        // existing path so even a missed source check cannot create a repository.
        let temp = std::env::temp_dir();
        let error = import_projection(&temp, &temp).unwrap_err();
        if getuid().is_root() || getuid() != geteuid() || getgid().as_raw() == 0 || getgid() != getegid() {
            assert!(error.to_string().contains("ordinary user and group IDs"));
        } else {
            assert!(error.to_string().contains("read-only nosuid,nodev EROFS"));
        }
    }

    #[test]
    fn projection_import_requires_exactly_two_absolute_paths() {
        let path = std::ffi::OsString::from("/nonexistent");
        for args in [
            vec![],
            vec![path.clone()],
            vec![path.clone(), path.clone(), path.clone()],
            vec!["relative".into(), path.clone()],
            vec![path, "relative".into()],
        ] {
            assert!(execute("import-projection", &args).is_err());
        }
    }
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let command = args.first().and_then(|value| value.to_str()).unwrap_or("");
    let result = execute(command, args.get(1..).unwrap_or(&[]));
    let (mut event, status) = match result {
        Ok(value) => (value, 0),
        Err(error) => {
            let errno = native_errno(&error);
            (json!({"error": format!("{error:#}"), "errno": errno}), 2)
        }
    };
    event["schema"] = json!(1);
    event["ok"] = json!(status == 0);
    event["command"] = json!(command);
    // Intentional protocol output for the bounded native investigation harness.
    println!("{event}");
    if status != 0 { std::process::exit(status); }
}
