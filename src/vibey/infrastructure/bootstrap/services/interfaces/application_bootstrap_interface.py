# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""
Interface for application bootstrap orchestrator.

This interface defines the contract for the ApplicationBootstrap class that
handles the complete startup flow including logging, configuration, and telemetry.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.repositories.interfaces.enhanced_config_repository_interface import (
        EnhancedConfigRepositoryInterface,
    )


@runtime_checkable
class ApplicationBootstrapInterface(Protocol):
    """
    Interface for application bootstrap orchestrator.

    Defines the contract for handling the complete application startup sequence
    with proper logging flow.
    """

    def initialize(self) -> EnhancedConfigRepositoryInterface:
        """
        Execute the complete bootstrap sequence with proper logging flow.

        This method orchestrates the entire application startup process following
        the correct sequence to avoid circular dependencies while ensuring working
        logging throughout.

        Returns:
            Configured enhanced configuration repository with all configs loaded

        Raises:
            RuntimeError: If bootstrap fails in an unrecoverable way
        """
        pass

    def get_config_repository(self) -> EnhancedConfigRepositoryInterface | None:
        """
        Get the configured repository after bootstrap.

        Returns:
            The enhanced configuration repository if bootstrap is complete, None otherwise
        """
        pass

    def is_bootstrap_completed(self) -> bool:
        """
        Check if bootstrap process has completed successfully.

        Returns:
            True if bootstrap completed successfully, False otherwise
        """
        pass
