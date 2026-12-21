# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class Estimation:
    """The graded estimator: observations in, a prediction with its basis out, then a grade.

    One estimator, shared (ADR-0017). Two issues asked for the same thing from opposite ends:
    #134 wants `vibey-gh estimate` to say how long an operation will take, and #88 wants
    time-to-launch predicted from the conductor's own phase timings, "each prediction stored
    beside the eventual actual so the estimator is graded on record". The fit calculus
    (#263) already had the arithmetic, private to one function. This module is that
    arithmetic lifted out whole, so the fit, the operation estimate, and the vibey-side
    forecast all predict -- and are graded -- the same way. Never two estimators.

    The shape is deliberately small:

    - a **sample** is one thing that actually ran: a feature it scales with (`x`, e.g. a
      payload in KB, or 0 when there is none) and the outcome that was measured (`y`);
    - the **fit** is `y = intercept + slope * x` by least squares, with two honest refusals
      carried over from the fit calculus unchanged. One distinct `x` cannot separate the two
      terms, so it all goes to the intercept and the slope stays zero rather than being
      invented. And a negative term -- a bigger payload finishing sooner -- is physically
      meaningless for a duration or a cost, so it falls back to the flat mean;
    - a **prediction** is the fit read at one `x`, carrying its basis and `n`. With no samples
      its value is `None`: unknown, never a zero that reads like a measurement (doctrine 10);
    - a **grade** sets a prediction beside the actual that later happened, and a **track
      record** summarises the grades. Nothing here decides what to do about a bad record; it
      only makes the record exist.
    """

    BASIS_LINEAR = "linear"  # least squares over two or more distinct x

    BASIS_MEAN = "mean"  # the flat mean: one distinct x, or a refused negative fit

    BASIS_NONE = "none"  # no samples at all -- nothing is predicted

    _NO_SAMPLES = "no samples: nothing has been measured, so nothing is predicted"

    _ONE_X = "one distinct x: the slope cannot be separated from the intercept, so it stays zero"

    _NEGATIVE = "a negative term is physically meaningless here, so the flat mean stands instead"

    _LEAST_SQUARES = "least squares over the samples"
