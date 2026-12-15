use std::{env, path::PathBuf, process::Command};

fn main() {
    let root = env::var("CARGO_MANIFEST_DIR").expect("Cargo source directory");
    let git = |args: &[&str]| {
        let output = Command::new("git")
            .arg("-C")
            .arg(&root)
            .args(args)
            .output()
            .expect("Git at build time");
        assert!(output.status.success(), "build must use a Git checkout");
        String::from_utf8(output.stdout)
            .expect("Git output is UTF-8")
            .trim()
            .to_owned()
    };
    let commit = git(&["rev-parse", "HEAD"]);
    assert!([40, 64].contains(&commit.len()) && commit.bytes().all(|b| b.is_ascii_hexdigit()));
    let inputs = [
        "src",
        "contracts",
        "fixtures",
        "Cargo.toml",
        "Cargo.lock",
        "build.rs",
        "rust-toolchain.toml",
        "tools/osrm_bridge.cjs",
    ];
    let mut status_args = vec!["status", "--porcelain", "--untracked-files=all", "--"];
    status_args.extend(inputs);
    let dirty = !git(&status_args).is_empty();
    println!("cargo:rustc-env=DHE_BUILD_COMMIT={commit}");
    println!("cargo:rustc-env=DHE_BUILD_SOURCE_DIRTY={dirty}");
    for input in inputs {
        println!("cargo:rerun-if-changed={input}");
    }
    // Worktrees keep their index and HEAD outside the checkout. Watch the
    // actual Git paths so a new commit refreshes the embedded build identity.
    let branch = git(&["rev-parse", "--symbolic-full-name", "HEAD"]);
    for name in ["HEAD", "index", "packed-refs", &branch] {
        let path = PathBuf::from(git(&["rev-parse", "--git-path", name]));
        let path = if path.is_absolute() {
            path
        } else {
            PathBuf::from(&root).join(path)
        };
        if path.exists() {
            println!("cargo:rerun-if-changed={}", path.display());
        }
    }
}
