//! Read only the supervisor's measured image. No repository paths or mount operations.
use super::{MAX_IMAGE_BYTES, Sha256HashValue, check_metadata, native_errno};
use anyhow::{Result, ensure};
use composefs::{erofs::reader::collect_objects, fsverity::FsVerityHashValue};
use std::{fs::File, os::fd::BorrowedFd, os::unix::fs::FileExt};

fn enumerate(image: BorrowedFd<'_>, output: &mut [[u8; 64]]) -> Result<i32> {
    let file = File::from(image.try_clone_to_owned()?);
    let info = file.metadata()?;
    ensure!(
        info.is_file() && (1..=MAX_IMAGE_BYTES).contains(&info.len()),
        "invalid image"
    );
    let mut bytes = vec![0; info.len() as usize];
    file.read_exact_at(&mut bytes, 0)?;
    check_metadata(&bytes)?;
    let objects = collect_objects::<Sha256HashValue>(&bytes)?;
    ensure!(objects.len() <= output.len(), "too many objects");
    let count = i32::try_from(objects.len())?;
    for (slot, id) in output.iter_mut().zip(objects) {
        slot.copy_from_slice(id.to_hex().as_bytes());
    }
    Ok(count)
}

/// Return a count of canonical hex digests or a negative errno.
///
/// # Safety
/// The caller keeps the measured fd open and exclusively lends capacity
/// initialized 64-byte slots for the duration of the call.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn darling_composefs_objects(
    fd: i32,
    slots: *mut [u8; 64],
    capacity: usize,
) -> i32 {
    if fd < 0 || slots.is_null() || !(1..=16384).contains(&capacity) {
        return -libc::EINVAL;
    }
    std::panic::catch_unwind(|| {
        // SAFETY: the native installation verifier owns both inputs until return.
        let image = unsafe { BorrowedFd::borrow_raw(fd) };
        let output = unsafe { std::slice::from_raw_parts_mut(slots, capacity) };
        enumerate(image, output).unwrap_or_else(|err| -native_errno(&err).unwrap_or(libc::EINVAL))
    })
    .unwrap_or(-libc::EIO)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        io::{Seek, SeekFrom, Write},
        os::fd::AsFd,
    };

    #[test]
    fn invalid_metadata_preserves_offset_and_output() {
        let fd =
            rustix::fs::memfd_create("invalid-image", rustix::fs::MemfdFlags::CLOEXEC).unwrap();
        let mut file = File::from(fd);
        file.write_all(&[0; 4096]).unwrap();
        file.seek(SeekFrom::Start(11)).unwrap();
        let mut slots = [[0xa5; 64]; 1];
        assert!(enumerate(file.as_fd(), &mut slots).is_err());
        assert_eq!(slots, [[0xa5; 64]; 1]);
        assert_eq!(file.stream_position().unwrap(), 11);
    }
}
