# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A write that does not fit is refused, naming both numbers (issue #1609)."""

from collections.abc import Callable
from pathlib import Path

import pytest

from vibey.domain.engine.models.disk_fit_settings import DiskFitSettings
from vibey.domain.engine.models.insufficient_disk_error import InsufficientDiskError
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.infrastructure.engine.services.disk_fit_check import DiskFitCheck
from vibey.infrastructure.engine.services.interfaces.disk_fit_check_interface import (
    DiskFitCheckInterface,
)


class _Nowhere(Path):
    """A path on a filesystem where no part of it exists, not even the root."""

    def exists(self, *, follow_symlinks: bool = True) -> bool:
        return False


def _free(count: int) -> Callable[[Path], int]:
    return lambda _path: count


def _check(free: int, reserve: int = 0, headroom: float = 1.0) -> DiskFitCheck:
    return DiskFitCheck(DiskFitSettings(reserve, headroom), _free(free))


def test_it_satisfies_its_interface() -> None:
    assert isinstance(DiskFitCheck(), DiskFitCheckInterface)


def test_a_write_that_fits_is_allowed(tmp_path: Path) -> None:
    fit = _check(free=100, reserve=10).require(50, tmp_path)

    assert (fit.fits, fit.required_bytes, fit.reserve_bytes, fit.available_bytes) == (
        True,
        50,
        10,
        100,
    )


def test_exactly_the_room_left_fits_and_one_byte_more_does_not(tmp_path: Path) -> None:
    check = _check(free=100, reserve=10)

    assert check.check(90, tmp_path).fits
    assert not check.check(91, tmp_path).fits


def test_the_refusal_names_required_and_available_space_and_writes_nothing(
    tmp_path: Path,
) -> None:
    target = tmp_path / "corpus"

    with pytest.raises(InsufficientDiskError) as raised:
        _check(free=2 * 1024**3, reserve=512).require(3 * 1024**3, target)

    message = str(raised.value)
    assert str(target) in message
    assert "required 3.0 GiB (3221225472 bytes)" in message
    assert "reserve of 512.0 B (512 bytes)" in message
    assert "available 2.0 GiB (2147483648 bytes)" in message
    assert raised.value.fit.available_bytes == 2 * 1024**3
    assert isinstance(raised.value, VibeyError)
    assert list(tmp_path.iterdir()) == []


def test_a_figure_past_the_largest_unit_stays_in_it(tmp_path: Path) -> None:
    with pytest.raises(InsufficientDiskError, match=r"required 2048\.0 TiB"):
        _check(free=0).require(2048 * 1024**4, tmp_path)


def test_headroom_is_applied_to_the_declared_size_rounding_up(tmp_path: Path) -> None:
    assert _check(free=100, headroom=1.5).check(3, tmp_path).required_bytes == 5


def test_the_space_is_read_where_the_target_would_be_created(tmp_path: Path) -> None:
    read: list[Path] = []

    def free(path: Path) -> int:
        read.append(path)
        return 1

    DiskFitCheck(free_bytes=free).check(0, tmp_path / "not" / "yet")

    assert read == [tmp_path]


def test_unreadable_free_space_refuses_as_unknown(tmp_path: Path) -> None:
    def unreadable(_path: Path) -> int:
        raise PermissionError("no")

    with pytest.raises(InsufficientDiskError, match="available unknown") as raised:
        DiskFitCheck(free_bytes=unreadable).require(1, tmp_path)

    assert raised.value.fit.available_bytes is None


def test_a_path_with_no_existing_part_is_unknown() -> None:
    assert not _check(free=10).check(1, _Nowhere("gone")).fits


def test_the_default_reader_reads_the_real_filesystem(tmp_path: Path) -> None:
    available = DiskFitCheck().check(0, tmp_path).available_bytes

    assert available is not None and available > 0


def test_a_negative_size_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="required size"):
        _check(free=1).check(-1, tmp_path)


@pytest.mark.parametrize(
    ("reserve", "headroom"), [(-1, 1.0), (0, 0.5), (0, float("nan")), (0, float("inf"))]
)
def test_impossible_margins_are_refused(reserve: int, headroom: float) -> None:
    with pytest.raises(ValueError, match="disk"):
        DiskFitSettings(reserve, headroom)
