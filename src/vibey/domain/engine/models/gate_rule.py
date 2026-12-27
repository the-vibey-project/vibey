# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class GateRule(StrEnum):
    R1_REMAINING = "R1"
    R2_QUESTIONS = "R2"
    R3_DECISIONS = "R3"
    R4_ASSUMPTIONS = "R4"
    R5_FINDINGS = "R5"
    R6_RANGE = "R6"
    R7_ARTIFACTS = "R7"
    R8_BUDGET = "R8"
    R9_CONSTRAINTS = "R9"
    R10_CONTAINMENT = "R10"
