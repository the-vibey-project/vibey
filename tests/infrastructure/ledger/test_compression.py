# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.services.interfaces.compression_codec_interface import (
    CompressionCodecInterface,
)
from vibey.infrastructure.engine.services.zlib_codec import ZlibCodec


def test_zlib_codec_satisfies_its_interface_and_round_trips_bytes() -> None:
    payload = bytes(range(256)) * 8

    assert isinstance(ZlibCodec.default_codec(), CompressionCodecInterface)
    assert isinstance(ZlibCodec(), CompressionCodecInterface)
    assert (
        ZlibCodec.default_codec().decompress(ZlibCodec.default_codec().compress(payload)) == payload
    )
