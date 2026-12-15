from laughtale.brokers.base import BrokerAdapter
from laughtale.brokers.kis import KisAdapter
from laughtale.brokers.toss import TossAdapter

BROKERS: dict[str, BrokerAdapter] = {b.name: b for b in (TossAdapter(), KisAdapter())}
