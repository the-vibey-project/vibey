# Radio Technology for Software Developers

Radio for software engineers who keep hitting wireless problems the abstraction does not explain.

**Use it when** you are building or debugging anything wireless. It is a reference to look things up in, not a course.

```text
/plugin install radio-technology-for-software-devs@vibey
```

## Skills

The reference is split into 6 skills, so a task loads only the part it needs.

- **radio-intuitions-spectrum-link-budget-and-tradeoffs** (§0–§4): why wireless breaks software intuitions, spectrum and bands, the link budget (signal gains and losses) and the range, rate and power triangle.
- **radio-antennas-propagation-noise-and-modulation** (§5–§9): antennas, propagation and fading, noise and interference, modulation and Shannon's limit.
- **radio-spread-spectrum-ofdm-access-and-sdr** (§10–§16): spread spectrum, OFDM, coding and retransmission and multiple access. Also software-defined radio (SDR), IQ sampling, the signal processing essentials and the SDR toolchain.
- **radio-protocol-stacks-wifi-ble-lpwan-and-gnss** (§17–§22): the protocol stack, Wi-Fi (802.11), Bluetooth and BLE, long-range low-power and cellular IoT, 802.15.4 with Zigbee, Thread and Matter, and satellite positioning (GNSS).
- **radio-regulatory-security-and-debugging** (§23–§26): regulatory constraints, what moved, wireless security, and debugging radio problems from the software side.
- **radio-reference** (§27–§32): anti-patterns, misconceptions, numbers, books and resources, a quick reference and the method.

## How to read it

- **Section numbers are shared by all 6 skills.** A pointer written §N → `skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
