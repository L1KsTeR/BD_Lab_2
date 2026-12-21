import argparse
import csv
import os
import platform
import sqlite3
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter
from uuid import uuid4

import psycopg2
from psycopg2.extras import execute_values
from generate import generate

ROOT = Path(__file__).resolve().parent


def statements(file):
    return [s.strip() for s in (ROOT / file).read_text(encoding='utf8').split(';')
            if s.strip()]


def load(db, cur, data):
    for sql in statements('schema_' + db + '.sql'):
        cur.execute(sql)
    for table, rows in data.items():
        insert = f'INSERT INTO {table} VALUES '
        if db == 'pg':
            execute_values(cur, insert + '%s', rows, page_size=1000)
        else:
            params = ','.join(['?'] * len(rows[0]))
            cur.executemany(insert + '(' + params + ')', rows)
    cur.connection.commit()


def analyze(cur):
    for table in ('customers', 'warehouses', 'parcels', 'tracking_events'):
        cur.execute('ANALYZE ' + table)
    cur.connection.commit()


def normalize(q, rows):
    if q == 'Q2':
        return sorted(rows)
    if q in ('Q1', 'Q3'):
        return [(*r[:3], datetime.fromisoformat(str(r[3])).isoformat()) for r in rows]
    return rows


def run(db, con, size, data, ref, out, raw, summary, info):
    cur = con.cursor()
    load(db, cur, data)
    counts = []
    for table, rows in data.items():
        cur.execute(f'SELECT count(*) FROM {table}')
        counts.append(cur.fetchone()[0])
        if counts[-1] != len(rows):
            raise ValueError(table)
    cur.execute("SELECT COUNT(*) FROM parcels WHERE status='delivered'")
    share = cur.fetchone()[0] / counts[2]
    print(db, size, counts, 'delivered', share, file=info)
    for mode in ('A', 'B'):
        if mode == 'B':
            start = perf_counter()
            for statement in statements('indexes.sql'):
                cur.execute(statement)
            con.commit()
            print(db, size, 'indexes_ms', round(1000*(perf_counter()-start), 3), file=info)
        analyze(cur)
        for i, sql in enumerate(statements('queries.sql'), 1):
            q = f'Q{i}'
            for _ in range(2):
                cur.execute(sql)
                rows = cur.fetchall()
            result = normalize(q, rows)
            if result != ref.setdefault(q, result):
                raise ValueError((db, size, mode, q))
            times = []
            for n in range(1, 8):
                start = perf_counter()
                cur.execute(sql)
                rows = cur.fetchall()
                ms = (perf_counter()-start)*1000
                if normalize(q, rows) != result:
                    raise ValueError((q, n))
                times.append(ms)
                raw.writerow([db, size, mode, q, n, len(rows), f'{ms:.6f}'])
            summary.writerow([db, size, mode, q, *[round(t, 6) for t in
                                                  (min(times), median(times), max(times))]])
            if size == 'large':
                prefix = 'EXPLAIN (ANALYZE, BUFFERS) ' if db == 'pg' else 'EXPLAIN QUERY PLAN '
                cur.execute(prefix + sql)
                plan = '\n'.join(' '.join(map(str, r)) for r in cur.fetchall())
                (out/'plans'/f'{db}_{q}_{mode}.txt').write_text(plan+'\n', encoding='utf8')
    cur.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--out', type=Path, default=Path('run_' + datetime.now().strftime('%Y%m%d_%H%M%S')))
    args = parser.parse_args()
    out = args.out
    out.mkdir()
    (out/'plans').mkdir()
    with (out/'results.csv').open('w', newline='') as f, (out/'summary.csv').open('w', newline='') as g, (out/'info.txt').open('w') as info:
        raw, summary = csv.writer(f), csv.writer(g)
        raw.writerow('db size mode query run rows ms'.split())
        summary.writerow('db size mode query min_ms median_ms max_ms'.split())
        print(platform.system(), platform.machine(), 'Python', platform.python_version(),
              'SQLite', sqlite3.sqlite_version, 'seed', args.seed, file=info)
        for size in ('small', 'large'):
            data = generate(size, args.seed)
            ref = {}
            lite = sqlite3.connect(out / (size + '.db'))
            try:
                run('sqlite', lite, size, data, ref, out, raw, summary, info)
            finally:
                lite.close()
            pg = psycopg2.connect(os.getenv('PARCEL_DSN', 'dbname=postgres'))
            schema = 'lab_' + uuid4().hex
            try:
                cur = pg.cursor()
                for setting in ('server_version', 'work_mem', 'shared_buffers'):
                    cur.execute('SHOW ' + setting)
                    print(setting, cur.fetchone()[0], file=info)
                cur.execute('CREATE SCHEMA ' + schema)
                cur.execute('SET search_path TO ' + schema)
                pg.commit()
                try:
                    run('pg', pg, size, data, ref, out, raw, summary, info)
                finally:
                    pg.rollback()
                    cur.execute('DROP SCHEMA ' + schema + ' CASCADE')
                    pg.commit()
            finally:
                pg.close()
            print(size, 'OK', {q: len(rows) for q, rows in ref.items()}, file=info)
    print('OK:', out)


if __name__ == '__main__':
    main()
