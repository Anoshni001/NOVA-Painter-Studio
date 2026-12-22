fn main() {
    println!(
        "cargo:rustc-link-arg={}/studio.res",
        env!("CARGO_MANIFEST_DIR")
    );
    println!("cargo:rerun-if-changed=studio.res");
}
