# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class PayloadRedactionClass(StrEnum):
    """Why the ledger's write-path redaction replaced a value (sub-doctrine 7.c).

    The last three values are `PrivateDetailClass`'s. `RedactionClass` is a different
    vocabulary, the surface recorder's, and is left as it is.
    """

    CREDENTIAL_KEY = "credential-key"
    CREDENTIAL_VALUE = "credential-value"
    PRIVATE_DETAIL_KEY = "private-detail-key"
    EMAIL = "email"
    PHONE = "phone"
    STREET_ADDRESS = "street-address"
