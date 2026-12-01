"""
Digital Identity Guardian - shrink the RBA login dataset for Person 3's ML notebook.

HOW TO RUN (needs Python with pandas):
    pip install pandas
    python make_rba_small.py rba-dataset.csv

It reads the big file in pieces (does not load 9 GB into memory), takes about 10-30 minutes,
and writes  rba_small.csv  (roughly 10-40 MB) in the same folder. Send that file back.

What it keeps:
  - every user who has at least one account takeover (Is Account Takeover = True)
  - a random sample (seed 444) of N_NORMAL other users with at least MIN_LOGINS successful logins
  - only the columns the ML needs; IP addresses and full user-agent strings are dropped
"""
import sys
import pandas as pd

SRC = sys.argv[1] if len(sys.argv) > 1 else "rba-dataset.csv"
OUT = "rba_small.csv"
CHUNK = 2_000_000
MIN_LOGINS = 10        # successful logins a user needs (the ML learns from each user's own history)
N_NORMAL = 3000        # how many users without takeovers to sample
MAX_PER_USER = 300     # cap very heavy users (bots) so the file stays small
SEED = 444

KEEP = ["Login Timestamp", "User ID", "Country", "Region", "City", "ASN",
        "Browser Name and Version", "OS Name and Version", "Device Type",
        "Login Successful", "Is Attack IP", "Is Account Takeover"]


def is_true(s):
    return s.astype(str).str.strip().str.lower().isin(["true", "1"])


# Check the columns first
header = pd.read_csv(SRC, nrows=0).columns.tolist()
missing = [c for c in KEEP if c not in header]
if missing:
    print("These expected columns are missing:", missing)
    print("Columns in the file:", header)
    sys.exit(1)

# Pass 1: count successful logins and find takeover users
print("Pass 1 of 2: counting logins per user ...")
succ_count, ato_users, rows = {}, set(), 0
for ch in pd.read_csv(SRC, usecols=["User ID", "Login Successful", "Is Account Takeover"], chunksize=CHUNK):
    rows += len(ch)
    ok = ch[is_true(ch["Login Successful"])]
    for uid, n in ok["User ID"].value_counts().items():
        succ_count[uid] = succ_count.get(uid, 0) + n
    ato_users.update(ch.loc[is_true(ch["Is Account Takeover"]), "User ID"].unique())
    print(f"  {rows:,} rows read")

counts = pd.Series(succ_count)
eligible = set(counts[counts >= MIN_LOGINS].index)
ato_keep = set(ato_users)                     # keep every takeover user
normal_pool = pd.Series(sorted(eligible - ato_users))
normal_keep = set(normal_pool.sample(min(N_NORMAL, len(normal_pool)), random_state=SEED))
keep = ato_keep | normal_keep
print(f"Users: {len(counts):,} total | takeover users: {len(ato_users)} "
      f"(all kept) | normal users sampled: {len(normal_keep)}")

# Pass 2: keep only the selected users' rows and columns
print("Pass 2 of 2: extracting the selected users ...")
parts = []
for ch in pd.read_csv(SRC, usecols=KEEP, chunksize=CHUNK):
    parts.append(ch[ch["User ID"].isin(keep)])
small = pd.concat(parts, ignore_index=True)
small["Login Timestamp"] = pd.to_datetime(small["Login Timestamp"], errors="coerce")
small = small.sort_values(["User ID", "Login Timestamp"], kind="stable")

# Cap heavy users that never had a takeover (keep their first MAX_PER_USER rows)
small["_n"] = small.groupby("User ID").cumcount()
small = small[(small["_n"] < MAX_PER_USER) | small["User ID"].isin(ato_keep)].drop(columns="_n")

small.to_csv(OUT, index=False)
print(f"Done: {OUT} | {len(small):,} rows | {small['User ID'].nunique():,} users | "
      f"takeover rows: {int(is_true(small['Is Account Takeover']).sum())}")
print("Send rba_small.csv (zip it if it's large).")
