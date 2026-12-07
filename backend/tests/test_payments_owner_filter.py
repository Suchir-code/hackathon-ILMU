"""Payment reads must inner-join on the owner (SRS 9.4).

Without ``!inner`` PostgREST filters only the embedded row, so other users'
payments are still returned.
"""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from app.repositories import payments


@pytest.mark.parametrize(
    "read",
    [
        lambda: payments.list_outstanding_payments(uuid4()),
        lambda: payments.get_payment_for_agreement(uuid4(), uuid4()),
    ],
    ids=["outstanding", "single"],
)
def test_payment_reads_inner_join_the_owner(read):
    client = MagicMock()
    with patch.object(payments, "get_supabase", return_value=client):
        read()

    selected = client.table.return_value.select.call_args.args[0]
    assert "agreements!payments_agreement_id_fkey!inner(" in selected
