# Editors, IDEs and Extension Development

Helps you choose a text editor, extend one, or build one. Its main idea is that the important layer is no longer the editor but the protocols behind it.

**Use it when** you are picking an editor, writing a VS Code extension or working on editor internals. It is a reference, not a tutorial.

```text
/plugin install editors-ide-extension-development@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **editor-choosing-vim-neovim-and-emacs** (§0–§5): choosing honestly, nano, Vim's modal model, configuring Vim and Neovim, and Emacs.
- **editor-vscode-architecture-and-the-protocol-layer** (§6–§11): VS Code's multi-process architecture.
  - Configuration, workspaces and remote development.
  - The protocols and parser: LSP (Language Server Protocol), DAP (Debug Adapter Protocol) and Tree-sitter.
- **editor-vscode-extension-development** (§12–§17): VS Code extensions from end to end. It covers their anatomy, contribution points and activation, the APIs, webviews, writing a language server, testing and publishing.
- **editor-internals-buffers-rendering-and-performance** (§18–§23): text buffer data structures, rendering, incremental parsing and indexing, the JetBrains platform, terminal interfaces and performance.
- **editor-reference** (§24–§30): what is changing now, anti-patterns, misconceptions, key numbers, resources, a quick reference and the method.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
