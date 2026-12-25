"""Download SIH/SUS admission files (2022-2024) and keep only flow counts.

For each state and month, the RD file is downloaded, read and discarded. What
is kept, in cache/flows/, is the number of admissions by municipality of
residence, municipality of the hospital and obstetric flag (principal
diagnosis in ICD-10 chapter XV). Files already in the cache are skipped, so the
script can be interrupted and run again.

Needs territorio-sus (download and DBF reading). Uses pyreaddbc to decompress
when it is installed (much faster), otherwise territorio-sus does it.
"""

import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from territorio_sus import datasus, dbc

HERE = Path(__file__).resolve().parent
FLOWS = HERE / "cache" / "flows"
YEARS = (2022, 2023, 2024)
COLUMNS = ["MUNIC_RES", "MUNIC_MOV", "DIAG_PRINC"]


def decompress(raw):
    try:
        import pyreaddbc
    except ImportError:
        return dbc.descompactar(raw)
    with tempfile.TemporaryDirectory() as folder:
        source, target = os.path.join(folder, "a.dbc"), os.path.join(folder, "a.dbf")
        Path(source).write_bytes(raw)
        pyreaddbc.dbc2dbf(source, target)
        return Path(target).read_bytes()


def one_file(uf, year, month):
    name = datasus.nome_do_arquivo(uf, year, month)
    target = FLOWS / (name[:-4] + ".csv.gz")
    if target.exists():
        return 0
    dbf = decompress(datasus.baixar_arquivo(name, tentativas=5, espera=10))
    table = dbc.ler_colunas(dbf, COLUMNS)
    table["obstetric"] = table.pop("DIAG_PRINC").str.startswith("O").astype(int)
    counts = table.value_counts().rename("n").reset_index()
    temporary = target.with_name(target.name + ".tmp")
    counts.to_csv(temporary, index=False, compression="gzip")
    os.replace(temporary, target)
    return int(counts.n.sum())


def main(workers=3):
    FLOWS.mkdir(parents=True, exist_ok=True)
    jobs = [(uf, y, m) for uf in datasus.UFS for y in YEARS for m in range(1, 13)]
    failed = []
    with ThreadPoolExecutor(workers) as pool:
        futures = {pool.submit(one_file, *job): job for job in jobs}
        for done, future in enumerate(as_completed(futures), start=1):
            try:
                future.result()
            except Exception as error:  # reported at the end; rerun to retry
                failed.append((futures[future], str(error)))
            if done % 25 == 0 or done == len(jobs):
                print(f"{done}/{len(jobs)} files, {len(failed)} failed", flush=True)
    if failed:
        for job, error in failed:
            print("FAILED", job, error)
        sys.exit("Some files failed. Run again to retry only those.")


def load():
    """All cached counts, summed over files: MUNIC_RES, MUNIC_MOV, obstetric, n."""
    files = sorted(FLOWS.glob("RD*.csv.gz"))
    expected = len(datasus.UFS) * len(YEARS) * 12
    if len(files) != expected:
        raise SystemExit(f"Incomplete flows: {len(files)} of {expected} files. Run get_flows.py.")
    keys = ["MUNIC_RES", "MUNIC_MOV", "obstetric"]
    parts = [pd.read_csv(f, dtype={"MUNIC_RES": str, "MUNIC_MOV": str}) for f in files]
    return pd.concat(parts).groupby(keys, as_index=False)["n"].sum()


if __name__ == "__main__":
    main()
