# Computer Peripherals: Design, Building, Standards and Programming

Helps you understand, design and program computer peripherals, from the protocol down to the circuit board.

**Use it when** you are building or debugging a keyboard, mouse, display, audio device or other peripheral. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install computer-peripherals-design-and-standards@vibey
```

## Skills

The reference is split into 6 skills, so a task loads only the part it needs.

- **periph-stack-usb-thunderbolt-and-wireless** (§0–§5): the layers of a peripheral, USB architecture, USB-C and Power Delivery, Thunderbolt and alternate modes, and wireless peripherals.
- **periph-buses-pcie-hid-keyboards-mice-and-displays** (§6–§11): embedded buses, PCIe peripherals, HID (the standard for input devices), keyboards, mice and pointing devices, and displays.
- **periph-audio-printers-storage-controllers-and-haptics** (§12–§15): audio interfaces, printers and scanners, storage, capture and other devices, controllers, and haptics (touch feedback).
- **periph-designing-firmware-pcb-and-debugging** (§16–§21): designing a custom peripheral from end to end.
  - Build: firmware, circuit board and mechanical design.
  - Bring-up: enumeration (how the computer detects a device) and debugging.
  - Finish: driver and operating system integration, and measuring latency.
- **periph-compliance-accessibility-and-security** (§22–§24): compliance and certification, accessibility, and peripheral security.
- **periph-reference** (§25–§30): what is live, misconceptions, key numbers, sources, a quick reference, and the method.

## How to read it

- **Section numbers are shared by all 6 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A currency snapshot lists what will go out of date first.
