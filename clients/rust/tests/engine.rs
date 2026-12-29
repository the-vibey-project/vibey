mod common;

use std::path::PathBuf;
use std::sync::Arc;

use common::{FakeSystem, Repository};
use vibey_engine::engine::engine_installer::EngineInstaller;
use vibey_engine::engine::engine_locator::EngineLocator;
use vibey_engine::engine::interfaces::engine_installer_interface::EngineInstallerInterface;
use vibey_engine::engine::interfaces::engine_locator_interface::EngineLocatorInterface;
use vibey_engine::engine::interfaces::uv_provider_interface::UvProviderInterface;
use vibey_engine::engine::uv_provider::UvProvider;

fn installer(system: FakeSystem, wanted: &str) -> (Arc<FakeSystem>, EngineInstaller<FakeSystem>) {
    let system = Arc::new(system);
    let installer = EngineInstaller::new(Arc::clone(&system), Some(PathBuf::from("/self")), wanted);
    (system, installer)
}

#[tokio::test]
async fn the_locator_skips_this_launcher_and_anything_that_is_not_an_engine() {
    let system = FakeSystem::new()
        .file("/a/vibey", "/self")
        .file("/b/vibey", "/b/vibey")
        .version("/self", "9.9.9")
        .version("/b/vibey", "1.2.0");
    let locator = EngineLocator::new(Arc::new(system), Some(PathBuf::from("/self")));
    let found = locator.find().await.unwrap().unwrap();
    assert_eq!(
        (found.path, found.version.as_str()),
        (PathBuf::from("/b/vibey"), "1.2.0")
    );
}

#[tokio::test]
async fn naming_this_launcher_as_the_engine_is_refused_not_looped_on() {
    let mut system = FakeSystem::new().file("/a/vibey", "/self");
    system.env.insert("VIBEY_ENGINE_BIN", "/a/vibey");
    let locator = EngineLocator::new(Arc::new(system), Some(PathBuf::from("/self")));
    assert!(
        locator
            .find()
            .await
            .unwrap_err()
            .to_string()
            .contains("not a vibey engine")
    );
}

#[tokio::test]
async fn nothing_is_installed_without_consent() {
    let (system, installer) = installer(FakeSystem::new(), "1.2.0");
    let error = installer.ensure().await.unwrap_err();
    assert_eq!(error.exit_code(), 78);
    assert!(error.to_string().contains("VIBEY_ENGINE_INSTALL=yes"));
    assert!(system.inherited.lock().unwrap().is_empty());
}

#[tokio::test]
async fn consent_installs_the_pinned_engine_with_the_machines_uv() {
    let mut fake = FakeSystem::new().file("/a/uv", "/a/uv");
    fake.env.insert("VIBEY_ENGINE_INSTALL", "yes");
    fake.installs = Some("1.2.0");
    let (system, installer) = installer(fake, "1.2.0");
    assert_eq!(installer.ensure().await.unwrap().path, PathBuf::from("/tools/vibey"));
    let expected = ["/a/uv", "tool", "install", "--reinstall", "vibey-engine[hub]==1.2.0"];
    assert_eq!(
        system.inherited.lock().unwrap().as_slice(),
        [expected.map(String::from).to_vec()]
    );
}

#[tokio::test]
async fn an_older_engine_is_never_upgraded_silently() {
    let fake = FakeSystem::new()
        .file("/a/vibey", "/a/vibey")
        .version("/a/vibey", "1.1.0");
    let (system, installer) = installer(fake, "1.2.0");
    assert_eq!(installer.ensure().await.unwrap().path, PathBuf::from("/a/vibey"));
    assert!(system.inherited.lock().unwrap().is_empty());
    assert!(system.said.lock().unwrap().join(" ").contains("expects 1.2.0"));
}

#[test]
fn versions_compare_as_the_shared_cases_say() {
    let shared = Repository::json("clients/shared/cases/versions.json");
    let (_, installer) = installer(FakeSystem::new(), shared["wanted"].as_str().unwrap());
    for case in shared["cases"].as_array().unwrap() {
        let found = case["found"].as_str().unwrap();
        assert_eq!(installer.older(found), case["older"].as_bool().unwrap(), "{found}");
    }
}

#[tokio::test]
async fn a_uv_download_that_does_not_match_its_checksum_is_refused_and_nothing_runs() {
    let mut fake = FakeSystem::new();
    fake.payload = b"not uv".to_vec();
    let system = Arc::new(fake);
    let error = UvProvider::new(Arc::clone(&system)).download().await.unwrap_err();
    assert!(error.to_string().contains("checksum"), "{error}");
    assert!(system.inherited.lock().unwrap().is_empty());
}

#[test]
fn the_uv_target_follows_the_machine_and_windows_is_refused() {
    let target = |platform, arch, musl| {
        let system = FakeSystem {
            platform,
            arch,
            musl,
            ..FakeSystem::new()
        };
        UvProvider::new(Arc::new(system))
            .target()
            .map_err(|error| error.to_string())
    };
    assert_eq!(target("linux", "x86_64", false).unwrap(), "x86_64-unknown-linux-gnu");
    assert_eq!(target("linux", "aarch64", true).unwrap(), "aarch64-unknown-linux-musl");
    assert_eq!(target("macos", "aarch64", false).unwrap(), "aarch64-apple-darwin");
    assert!(target("windows", "x86_64", false).unwrap_err().contains("does not run"));
}
