# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""AWS credentials, read from the secrets surface and nowhere else (#493)."""

from __future__ import annotations

from typing import ClassVar

from vibey.application.engine.services.interfaces.secrets_port_interface import (
    SecretsPortInterface,
)
from vibey.infrastructure.engine.models.aws_credentials_unavailable import (
    AwsCredentialsUnavailable,
)
from vibey.infrastructure.engine.services.interfaces.aws_credential_source_interface import (
    AwsCredentialSourceInterface,
)


class AwsCredentialSource(AwsCredentialSourceInterface):
    """The `AWS_*` variables a child needs, from the named secrets.

    The session token is optional: a long-lived key pair has none.
    """

    ACCESS_KEY_ID_SECRET: ClassVar[str] = "aws/access_key_id"
    SECRET_ACCESS_KEY_SECRET: ClassVar[str] = "aws/secret_access_key"
    SESSION_TOKEN_SECRET: ClassVar[str] = "aws/session_token"

    def __init__(
        self,
        secrets: SecretsPortInterface,
        *,
        access_key_id_secret: str = ACCESS_KEY_ID_SECRET,
        secret_access_key_secret: str = SECRET_ACCESS_KEY_SECRET,
        session_token_secret: str | None = SESSION_TOKEN_SECRET,
    ) -> None:
        self._secrets = secrets
        self._access_key_id_secret = access_key_id_secret
        self._secret_access_key_secret = secret_access_key_secret
        self._session_token_secret = session_token_secret

    @property
    def secret_keys(self) -> tuple[str, ...]:
        """The names read, in order. Names only, so they may be shown."""
        pair = (self._access_key_id_secret, self._secret_access_key_secret)
        if self._session_token_secret is None:
            return pair
        return (*pair, self._session_token_secret)

    async def environment(self) -> dict[str, str]:
        environment = {
            "AWS_ACCESS_KEY_ID": await self._required(self._access_key_id_secret),
            "AWS_SECRET_ACCESS_KEY": await self._required(self._secret_access_key_secret),
        }
        if self._session_token_secret is not None:
            try:
                token = await self._secrets.get_secret(self._session_token_secret)
            except KeyError:
                return environment
            environment["AWS_SESSION_TOKEN"] = token
        return environment

    async def _required(self, key: str) -> str:
        try:
            return await self._secrets.get_secret(key)
        except KeyError:
            # `from None` drops the lookup's own text, which is the store's to word.
            raise AwsCredentialsUnavailable(key) from None
