import logging
import json
from tollgate.config import get_settings
logger = logging.getLogger("tollgate")

def setup_logging():
    return logging.basicConfig(level=get_settings().log_level, format ="%(message)s")

def log_request(**fields) -> None:
    logger.info(json.dumps(fields))