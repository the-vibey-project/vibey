# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import datetime as _dt
import hashlib
import ipaddress
import os
import ssl
import stat
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from vibey.infrastructure.engine.controllers.interfaces.hub_certificate_interface import (
    HubCertificateInterface,
)
from vibey.infrastructure.engine.models.hub_tls import HubTls
from vibey.infrastructure.engine.models.tls import Tls


class HubCertificate(HubCertificateInterface):
    """Makes the hub's certificate once, and reads it after.

    Declared by `interfaces/tls_interface.py::HubCertificateInterface`."""

    def __init__(self, state_dir: Path) -> None:
        self._dir = state_dir

    def ensure(self, names: frozenset[str], now: _dt.datetime) -> HubTls:
        """The certificate, made on first call for `names`; later calls read the one made."""
        self._dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        cert_path, key_path = self._dir / Tls.CERT_FILE, self._dir / Tls.KEY_FILE
        if not cert_path.exists():
            key = ec.generate_private_key(ec.SECP256R1())
            self._write(
                key_path,
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                ),
            )
            self._write(cert_path, self._certificate(key, names, now))
        pem = self._read(cert_path)
        return HubTls(cert_path=cert_path, key_path=key_path, fingerprint=self.fingerprint(pem))

    def client_context(self) -> ssl.SSLContext:
        """A client TLS context that trusts this hub's certificate and nothing else: no system
        store, no other authority, the hostname checked. The file is read without following a
        link and refused unless it is this account's alone; a missing or unreadable one raises
        `OSError` (`ssl.SSLError` is one), a file that is not text `ValueError`."""
        pem = self._read(self._dir / Tls.CERT_FILE)
        return ssl.create_default_context(cadata=pem.decode("ascii"))

    @staticmethod
    def fingerprint(pem: bytes) -> str:
        """The SHA-256 of the certificate's DER encoding, as lower-case hex."""
        der = x509.load_pem_x509_certificate(pem).public_bytes(serialization.Encoding.DER)
        return hashlib.sha256(der).hexdigest()

    @staticmethod
    def _certificate(
        key: ec.EllipticCurvePrivateKey, names: frozenset[str], now: _dt.datetime
    ) -> bytes:
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "vibey hub")])
        alternatives: list[x509.GeneralName] = []
        for name in sorted(names | {"localhost", "127.0.0.1", "::1"}):
            try:
                alternatives.append(x509.IPAddress(ipaddress.ip_address(name)))
            except ValueError:
                alternatives.append(x509.DNSName(name))
        certificate = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - _dt.timedelta(minutes=5))
            .not_valid_after(now + _dt.timedelta(days=Tls.VALID_DAYS))
            .add_extension(x509.SubjectAlternativeName(alternatives), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA256())
        )
        return certificate.public_bytes(serialization.Encoding.PEM)

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)

    @staticmethod
    def _read(path: Path) -> bytes:
        """The file's bytes: opened without following a link and without waiting (a FIFO in its
        place never blocks the open), and refused unless it is a regular file of this account's
        alone, all checked on the open descriptor (SP-ACP Task 11b)."""
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            status = os.fstat(fd)
            if not stat.S_ISREG(status.st_mode):
                raise PermissionError(f"{path} is not a regular file; refusing to use it")
            if status.st_uid != os.getuid() or status.st_mode & 0o077:
                raise PermissionError(f"{path} is not this account's alone; refusing to use it")
            os.set_blocking(fd, True)
        except BaseException:
            os.close(fd)
            raise
        with os.fdopen(fd, "rb") as handle:
            return handle.read()
