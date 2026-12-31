"""Keep Cargo fingerprints intact when rerunning the preview adapters."""

from pathlib import Path


def install_text(path: Path, content: str):
    if not path.is_file() or path.read_text() != content:
        path.write_text(content)


def install_copy(source: Path, destination: Path):
    install_text(destination, source.read_text())
