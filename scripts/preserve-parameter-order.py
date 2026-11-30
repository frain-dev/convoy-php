"""Preserve released PHP parameter positions when regenerating the client."""

import re
import sys
from pathlib import Path

DELIVERY_PARAMETERS = (
    "project_id direction end_date endpoint_id event_id event_type idempotency_key "
    "next_page_cursor per_page prev_page_cursor query sort start_date status "
    "subscription_id contentType"
).split()
EVENT_PARAMETERS = (
    "project_id body direction end_date endpoint_id idempotency_key "
    "next_page_cursor per_page prev_page_cursor query sort source_id start_date contentType"
).split()
OPERATIONS = {
    "DeliveryAttemptsApi.php": {
        "getDeliveryAttempts": ["project_id", "event_delivery_id", "contentType"],
    },
    "EventDeliveriesApi.php": {
        "batchRetryEventDelivery": DELIVERY_PARAMETERS,
        "getEventDeliveriesPaged": DELIVERY_PARAMETERS,
    },
    "EventsApi.php": {
        "batchReplayEvents": EVENT_PARAMETERS,
        "countAffectedEvents": EVENT_PARAMETERS,
        "getEventsPaged": EVENT_PARAMETERS,
    },
}
SUFFIXES = ("", "WithHttpInfo", "Async", "AsyncWithHttpInfo", "Request")


def preserve_order(source, operation, legacy_order):
    methods = "|".join(operation + suffix for suffix in SUFFIXES)
    pattern = rf"(public function |\$this->)({methods})\(([^\n()]*)\)"

    def reorder(match):
        prefix, method, arguments = match.groups()
        parts = dict(
            (re.search(r"\$(\w+)", part).group(1), part)
            for part in arguments.split(", ")
        )
        missing = set(legacy_order).difference(parts)
        if missing:
            raise ValueError(f"{method} is missing released parameters: {sorted(missing)}")
        order = legacy_order + [name for name in parts if name not in legacy_order]
        return f"{prefix}{method}({', '.join(parts[name] for name in order)})"

    source, count = re.subn(pattern, reorder, source)
    # Each operation has five public methods and four internal calls.
    if count != 9:
        raise ValueError(f"{operation}: expected 9 signatures and calls, found {count}")
    return source


def main(api_directory):
    for filename, operations in OPERATIONS.items():
        path = api_directory / filename
        source = path.read_text()
        for operation, legacy_order in operations.items():
            source = preserve_order(source, operation, legacy_order)
        path.write_text(source)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
