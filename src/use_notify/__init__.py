# flake8: noqa: F401
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

try:
    __version__ = _version("use-notify")
except PackageNotFoundError:
    __version__ = "0.0.0"

from . import channels as useNotifyChannel
from .decorator import (
    clear_default_notify_instance,
    get_default_notify_instance,
    notify,
    set_default_notify_instance,
)
from .notification import NotificationPublishError
from .notification import Notify as useNotify
from .notification import RetryConfig

__all__ = [
    "useNotifyChannel",
    "useNotify",
    "NotificationPublishError",
    "RetryConfig",
    "notify",
    "set_default_notify_instance",
    "get_default_notify_instance",
    "clear_default_notify_instance",
]
