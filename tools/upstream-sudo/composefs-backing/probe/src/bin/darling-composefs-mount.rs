//! Single-operation static helper for the protected startup coordinator.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_env = "gnu",
    target_feature = "crt-static"
)))]
compile_error!("the fixed mount helper requires static x86-64 GNU/Linux linkage");

use std::ffi::OsString;
use std::io::Write;
use std::os::fd::{FromRawFd, OwnedFd};

use anyhow::{Result, ensure};
use composefs::fsverity::{FsVerityHashValue, Sha256HashValue};
use composefs_probe::{mount_from_fds, native_errno};

const REPOSITORY_FD: i32 = 3;
const TARGET_FD: i32 = 4;

fn request_digest(args: &[OsString]) -> Result<Sha256HashValue> {
    ensure!(args.len() == 1, "exactly one digest argument is required");
    let bytes = args[0].as_encoded_bytes();
    ensure!(
        bytes.len() == 64
            && bytes
                .iter()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(byte)),
        "the selected digest must be canonical lowercase SHA-256"
    );
    Ok(Sha256HashValue::from_hex(
        args[0].to_str().expect("validated ASCII digest"),
    )?)
}

fn take_inherited(fd: i32) -> Result<OwnedFd> {
    // SAFETY: F_GETFD accepts any integer descriptor and reports EBADF for a
    // closed one. This helper has no other thread or asynchronous FD mutator.
    if unsafe { libc::fcntl(fd, libc::F_GETFD) } < 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    // SAFETY: the preceding check established a live inherited descriptor; this
    // single-operation process takes its sole Rust ownership exactly once.
    Ok(unsafe { OwnedFd::from_raw_fd(fd) })
}

fn execute(args: &[OsString]) -> Result<String> {
    let digest = request_digest(args)?;
    let repository = take_inherited(REPOSITORY_FD)?;
    let target = take_inherited(TARGET_FD)?;
    mount_from_fds(repository, &digest, target)?;
    // The shared operation consumes both inherited directory handles and closes
    // every temporary repository/image/mount handle before this acknowledgment.
    Ok(digest.to_hex())
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let (record, status) = match execute(&args) {
        Ok(digest) => (format!("DSCM1 OK {digest}\n"), 0),
        Err(error) => {
            let errno = native_errno(&error)
                .filter(|value| (1..4096).contains(value))
                .unwrap_or(libc::EINVAL);
            // Intentional bounded protocol diagnostic; the numeric record is
            // authoritative. Upstream may additionally emit kernel diagnostics.
            eprintln!("Composefs mount failed (errno {errno})");
            (format!("DSCM1 ERR {errno}\n"), 2)
        }
    };
    if std::io::stdout()
        .lock()
        .write_all(record.as_bytes())
        .is_err()
    {
        std::process::exit(74);
    }
    if status != 0 {
        std::process::exit(status);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_one_canonical_digest_is_an_invocation() {
        let digest = "0123456789abcdef".repeat(4);
        assert_eq!(
            request_digest(&[digest.clone().into()]).unwrap().to_hex(),
            digest
        );
        for args in [
            vec![],
            vec!["profile".into()],
            vec!["gc".into()],
            vec!["mount".into(), digest.clone().into()],
            vec![digest.clone().into(), "target".into()],
            vec![digest.to_uppercase().into()],
            vec!["a".repeat(63).into()],
            vec!["g".repeat(64).into()],
            vec![format!("{}\n", "a".repeat(63)).into()],
        ] {
            assert!(request_digest(&args).is_err());
        }
    }

    #[test]
    fn native_errno_survives_context() {
        for errno in [libc::EINVAL, libc::EOPNOTSUPP, libc::EIO, libc::EBADF] {
            let failure = anyhow::Error::new(std::io::Error::from_raw_os_error(errno))
                .context("fixed helper operation");
            assert_eq!(native_errno(&failure), Some(errno));
        }
    }
}
