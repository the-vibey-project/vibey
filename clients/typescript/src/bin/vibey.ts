#!/usr/bin/env node
import { Launcher } from "../engine/launcher.js";

process.exitCode = await Launcher.main(import.meta.url);
