from datetime import datetime, timedelta
from random import Random


def generate(size, seed):
    rng = Random(seed)
    k = {'small': 1, 'large': 10}[size]
    customers = [(i, f'Customer_{i}') for i in range(1, 500*k + 1)]
    warehouses = [(i, f'Warehouse_{i}', f'City_{i}') for i in range(1, 21)]
    statuses = ['delivered']*(1600*k) + ['created', 'in_transit']*(200*k)
    rng.shuffle(statuses)
    parcels = [(i, rng.randint(1, len(customers)), status, rng.randint(100, 30000))
               for i, status in enumerate(statuses, 1)]

    # У посылки 1 ровно 28 событий. Остальные распределены неравномерно.
    ids = [1]*28
    while len(ids) < 10000*k:
        pool = len(parcels)//5 if rng.random() < 0.4 else len(parcels)
        ids.append(rng.randint(2, pool))
    rng.shuffle(ids)
    events = []
    for i, pid in enumerate(ids, 1):
        wh = rng.randint(1, 5 if rng.random() < 0.45 else 20)
        kind = rng.choice(['received', 'sorted', 'arrived', 'in_transit'])
        t = datetime(2025, 1, 1) + timedelta(seconds=rng.randrange(365*86400))
        events.append((i, pid, wh, kind, t.isoformat()))
    return dict(customers=customers, warehouses=warehouses,
                parcels=parcels, tracking_events=events)
