# Mobile Development

A production reference for building enterprise mobile apps on Azure, as things stood in mid-2026.

**Use it when** you are building, securing or shipping a company mobile app with an Azure backend.

```text
/plugin install mobile-development@vibey
```

## Skills

- **mobile-react-native**: React Native's New Architecture (JSI, TurboModules, Fabric, Codegen, Hermes).
  - Structure and state (TanStack Query with Zustand, Redux or Jotai).
  - React Navigation or Expo Router, and FlashList and Reanimated for speed.
  - Testing with Jest and Maestro versus Detox, and Expo/EAS.
  - Sign-in with `react-native-msal`, monitoring with Sentry or App Insights, and moving off App Center.
- **mobile-native-platforms**: native iOS and Android, and when to choose native over React Native.
  - iOS: Swift 6 concurrency, SwiftUI, TCA or MVVM, SPM and App Attest.
  - Android: Coroutines and Flow, Compose with UDF or MVI, side-effect APIs, Hilt, Room, DataStore, WorkManager and Keystore/StrongBox.
- **mobile-ux-and-patterns**: design and app structure.
  - Apple HIG, Material Design 3, WCAG 2.2 AA and the EU Accessibility Act.
  - Clean Architecture, MVVM and MVI, and offline-first sync with the Repository pattern.
  - Push through Azure Notification Hubs, and storage (MMKV, WatermelonDB, the end of Realm, SQLCipher).
- **mobile-azure-deployment**: running and releasing the app.
  - Intune device and app management (MDM, MAM, MAM-WE) with Conditional Access.
  - The path APIM → Container Apps/AKS → Cosmos DB, with change feed and conflict resolution.
  - Azure Static Web Apps, and CI/CD after App Center with Azure DevOps, GitHub Actions or Fastlane.
  - Signing keys in Key Vault, and over-the-air (OTA) updates.
- **mobile-security**: OWASP MASVS/MASTG and the Mobile Top 10 2024.
  - Hardware-backed keys, certificate pinning (SPKI), and TLS 1.3 with OAuth and PKCE.
  - App Attest or Play Integrity, app binary and runtime protection, and MobSF in CI.
  - Privacy laws, passkeys (FIDO2), and Entra ID multi-factor and single sign-on through MSAL.

## How to read it

The recommended stack is React Native with the New Architecture and an Azure backend: API Management (APIM), then Container Apps or AKS, then Cosmos DB.

It secures sign-in with MSAL, Entra ID, OAuth 2.0 Authorization Code with PKCE, and Intune App Protection Policies. Use native Swift/SwiftUI or Kotlin/Compose where you need deep platform features or the Intune App SDK.

Two facts shape every decision:

- **Visual Studio App Center was retired on March 31, 2025.**
- **Security must target OWASP MASVS v2.1.0 and the Mobile Top 10 2024.**
