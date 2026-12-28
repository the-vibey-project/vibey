# Signal Processing

Digital signal processing (DSP) for engineers who need it working and do not want a course.

**Use it when** you are filtering, analysing or transforming audio, radio, image or sensor signals. It is a reference to look things up in.

```text
/plugin install signal-processing@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **dsp-sampling-frequency-domain-and-filters** (§0–§3): sampling, aliasing and quantization. Then the frequency domain and FFT with its windowing and leakage traps, and filter design including the FIR/IIR trade-off.
- **dsp-convolution-multirate-and-spectral-analysis** (§4–§7): convolution and correlation, multirate processing, adaptive filtering and estimation, spectral and time-frequency analysis.
- **dsp-audio-rf-and-images** (§8–§10): audio and speech, radio (RF) and communications, images and video as two-dimensional signals.
- **dsp-implementation-tools-and-testing** (§11–§14): fixed-point and real-time code, tools, testing and debugging, and physical sensors.
- **dsp-reference** (§15–§20): anti-patterns, contested questions, what is changing, key works, a quick reference, sources and method.

The reference also follows how learned methods are merging with classical ones in audio.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
