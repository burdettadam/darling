//! Native observations and mount attributes absent from the pinned high-level API.

use std::os::fd::{AsFd, AsRawFd};

use anyhow::{Context, Result, ensure};
use composefs::digest::{Digest, Sha256};
use composefs::fsverity::{FsVerityHashValue, Sha256HashValue, measure_verity};
use rustix::fs::{StatVfsMountFlags, fstat, fstatfs, fstatvfs};
use serde_json::{Value, json};

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
compile_error!("this bounded native investigation supports Linux x86-64 only");

// Linux UAPI linux/fsverity.h, FS_IOC_READ_VERITY_METADATA. This is the x86-64
// _IOWR('f', 135, 40-byte request) encoding, not an image-format implementation.
const READ_VERITY_METADATA: libc::c_ulong = 0xc028_6687;
const DESCRIPTOR_KIND: u64 = 2;

#[repr(C)]
struct MetadataRequest {
    kind: u64,
    offset: u64,
    length: u64,
    buffer: u64,
    reserved: u64,
}

#[repr(C)]
struct MountAttributes {
    set: u64,
    clear: u64,
    propagation: u64,
    user_namespace: u64,
}

/// Read the kernel's descriptor and bind its reported parameters to the measured
/// fs-verity digest. Payload data is not read. The descriptor is a public UAPI;
/// hash computation is delegated to the pinned upstream digest implementation.
pub fn verity_observation(fd: impl AsFd) -> Result<Value> {
    let fd = fd.as_fd();
    let measured = measure_verity::<Sha256HashValue>(fd).context("measuring fs-verity")?;
    let mut descriptor = [0_u8; 256];
    let request = MetadataRequest {
        kind: DESCRIPTOR_KIND,
        offset: 0,
        length: descriptor.len() as u64,
        buffer: descriptor.as_mut_ptr() as usize as u64,
        reserved: 0,
    };
    // SAFETY: the UAPI request has its exact C layout, the borrowed FD remains
    // live, and its writable buffer is valid for the synchronous ioctl call.
    let count = unsafe { libc::ioctl(fd.as_raw_fd(), READ_VERITY_METADATA, &request) };
    if count < 0 {
        return Err(std::io::Error::last_os_error()).context("reading fs-verity descriptor");
    }
    ensure!(count as usize == descriptor.len(), "incomplete fs-verity descriptor");
    let descriptor_digest: Sha256HashValue = Sha256::digest(descriptor).into();
    ensure!(descriptor_digest == measured, "descriptor does not match measured fs-verity digest");
    ensure!(descriptor[0] == 1, "unsupported fs-verity descriptor version");
    ensure!(descriptor[1] == 1, "fs-verity algorithm is not SHA-256");
    ensure!(descriptor[2] == 12, "fs-verity block size is not 4096");
    ensure!(descriptor[3] == 0, "salted fs-verity is outside this profile");
    ensure!(descriptor[4..8].iter().all(|byte| *byte == 0), "reserved descriptor field is nonzero");
    let data_size = u64::from_le_bytes(descriptor[8..16].try_into()?);
    let stat = fstat(fd)?;
    ensure!(stat.st_size >= 0 && stat.st_size as u64 == data_size, "verity size differs from native file");
    Ok(json!({
        "digest": measured.to_hex(),
        "descriptor_version": descriptor[0],
        "hash_algorithm": "sha256",
        "hash_algorithm_id": descriptor[1],
        "log_block_size": descriptor[2],
        "block_size": 1_u64 << descriptor[2],
        "salt_size": descriptor[3],
        "data_size": data_size,
        "descriptor_digest_matches": true,
    }))
}

/// Harden the detached upstream mount before it becomes path-accessible. This
/// changes mount attributes only; composefs-rs owns all image/layer mounting.
pub fn harden_mount(fd: impl AsFd) -> Result<Value> {
    let fd = fd.as_fd();
    let attributes = MountAttributes {
        set: 0x1 | 0x2 | 0x4, // MOUNT_ATTR_RDONLY | MOUNT_ATTR_NOSUID | MOUNT_ATTR_NODEV
        clear: 0,
        propagation: 0,
        user_namespace: 0,
    };
    // SAFETY: Linux mount_setattr consumes the exact fixed-layout input struct,
    // with a live borrowed FD and a static empty NUL-terminated pathname.
    let status = unsafe {
        libc::syscall(
            libc::SYS_mount_setattr,
            fd.as_raw_fd(),
            c"".as_ptr(),
            libc::AT_EMPTY_PATH,
            &attributes,
            std::mem::size_of::<MountAttributes>(),
        )
    };
    if status < 0 {
        return Err(std::io::Error::last_os_error()).context("hardening detached Composefs mount");
    }
    let fs = fstatfs(fd).context("observing detached mount filesystem")?;
    ensure!(fs.f_type as u64 == 0x794c_7630, "composed filesystem is not OverlayFS");
    let stat = fstatvfs(fd).context("observing detached mount flags")?;
    let expected = StatVfsMountFlags::RDONLY | StatVfsMountFlags::NOSUID | StatVfsMountFlags::NODEV;
    ensure!(stat.f_flag.contains(expected), "readonly/nosuid/nodev attributes were not observed");
    Ok(json!({
        "filesystem": "overlayfs",
        "filesystem_magic": format!("0x{:x}", fs.f_type),
        "native_mount_flags": stat.f_flag.bits(),
        "readonly": true,
        "nosuid": true,
        "nodev": true,
    }))
}
