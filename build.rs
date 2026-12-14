use std::process::Command;

fn main() {
    // The interpreter the extension is built for: maturin sets PYO3_PYTHON.
    // The cfgs below select CPython struct layouts, so they must come from
    // the target interpreter, not whichever `python` is first on PATH.
    println!("cargo:rerun-if-env-changed=PYO3_PYTHON");
    let python = std::env::var("PYO3_PYTHON").unwrap_or_else(|_| "python".to_string());
    let out = Command::new(python)
        .args(&["-c", "import sys; print(sys.version_info[1])"])
        .output()
        .expect("python version did not print");
    let version = u8::from_str_radix(String::from_utf8_lossy(&out.stdout).trim(), 10)
        .expect("python version was not parsed");
    for each in 8..(version + 1) {
        println!("cargo:rustc-cfg=Py_3_{}", each);
    }
}
