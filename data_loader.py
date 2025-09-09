# data_loader.py
import pandas as pd
import os
import pickle
import hashlib
import glob
import concurrent.futures

from log_parser import parse_log_file, resolve_service_names
from config import Config


def load_linux2rest_logs(path_pattern):
    """Loads logs with caching."""
    logdir = os.path.dirname(path_pattern)
    if not os.path.exists(logdir):
        print(f"Log directory not found: {logdir}")
        return pd.DataFrame()

    cache_hash = hashlib.md5(logdir.encode()).hexdigest()[: Config.CACHE_HASH_LENGTH]
    cache_file = Config.CACHE_FILENAME_TEMPLATE.format(cache_hash)

    filepaths = sorted(glob.glob(path_pattern))
    if not filepaths:
        print(f"No log files found matching pattern: {path_pattern}")
        return pd.DataFrame()

    # Try loading from cache
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "rb") as f:
                cache = pickle.load(f)
            cached_files = cache.get("filepaths", [])
            cached_mtimes = cache.get("mtimes", [])
            current_mtimes = [os.path.getmtime(f) for f in filepaths]

            if cached_files == filepaths and cached_mtimes == current_mtimes:
                print("Loading from cache...")
                return cache["df"]
        except Exception as e:
            print(f"Cache load failed: {e}")

    # Parse files
    print(f"Parsing {len(filepaths)} log files...")
    dfs = []
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=os.cpu_count() or 4
    ) as executor:
        future_to_filepath = {
            executor.submit(parse_log_file, fp): fp for fp in filepaths
        }
        for idx, future in enumerate(
            concurrent.futures.as_completed(future_to_filepath), 1
        ):
            filepath = future_to_filepath[future]
            try:
                df_result = future.result()
                if not df_result.empty:
                    dfs.append(df_result)
            except Exception as exc:
                print(f"Error parsing {filepath}: {exc}")
            print(f"Parsed {idx}/{len(filepaths)} files", end="\r", flush=True)
    print("\nParsing complete.")

    combined_df = pd.concat(dfs).sort_index() if dfs else pd.DataFrame()
    if combined_df.empty:
        print("EMPTY COMBINED_DF!!!")
        return combined_df

    print("🔧 Applying resolve_service_names()...")
    resolved_df = resolve_service_names(combined_df)

    # Cache result
    cache_data = {
        "df": resolved_df,
        "filepaths": filepaths,
        "mtimes": [os.path.getmtime(f) for f in filepaths],
    }
    with open(cache_file, "wb") as f:
        pickle.dump(cache_data, f)
    print(f"✅ Saved resolved data to cache: {cache_file}")

    return resolved_df
