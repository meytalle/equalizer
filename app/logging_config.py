import logging
import sys


LOG_FORMAT = (
    "timestamp=%(asctime)s "
    "level=%(levelname)s "
    "module=%(name)s "
    "request_id=%(request_id)s "
    "stdout=%(stdout)s "
    "message=%(message)s"
)


class RequestFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "request_id"):
            record.request_id = "-"
        if not hasattr(record, "stdout"):
            record.stdout = "true"

        return super().format(record)


def configure_logging() -> None:
    root_logger = logging.getLogger()
    if root_logger.handlers:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(RequestFormatter(LOG_FORMAT))

    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(handler)


def request_logger(
    logger: logging.Logger,
    request_id: str,
) -> logging.LoggerAdapter:
    return logging.LoggerAdapter(
        logger,
        {
            "request_id": request_id,
            "stdout": "true",
        },
    )
