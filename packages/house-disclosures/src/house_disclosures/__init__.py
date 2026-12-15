from importlib.metadata import PackageNotFoundError, version

from .models import Filing, Holding, Row, Trade
from .parse import parse

__all__ = ["parse", "Filing", "Trade", "Holding", "Row"]
try:
    __version__ = version("house-disclosures")
except PackageNotFoundError:
    __version__ = "0+unknown"
