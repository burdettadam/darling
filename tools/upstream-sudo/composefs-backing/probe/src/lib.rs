//! Shared strict Composefs primitives for the fixed mount helper and investigation CLI.
//!
//! Composefs owns repository, image, mounting and GC semantics. Callers supply
//! trusted directory handles; this adapter requires the fixed integrity profile
//! and hardens a detached mount before attaching it.

mod kernel;

use std::fs::File;
use std::io::Read;
use std::os::fd::{AsFd, OwnedFd};
use std::path::Path;
use std::time::Instant;

use anyhow::{Context, Result, ensure};
use composefs::erofs::format::{FormatConfig, FormatVersion};
use composefs::erofs::reader::Image;
use composefs::fsverity::{Algorithm, FsVerityHashValue, Sha256HashValue};
use composefs::mount::{MountOptions, mount_at};
use composefs::repository::{IntegrityPolicy, Repository, VerityState};
use rustix::fs::{CWD, Dir, FileType, Mode, OFlags, fstat, open, openat};
use rustix::io::Errno;
use serde_json::{Value, json};

pub type Repo = Repository<Sha256HashValue>;
pub const REVISION: &str = "9e20e108876790b34500e24607a76ff2e5377fc5";
const MAX_IMAGE_BYTES: u64 = 8 * 1024 * 1024;

pub fn explicit_secure(repo: &mut Repo) -> Result<()> {
    repo.set_integrity_policy(IntegrityPolicy::Explicit(VerityState::Enabled))?;
    ensure!(
        repo.metadata().algorithm == Algorithm::SHA256,
        "repository algorithm differs from fixed profile"
    );
    ensure!(
        repo.format_config() == FormatConfig::single(FormatVersion::V1),
        "repository format differs from V1-only profile"
    );
    Ok(())
}

pub fn open_repository(path: &Path) -> Result<Repo> {
    let mut repo = Repo::open_path(CWD, path).context("opening investigation repository")?;
    explicit_secure(&mut repo)?;
    Ok(repo)
}

pub fn inspect_file(file: &File) -> Result<Value> {
    ensure!(
        file.metadata()?.is_file(),
        "verity observation requires a regular file"
    );
    kernel::verity_observation(file)
}

fn check_metadata(bytes: &[u8]) -> Result<usize> {
    let image = Image::open_max_size(bytes, MAX_IMAGE_BYTES as usize)?.restrict_to_composefs()?;
    ensure!(
        image.header.composefs_version.get() == 1,
        "actual image format is not V1"
    );
    ensure!(
        image.block_size == 4096,
        "actual EROFS block size is not 4096"
    );
    image.fsck_metadata().context("checking image metadata")?;
    Ok(image.block_size)
}

#[cfg(feature = "installation-preflight")]
mod preflight;

pub fn verified_image(repo: &Repo, digest: &Sha256HashValue) -> Result<Value> {
    let (fd, verified) = repo
        .open_digest(digest)
        .context("opening selected image by digest")?;
    ensure!(
        verified,
        "strict image selection returned an unverified image"
    );
    let mut file = File::from(fd);
    let verity = inspect_file(&file)?;
    ensure!(
        verity["digest"] == digest.to_hex(),
        "measured image identity differs from selection"
    );
    ensure!(
        file.metadata()?.len() <= MAX_IMAGE_BYTES,
        "image exceeds investigation bound"
    );
    let mut bytes = Vec::new();
    file.by_ref()
        .take(MAX_IMAGE_BYTES + 1)
        .read_to_end(&mut bytes)?;
    ensure!(
        bytes.len() as u64 <= MAX_IMAGE_BYTES,
        "image grew beyond bound"
    );
    let block_size = check_metadata(&bytes)?;
    Ok(json!({
        "digest": digest.to_hex(),
        "size": bytes.len(),
        "verity": verity,
        "format": {"composefs_version": 1, "erofs_block_size": block_size},
    }))
}

/// Preserve a native failure through the adapter's contextual error chain.
pub fn native_errno(error: &anyhow::Error) -> Option<i32> {
    error
        .chain()
        .find_map(|source| {
            source
                .downcast_ref::<std::io::Error>()
                .and_then(|error| error.raw_os_error())
        })
        .or_else(|| {
            error.chain().find_map(|source| {
                source
                    .downcast_ref::<Errno>()
                    .map(|error| error.raw_os_error())
            })
        })
}

fn require_directory(fd: impl AsFd) -> Result<()> {
    if FileType::from_raw_mode(fstat(fd)?.st_mode) != FileType::Directory {
        return Err(Errno::NOTDIR.into());
    }
    Ok(())
}

fn require_empty_target(fd: impl AsFd) -> Result<()> {
    require_directory(&fd)?;
    let reader = openat(
        fd,
        ".",
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::CLOEXEC,
        Mode::empty(),
    )?;
    for entry in Dir::new(reader)? {
        let entry = entry?;
        let name = entry.file_name().to_bytes();
        if name != b"." && name != b".." {
            return Err(Errno::NOTEMPTY.into());
        }
    }
    Ok(())
}

/// Mount one selected digest using owned repository and target directory handles.
///
/// All supplied and temporary descriptors close before this function returns.
/// The caller owns the containing namespace and attachment cleanup on failure or
/// after a successful mount. No ref, repository creation or GC operation occurs.
pub fn mount_from_fds(
    repository: OwnedFd,
    digest: &Sha256HashValue,
    target: OwnedFd,
) -> Result<Value> {
    require_directory(&repository)?;
    require_empty_target(&target)?;
    let start = Instant::now();
    let mut result = {
        let mut repo =
            Repo::open_path(&repository, ".").context("opening protected Composefs repository")?;
        explicit_secure(&mut repo)?;
        let mut result = verified_image(&repo, digest)?;
        let mut options = MountOptions::default();
        options.set_require_erofs_source_fd(true);
        let detached = repo
            .mount_digest(digest, &options)
            .context("mounting selected digest with required content verity and EROFS source fd")?;
        result["mount"] = kernel::harden_mount(&detached)?;
        mount_at(&detached, &target, ".").context("attaching composed mount to the held target")?;
        result
    };
    drop(repository);
    drop(target);
    result["userspace_handles_closed"] = json!(true);
    result["erofs_source_fd_required"] = json!(true);
    result["proc_source_fallback"] = json!(false);
    result["mount_elapsed_ms"] = json!(start.elapsed().as_millis());
    Ok(result)
}

/// Path-taking investigation adapter around the same descriptor-owned mount.
pub fn mount(repo_path: &Path, digest: &Sha256HashValue, target: &Path) -> Result<Value> {
    let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let repository = open(repo_path, flags, Mode::empty())?;
    let target_fd = open(target, flags, Mode::empty())?;
    let mut result = mount_from_fds(repository, digest, target_fd)?;
    result["target"] = json!(target);
    Ok(result)
}
