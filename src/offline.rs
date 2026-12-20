//! The analysis process and every child inherit a Linux seccomp socket denial.
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
use anyhow::ensure;
use anyhow::{Result, bail};

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
pub fn enforce() -> Result<()> {
    use libc::{sock_filter as F, sock_fprog};
    // seccomp_data: nr@0, arch@4, args[0]@16. Reject x32 syscall ABI too.
    let stmt = |code, k| F {
        code,
        jt: 0,
        jf: 0,
        k,
    };
    let jump = |code, k, jt, jf| F { code, jt, jf, k };
    let mut filters = [
        stmt(0x20, 4),
        jump(0x15, 0xc000003e, 1, 0),
        stmt(0x06, 0x80000000),
        stmt(0x20, 0),
        jump(0x45, 0x40000000, 0, 1),
        stmt(0x06, 0x00050000 | libc::EPERM as u32),
        jump(0x15, libc::SYS_connect as u32, 0, 1),
        stmt(0x06, 0x00050000 | libc::EPERM as u32),
        jump(0x15, libc::SYS_sendto as u32, 0, 1),
        stmt(0x06, 0x00050000 | libc::EPERM as u32),
        jump(0x15, libc::SYS_socket as u32, 0, 4),
        stmt(0x20, 16),
        jump(0x15, libc::AF_INET as u32, 1, 0),
        jump(0x15, libc::AF_INET6 as u32, 0, 1),
        stmt(0x06, 0x00050000 | libc::EPERM as u32),
        stmt(0x06, 0x7fff0000),
    ];
    let prog = sock_fprog {
        len: filters.len() as u16,
        filter: filters.as_mut_ptr(),
    };
    unsafe {
        ensure!(
            libc::prctl(libc::PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == 0,
            "cannot enable no-new-privileges: {}",
            std::io::Error::last_os_error()
        );
        ensure!(
            libc::prctl(libc::PR_SET_SECCOMP, 2, &prog) == 0,
            "cannot enforce offline seccomp: {}",
            std::io::Error::last_os_error()
        );
    }
    probe()?;
    Ok(())
}
#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
pub fn enforce() -> Result<()> {
    bail!("offline execution is qualified only on Linux x86_64; no silent unguarded fallback")
}
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
pub fn probe() -> Result<()> {
    for family in [libc::AF_INET, libc::AF_INET6] {
        let fd = unsafe { libc::socket(family, libc::SOCK_STREAM, 0) };
        if fd >= 0 {
            unsafe {
                libc::close(fd);
            }
            bail!("outbound socket was allowed");
        }
        ensure!(
            std::io::Error::last_os_error().raw_os_error() == Some(libc::EPERM),
            "socket rejection must be enforced, not an unavailable route"
        );
    }
    Ok(())
}

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
pub fn probe() -> Result<()> {
    bail!("offline execution is qualified only on Linux x86_64; no silent unguarded fallback")
}
