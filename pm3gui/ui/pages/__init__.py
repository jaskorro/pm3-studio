"""Application pages."""
from __future__ import annotations

from .base import Page
from .commands import CommandsPage
from .console import ConsolePage
from .dashboard import DashboardPage
from .dumps import DumpsPage
from .firmware import FirmwarePage
from .hf import HfPage
from .lf import LfPage
from .mifare import MifarePage
from .scanner import ScannerPage
from .settings import SettingsPage
from .sniffer import SnifferPage

PAGE_CLASSES = [
    DashboardPage,
    ScannerPage,
    HfPage,
    LfPage,
    MifarePage,
    DumpsPage,
    SnifferPage,
    CommandsPage,
    ConsolePage,
    FirmwarePage,
    SettingsPage,
]

__all__ = [
    "Page",
    "PAGE_CLASSES",
    "DashboardPage",
    "ScannerPage",
    "HfPage",
    "LfPage",
    "MifarePage",
    "DumpsPage",
    "SnifferPage",
    "CommandsPage",
    "ConsolePage",
    "FirmwarePage",
    "SettingsPage",
]
