from .base import Backend, MachineState, Message


def create_backend(ini_path: str | None, force_mock: bool = False) -> Backend:
    """LinuxCNC-Backend, wenn eine INI übergeben wurde und LinuxCNC läuft, sonst Simulation."""
    if ini_path and not force_mock:
        from .lcnc import LinuxCncBackend

        return LinuxCncBackend(ini_path)
    from .mock import MockBackend

    return MockBackend()


__all__ = ["Backend", "MachineState", "Message", "create_backend"]
