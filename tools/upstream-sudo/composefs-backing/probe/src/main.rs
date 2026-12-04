//! Bounded caller of pinned upstream Composefs APIs for the Linux VM comparison.

mod kernel;

use std::collections::HashSet;
use std::ffi::OsStr;
use std::fs::{self, File};
use std::io::Read;
use std::os::fd::OwnedFd;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Instant;

use anyhow::{Context, Result, bail, ensure};
use composefs::erofs::format::{FormatConfig, FormatVersion};
use composefs::erofs::reader::Image;
use composefs::fs::{HardlinkBehavior, ObjectStore, ReadFilesystemOpts, read_filesystem_with_opts};
use composefs::fsverity::{Algorithm, FsVerityHashValue, Sha256HashValue};
use composefs::mount::{MountOptions, mount_at};
use composefs::repository::{IntegrityPolicy, Repository, RepositoryConfig, VerityState};
use rustix::fs::{AtFlags, CWD, FlockOperation, Mode, OFlags, flock, open, unlinkat};
use serde_json::{Value, json};

type Repo = Repository<Sha256HashValue>;
const REVISION: &str = "9e20e108876790b34500e24607a76ff2e5377fc5";
const MAX_IMAGE_BYTES: u64 = 8 * 1024 * 1024;
const MAX_INVENTORY_ENTRIES: usize = 4096;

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

fn explicit_secure(repo: &mut Repo) -> Result<()> {
    repo.set_integrity_policy(IntegrityPolicy::Explicit(VerityState::Enabled))?;
    ensure!(repo.metadata().algorithm == Algorithm::SHA256, "repository algorithm differs from fixed profile");
    ensure!(repo.format_config() == FormatConfig::single(FormatVersion::V1), "repository format differs from V1-only profile");
    Ok(())
}

fn open_repository(path: &Path) -> Result<Repo> {
    let mut repo = Repo::open_path(CWD, path).context("opening investigation repository")?;
    explicit_secure(&mut repo)?;
    Ok(repo)
}

fn image_path(repo_path: &Path, digest: &Sha256HashValue) -> PathBuf {
    repo_path.join("objects").join(digest.to_object_pathname())
}

fn inspect_file(file: &File) -> Result<Value> {
    ensure!(file.metadata()?.is_file(), "verity observation requires a regular file");
    kernel::verity_observation(file)
}

fn verified_image(repo: &Repo, digest: &Sha256HashValue) -> Result<Value> {
    let (fd, verified) = repo.open_digest(digest).context("opening selected image by digest")?;
    ensure!(verified, "strict image selection returned an unverified image");
    let mut file = File::from(fd);
    let verity = inspect_file(&file)?;
    ensure!(verity["digest"] == digest.to_hex(), "measured image identity differs from selection");
    ensure!(file.metadata()?.len() <= MAX_IMAGE_BYTES, "image exceeds investigation bound");
    let mut bytes = Vec::new();
    file.by_ref().take(MAX_IMAGE_BYTES + 1).read_to_end(&mut bytes)?;
    ensure!(bytes.len() as u64 <= MAX_IMAGE_BYTES, "image grew beyond bound");
    let image = Image::open_max_size(&bytes, MAX_IMAGE_BYTES as usize)?.restrict_to_composefs()?;
    ensure!(image.header.composefs_version.get() == 1, "actual image format is not V1");
    ensure!(image.block_size == 4096, "actual EROFS block size is not 4096");
    image.fsck_metadata().context("checking image metadata")?;
    Ok(json!({
        "digest": digest.to_hex(),
        "size": bytes.len(),
        "verity": verity,
        "format": {"composefs_version": 1, "erofs_block_size": image.block_size},
    }))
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

async fn import_tree(repo: Arc<Repo>, tree: &Path, name: &str, repo_path: &Path) -> Result<Value> {
    ensure!(fs::symlink_metadata(tree)?.is_dir(), "projection root is not a directory");
    let start = Instant::now();
    let dirfd = open(tree, OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC, Mode::empty())?;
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
    let mut result = verified_image(&repo, &digest)?;
    result["ref"] = json!(name);
    result["object_path"] = json!(image_path(repo_path, &digest));
    result["objects"] = json!(external_objects(&repo, repo_path, &digest)?);
    result["build_elapsed_ms"] = json!(start.elapsed().as_millis());
    Ok(result)
}

fn build(repo_path: &Path, a: &Path, b: &Path) -> Result<Value> {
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
    let repo = Arc::new(repo);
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

fn mount(repo_path: &Path, digest: &Sha256HashValue, target: &Path) -> Result<Value> {
    ensure!(fs::symlink_metadata(target)?.is_dir(), "mount target is not a directory");
    ensure!(fs::read_dir(target)?.next().is_none(), "mount target is not empty");
    let start = Instant::now();
    let mut result = {
        let repo = open_repository(repo_path)?;
        let mut result = verified_image(&repo, digest)?;
        let mut options = MountOptions::default();
        options.set_require_erofs_source_fd(true);
        let mount: OwnedFd = repo.mount_digest(digest, &options)
            .context("mounting selected digest with required content verity and EROFS source fd")?;
        result["mount"] = kernel::harden_mount(&mount)?;
        mount_at(&mount, CWD, target).context("attaching composed mount")?;
        result
    }; // Repository, image observations and detached mount FDs are all closed.
    result["target"] = json!(target);
    result["userspace_handles_closed"] = json!(true);
    result["erofs_source_fd_required"] = json!(true);
    result["proc_source_fallback"] = json!(false);
    result["mount_elapsed_ms"] = json!(start.elapsed().as_millis());
    Ok(result)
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
        _ => bail!("usage: composefs-probe profile | build REPO TREE_A TREE_B | verify REPO DIGEST | mount REPO DIGEST TARGET | remove-ref REPO a|b | gc REPO | object-lock REPO DIGEST | inspect-object PATH | policy-downgrade REPO DIGEST"),
    }
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let command = args.first().and_then(|value| value.to_str()).unwrap_or("");
    let result = execute(command, args.get(1..).unwrap_or(&[]));
    let (mut event, status) = match result {
        Ok(value) => (value, 0),
        Err(error) => {
            let errno = error.chain().find_map(|source| source.downcast_ref::<std::io::Error>().and_then(|error| error.raw_os_error()))
                .or_else(|| error.chain().find_map(|source| source.downcast_ref::<rustix::io::Errno>().map(|error| error.raw_os_error())));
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
